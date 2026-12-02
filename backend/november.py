"""Convert a survey exported in the spec's CSV layouts (記録項目 and 引用元ログ) into the import format.

Used for the November 2026 baseline (T-003). The original labels are kept as calibration
records; the new analyser re-labels the answers (T-012).

    python -m backend.november results.csv 引用元ログ.csv out_folder --month 2026-11
"""
from __future__ import annotations

import argparse
import csv
import re
from datetime import datetime
from pathlib import Path

from .importer import CalibrationRecord, CitationRecord, ResponseRecord, RunManifest, write_folder

RESULT_COLS = {
    "time": "実施日時", "ai": "AI ID", "model": "モデル名", "search": "Web検索の有無", "qid": "質問ID",
    "attempt": "試行回数", "status": "取得状況", "interp": "解釈タイプ", "g_mention": "GALLERIA言及",
    "g_rank": "GALLERIA順位", "own": "自社関連の言及と順位", "score": "推薦スコア", "reason": "推薦理由",
    "products": "言及された製品名", "specs": "推奨スペック", "brands": "全ブランドと順位", "urls": "引用元URL",
    "own_domain": "自社ドメイン引用", "sentiment": "センチメント", "misinfo": "誤情報", "text": "回答原文",
}
CITE_COLS = {
    "time": "実施日時", "ai": "AI ID", "qid": "質問ID", "order": "表示順", "site": "サイト名", "url": "URL",
    "title": "ページタイトル", "domain": "ドメイン", "type": "種類", "place": "引用された場所", "near": "GALLERIA言及との関係",
}
CITATION_TYPES = {"自社": "own", "競合": "competitor", "第三者メディア": "third_party", "その他": "other"}
PLACEMENTS = {"本文の根拠": "body", "商品カード": "product_card", "関連リンク": "related"}
URL_SPLIT = re.compile(r"[\s、,;|]+")
COLLAPSED = re.compile(r"省略分あり[（(]?(\d+)")


def map_status(value: str) -> tuple[str, str]:
    v = (value or "").strip()
    if v in ("取得済み", "取得", "ok", ""):
        return "ok", ""
    if v.startswith("表示なし"):
        return "not_shown", v
    reason = v
    if "ログイン" in v:
        return "login_wall", reason
    if "画像認証" in v or "CAPTCHA" in v.upper() or "ロボット" in v:
        return "blocked_captcha", reason
    if "上限" in v or "制限" in v:
        return "rate_limited", reason
    if "タイムアウト" in v or "途中で止" in v:
        return "timeout", reason
    return "not_collected_other", reason


def map_search(value: str) -> str:
    v = (value or "").strip()
    return {"あり": "yes", "なし": "no"}.get(v, "unknown")


def _read(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{(k or "").strip(): (v or "") for k, v in row.items()} for row in csv.DictReader(f)]


def _check_columns(rows: list[dict], cols: dict, name: str, required: tuple) -> None:
    if not rows:
        raise ValueError(f"{name} has no rows")
    missing = [cols[c] for c in required if cols[c] not in rows[0]]
    if missing:
        raise ValueError(f"{name} is missing columns: {', '.join(missing)}")


def _attempt(v: str) -> int:
    m = re.search(r"\d+", v or "")
    return int(m.group()) if m else 1


def _time(v: str) -> datetime | None:
    v = (v or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(v, fmt)
        except ValueError:
            continue
    return None


def convert(results_csv: Path, citations_csv: Path | None, out: Path, month: str, label: str = "") -> dict:
    rows = _read(Path(results_csv))
    _check_columns(rows, RESULT_COLS, Path(results_csv).name, ("ai", "qid", "status", "text"))
    responses, calibration, citations = [], [], []
    index: dict[tuple, str] = {}
    for n, row in enumerate(rows, start=1):
        g = lambda k: row.get(RESULT_COLS[k], "").strip()  # noqa: E731
        status, reason = map_status(g("status"))
        key = f"r{n:04d}"
        attempt = _attempt(g("attempt"))
        responses.append(ResponseRecord(
            key=key, ai_id=g("ai"), question_id=g("qid"), attempt=attempt, status=status, status_reason=reason,
            model_name=g("model"), web_search=map_search(g("search")), text=row.get(RESULT_COLS["text"], ""),
            collected_at=_time(g("time")), collector_mode="agent",
        ))
        calibration.append(CalibrationRecord(response_key=key, fields={
            k: row.get(col, "") for k, col in RESULT_COLS.items() if k not in ("text",)
        }))
        index.setdefault((g("ai"), g("qid")), key)
        index.setdefault((g("ai"), g("qid"), g("time")), key)

    cited_keys: set[str] = set()
    if citations_csv and Path(citations_csv).exists():
        crow = _read(Path(citations_csv))
        if crow:
            _check_columns(crow, CITE_COLS, Path(citations_csv).name, ("ai", "qid", "url"))
        for row in crow:
            g = lambda k: row.get(CITE_COLS[k], "").strip()  # noqa: E731
            # The citation log has no attempt column: match by AI, question and time first (review finding 8).
            key = index.get((g("ai"), g("qid"), g("time"))) or index.get((g("ai"), g("qid")))
            if key is None:
                continue
            url, special, collapsed = g("url"), "", 0
            if url in ("引用元なし",) or g("site") == "引用元なし":
                url, special = "", "no_sources"
            elif url in ("URL表示なし",):
                url, special = "", "url_not_shown"
            elif m := COLLAPSED.search(url + g("site")):
                url, special, collapsed = "", "collapsed", int(m.group(1))
            order = _attempt(g("order")) if g("order") else 0
            citations.append(CitationRecord(
                response_key=key, position=order, site_name=g("site"), url=url, title=g("title"),
                placement=PLACEMENTS.get(g("place"), "body"),
                galleria_nearby={"あり": True, "なし": False}.get(g("near")),
                special=special, collapsed_count=collapsed,
                citation_type=CITATION_TYPES.get(g("type"), "official" if g("type").startswith("公式") else ""),
            ))
            cited_keys.add(key)
    # Fall back to the URL column of the results CSV for answers missing from the citation log.
    for resp, cal in zip(responses, calibration):
        if resp.key in cited_keys or resp.status != "ok":
            continue
        urls = [u for u in URL_SPLIT.split(cal.fields.get("urls", "")) if u.startswith("http")]
        for i, u in enumerate(urls, start=1):
            citations.append(CitationRecord(response_key=resp.key, position=i, url=u))

    ais = sorted({r.ai_id for r in responses})
    manifest = RunManifest(month=month, label=label or f"Survey {month} (imported)",
                           collector_modes={a: "agent" for a in ais},
                           notes=f"Converted from {Path(results_csv).name}")
    write_folder(out, manifest, responses, citations, calibration)
    return {"responses": len(responses), "citations": len(citations), "ais": ais,
            "collected": sum(r.status == "ok" for r in responses)}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results_csv")
    p.add_argument("citations_csv", nargs="?")
    p.add_argument("out")
    p.add_argument("--month", required=True)
    p.add_argument("--label", default="")
    a = p.parse_args()
    print(convert(Path(a.results_csv), Path(a.citations_csv) if a.citations_csv else None, Path(a.out), a.month, a.label))


if __name__ == "__main__":
    main()
