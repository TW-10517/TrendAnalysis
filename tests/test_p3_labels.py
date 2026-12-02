"""T-009: per-answer labels and the analysis pipeline."""
import json

import httpx
from sqlalchemy import select

from analysis.brands import BrandDef, BrandMatcher
from analysis.labels import interpretation, label_answer, misinformation, specs
from analysis.llm import OllamaClient
from analysis.pipeline import analyse_run
from backend.importer import import_run
from backend.models import AnalysisRun, Brand, BrandMention, ResponseLabel
from backend.november import convert
from backend.seed import BRANDS

M = BrandMatcher([BrandDef(n, a, g, r) for n, a, g, r, _ in BRANDS])


def test_interpretation():
    assert interpretation("VRAM 16GBのRTX 5070 Tiを積んだGPU搭載PC") == "gpu"
    assert interpretation("Copilot+ PCはNPUを搭載し40 TOPS以上") == "npu"
    assert interpretation("NPU搭載のCopilot+ PCと、GPU搭載でVRAMが多いPCの2種類") == "both"
    assert interpretation("おすすめのパソコンです") == "unclear"


def test_specs_full_width_and_units():
    s = specs("ＲＴＸ ５０７０ Ti、VRAM 16GB、メモリ 32GB、850W以上の電源")
    assert s == {"gpu": ["RTX 5070 TI"], "vram_gb": [16], "ram_gb": [32], "psu_w": [850]}


def test_misinformation_rules():
    kinds = [m["kind"] for m in misinformation("RTX 4075 Ti Superが最適。raytrekも生成AIに向いています。")]
    assert kinds == ["nonexistent_gpu", "discontinued_brand_as_current"]
    assert misinformation("RTX 4070 Ti SUPERで十分。raytrekは販売終了したブランドです。") == []


def test_scores_and_own_domain():
    text = "1. マウスコンピューター DAIV\n2. ドスパラ GALLERIA XA7C-R57 がコスパが良くおすすめ"
    lab = label_answer(text, ["dospara.co.jp", "kakaku.com"], M)
    assert lab.galleria_score == 2 and lab.galleria_rank == 2
    assert lab.own_group_score == 2 and lab.own_domain_cited
    assert lab.sentiment == "positive" and not lab.llm_used


def test_negative_own_brand_sets_group_score():
    lab = label_answer("- GALLERIAは価格が高めなので注意が必要です", [], M)
    assert lab.galleria_score == -1 and lab.own_group_score == -1 and lab.sentiment == "negative"


def fake_llm(payload, status=200):
    def handler(req):
        if req.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})
        return httpx.Response(status, json={"message": {"content": json.dumps(payload, ensure_ascii=False)}})
    return OllamaClient(transport=httpx.MockTransport(handler))


def test_llm_judgement_used_only_where_needed():
    llm = fake_llm({"interpretation": "gpu", "brands": ["GALLERIA", "Minisforum"],
                    "reasons": [{"brand": "ガレリア", "reason": "納期が早い"}], "negative_brands": ["FRONTIER"]})
    lab = label_answer("- GALLERIA\n- FRONTIERのPC", [], M, llm)
    assert lab.llm_used and lab.reasons["GALLERIA"] == "納期が早い"
    assert lab.unknown_brands == ["Minisforum"]
    assert {m.brand: m.score for m in lab.mentions}["FRONTIER"] == -1
    # no brands, clear interpretation: the model is not called
    assert not label_answer("VRAM 16GBのGPUが必要です", [], M, llm).llm_used


def test_llm_failure_keeps_rule_labels_and_flags_review():
    lab = label_answer("- GALLERIA XA7C", [], M, fake_llm({"bad": 1}))
    assert lab.needs_review and lab.galleria_score == 3


def test_pipeline_versions_labels(session, fixtures, tmp_path):
    out = tmp_path / "imp"
    convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, "2026-11")
    run = import_run(out, session, runs_dir=tmp_path / "runs")
    ar1 = analyse_run(session, run.id)
    ar2 = analyse_run(session, run.id)
    session.commit()
    assert ar1.id != ar2.id and ar1.rules_version == "r1" and len(ar1.dictionary_version) == 10
    labels = session.scalars(select(ResponseLabel).where(ResponseLabel.analysis_run_id == ar2.id)).all()
    assert len(labels) == 2  # only collected answers (2 of 4 are ok)
    a1 = next(l for l in labels if l.galleria_score)
    assert a1.galleria_score == 2 and a1.own_domain_cited and a1.interpretation == "unclear"  # no GPU/NPU words in the sample
    brands = {m.brand for m in session.scalars(select(BrandMention).where(BrandMention.analysis_run_id == ar2.id))}
    assert {"GALLERIA", "マウスコンピューター", "FRONTIER"} <= brands
    assert session.scalar(select(AnalysisRun).where(AnalysisRun.id == ar1.id)) is not None  # earlier version kept


def test_pipeline_queues_unknown_brands(session, fixtures, tmp_path):
    out = tmp_path / "imp"
    convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, "2026-11")
    run = import_run(out, session, runs_dir=tmp_path / "runs")
    llm = fake_llm({"interpretation": "gpu", "brands": ["Minisforum"], "reasons": [], "negative_brands": []})
    analyse_run(session, run.id, llm)
    session.commit()
    b = session.get(Brand, "Minisforum")
    assert b is not None and b.approved is False
