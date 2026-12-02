"""Phase 1 tests: T-001 setup, T-002 schema and seed, T-003 import format and November import."""
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from analysis.urls import canonicalize
from backend import config
from backend.app import create_app
from backend.importer import ImportError_, import_run
from backend.models import (
    AITarget, AppendOnlyError, Brand, CalibrationLabel, Citation, Question, QuestionVersion, Response, Run,
)
from backend.november import convert, map_status
from backend.seed import QUESTIONS


# T-001 -----------------------------------------------------------------------
def test_health_and_local_binding(tmp_path):
    client = TestClient(create_app(tmp_path / "a.sqlite3"))
    assert client.get("/health").json() == {"status": "ok"}
    assert config.HOST == "127.0.0.1"


# T-002 -----------------------------------------------------------------------
def test_seed_counts(session):
    assert session.scalar(select(func.count()).select_from(AITarget)) == 4
    assert session.scalar(select(func.count()).select_from(Question)) == 21
    groups = {q.id: q.group for q in session.scalars(select(Question))}
    assert sum(g == "A" for g in groups.values()) == 7
    assert sum(g == "B" for g in groups.values()) == 10
    assert sum(g == "C" for g in groups.values()) == 4
    g = session.get(Brand, "GALLERIA")
    assert {"GALLERIA", "ガレリア", "Galleria"} <= set(g.aliases)
    assert session.get(Brand, "raytrek").group == "own_related"


def test_seed_idempotent(session):
    from backend.seed import seed
    seed(session)
    session.commit()
    assert session.scalar(select(func.count()).select_from(QuestionVersion)) == 21


def test_question_text_matches_spec(session):
    spec = (config.ROOT / "docs/reference/survey-spec.md").read_text(encoding="utf-8")
    for qid, _, text, _ in QUESTIONS:
        assert f"- {qid} {text}" in spec
        assert session.get(Question, qid).versions[-1].text == text


def _import_nov(session, fixtures, tmp_path):
    out = tmp_path / "nov_import"
    convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, "2026-11")
    return import_run(out, session, runs_dir=tmp_path / "runs")


def test_responses_are_append_only(session, fixtures, tmp_path):
    _import_nov(session, fixtures, tmp_path)
    session.commit()
    r = session.scalars(select(Response)).first()
    r.text = "changed"
    with pytest.raises(AppendOnlyError):
        session.commit()
    session.rollback()
    session.delete(session.scalars(select(Response)).first())
    with pytest.raises(AppendOnlyError):
        session.commit()
    session.rollback()


# T-003 -----------------------------------------------------------------------
def test_november_conversion_and_import(session, fixtures, tmp_path):
    run = _import_nov(session, fixtures, tmp_path)
    session.commit()
    responses = session.scalars(select(Response).where(Response.run_id == run.id)).all()
    assert len(responses) == 4
    statuses = sorted(r.status for r in responses)
    assert statuses == ["blocked_captcha", "not_shown", "ok", "ok"]
    assert run.month == "2026-11" and set(run.collector_modes) == {"A1", "A3", "A4"}
    assert session.scalar(select(func.count()).select_from(CalibrationLabel)) == 4
    a1 = next(r for r in responses if r.ai_id == "A1")
    assert "GALLERIA XA7C-R47" in a1.text and "\n" in a1.text  # multi-line cell kept
    cites = session.scalars(select(Citation).where(Citation.response_id == a1.id).order_by(Citation.position)).all()
    assert [c.citation_type for c in cites] == ["own", "competitor"]
    assert cites[0].url_canonical == "https://dospara.co.jp/ai-pc/tfc-ai-stable-diffusion-basic.html"
    assert cites[0].galleria_nearby is True
    a4 = next(r for r in responses if r.ai_id == "A4" and r.status == "ok")
    assert [c.special for c in a4.citations] == ["no_sources"]
    assert run.snapshot is not None and len(run.snapshot.question_version_ids) == 4


def test_invalid_folder_imports_nothing(session, tmp_path):
    folder = tmp_path / "bad"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({"month": "2026-12"}), encoding="utf-8")
    lines = [
        {"key": "a", "ai_id": "A1", "question_id": "Q01", "status": "ok", "text": "x"},
        {"key": "b", "ai_id": "ZZ", "question_id": "Q99", "status": "weird"},
        {"key": "c", "ai_id": "A1", "question_id": "Q02", "status": "ok", "question_text": "different wording"},
    ]
    (folder / "responses.jsonl").write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lines), encoding="utf-8")
    with pytest.raises(ImportError_) as e:
        import_run(folder, session, runs_dir=tmp_path / "runs")
    text = " ".join(e.value.problems)
    assert "unknown status" in text and "question text differs" in text
    session.rollback()
    assert session.scalar(select(func.count()).select_from(Run)) == 0


def test_missing_columns_rejected(tmp_path):
    p = tmp_path / "r.csv"
    p.write_text("foo,bar\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        convert(p, None, tmp_path / "o", "2026-11")


@pytest.mark.parametrize("value,expected", [
    ("取得済み", "ok"), ("表示なし", "not_shown"), ("未取得（ログインが必要）", "login_wall"),
    ("未取得（画像認証）", "blocked_captcha"), ("未取得（利用回数の上限）", "rate_limited"), ("未取得（不明）", "not_collected_other"),
])
def test_status_mapping(value, expected):
    assert map_status(value)[0] == expected


@pytest.mark.parametrize("raw,canon", [
    ("https://www.google.com/url?q=https://example.com/a/&sa=D", "https://example.com/a"),
    ("https://Example.com/page?utm_source=chatgpt.com&b=2&a=1#:~:text=foo", "https://example.com/page?a=1&b=2"),
    ("http://www.kakaku.com/pc/ai/?gclid=abc", "https://kakaku.com/pc/ai"),
    ("https://example.com/", "https://example.com/"),
])
def test_canonicalize(raw, canon):
    assert canonicalize(raw) == canon



def test_review8_november_citations_match_attempt_by_time(tmp_path):
    from backend.november import convert
    res = tmp_path / "r.csv"
    res.write_text(
        "実施日時,AI ID,質問ID,試行回数,取得状況,回答原文\n"
        "2026-11-18 10:00,A1,Q08,1,取得済み,一回目\n2026-11-18 12:00,A1,Q08,2,取得済み,二回目\n", encoding="utf-8")
    cit = tmp_path / "c.csv"
    cit.write_text("実施日時,AI ID,質問ID,表示順,サイト名,URL\n2026-11-18 12:00,A1,Q08,1,x,https://second.example/\n", encoding="utf-8")
    out = tmp_path / "o"
    convert(res, cit, out, "2026-11")
    import json
    line = json.loads((out / "citations.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert line["response_key"] == "r0002"
