"""T-016: CSV / XLSX / ZIP exports."""
from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select

from backend.api.exports import XLSX_CELL_LIMIT, XLSX_TRUNCATE_MARKER
from backend.app import create_app
from backend.models import (
    AnalysisRun,
    BrandMention,
    Citation,
    QuestionVersion,
    Response,
    ResponseLabel,
    Run,
    Site,
    SiteObservation,
)


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "exports.sqlite3")
    c = TestClient(app)
    with app.state.sessions() as s:
        run = Run(month="2026-11", status="done",
                  collector_modes={"A1": "assisted", "A3": "automatic"})
        s.add(run); s.flush()
        ar = AnalysisRun(run_id=run.id, rules_version="v1", dictionary_version="v1",
                         model="qwen2.5:7b", prompt_version="v1", source="analyser")
        s.add(ar); s.flush()
        qv_q01 = s.scalar(select(QuestionVersion.id).where(QuestionVersion.question_id == "Q01"))

        # Normal answer with a multi-line field to catch CSV quoting.
        r1 = Response(run_id=run.id, ai_id="A1", question_version_id=qv_q01, attempt=1,
                      status="ok", text="Line 1\nLine 2 with \"quotes\", and 日本語",
                      collector_mode="assisted")
        s.add(r1); s.flush()
        s.add(ResponseLabel(response_id=r1.id, analysis_run_id=ar.id,
                            interpretation="gpu", galleria_score=3, own_group_score=3))
        s.add(BrandMention(response_id=r1.id, analysis_run_id=ar.id,
                           brand="GALLERIA", rank=1, recommended=True, score=3))
        s.add(Citation(response_id=r1.id, position=1,
                       url_raw="https://example.com/a", url_canonical="https://example.com/a",
                       domain="example.com", citation_type="third_party"))

        # Huge answer to catch the XLSX truncation path.
        big = "あ" * (XLSX_CELL_LIMIT + 500)
        r2 = Response(run_id=run.id, ai_id="A3", question_version_id=qv_q01, attempt=1,
                      status="ok", text=big, collector_mode="automatic")
        s.add(r2); s.flush()
        s.add(ResponseLabel(response_id=r2.id, analysis_run_id=ar.id,
                            interpretation="gpu", galleria_score=1, own_group_score=1))

        s.add(Site(url_canonical="https://example.com/a", domain="example.com",
                   first_seen_run_id=run.id, operator="Example Media"))
        s.add(SiteObservation(
            url_canonical="https://example.com/a", run_id=run.id, analysis_run_id=ar.id,
            site_category="major_media", category_reason="seeded domain",
            affiliate_networks=["A8.net"], galleria_listed=True, galleria_position=2,
            galleria_models=["GALLERIA XA7C-R57"], competitors_listed=["FRONTIER"],
            matched_competitors=["FRONTIER"], last_updated="2026-11-01",
            contribution="medium", next_action="Monitor; improve GALLERIA entry",
            priority=2, consecutive_months=1, citation_count=1, fetch_status="ok",
        ))
        s.commit()
    yield c


# CSV ---------------------------------------------------------------------------
def test_responses_csv_utf8_bom_and_quoting(client):
    r = client.get("/api/export/responses.csv", params=[("months", "2026-11")])
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    assert r.headers["content-disposition"].endswith('_2026-11.csv"')
    # UTF-8 BOM so Excel detects the encoding and shows Japanese correctly.
    assert r.content.startswith(b"\xef\xbb\xbf")
    text = r.content.decode("utf-8-sig")
    # QUOTE_ALL means every cell is quoted; the embedded newline stays in the cell.
    assert '"Line 1\nLine 2 with ""quotes"", and 日本語"' in text
    assert "GALLERIA(1)" in text  # the mention summary column


def test_citations_csv(client):
    r = client.get("/api/export/citations.csv")
    text = r.content.decode("utf-8-sig")
    header = text.splitlines()[0]
    assert "url_canonical" in header and "citation_type" in header
    assert "https://example.com/a" in text


def test_sites_csv(client):
    r = client.get("/api/export/sites.csv")
    text = r.content.decode("utf-8-sig")
    assert "https://example.com/a" in text
    assert "major_media" in text and "A8.net" in text


# XLSX --------------------------------------------------------------------------
def test_responses_xlsx_truncates_long_cells(client):
    r = client.get("/api/export/responses.xlsx")
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content), read_only=True)
    ws = wb.active
    # Header + 2 data rows.
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][0] == "response_id"
    # Find the "text" column index.
    text_col = rows[0].index("text")
    cells = [row[text_col] for row in rows[1:]]
    for c in cells:
        assert c is not None
        assert len(c) <= XLSX_CELL_LIMIT
    assert any(c.endswith(XLSX_TRUNCATE_MARKER) for c in cells)


def test_sites_xlsx_opens_and_includes_row(client):
    r = client.get("/api/export/sites.xlsx")
    wb = load_workbook(io.BytesIO(r.content), read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][0] == "run_id"
    data_row = rows[1]
    # Columns are addressed by position matching SITE_COLUMNS; URL is third.
    assert data_row[2] == "https://example.com/a"


# Filters flow through ----------------------------------------------------------
def test_responses_filter_by_ai(client):
    import csv
    r = client.get("/api/export/responses.csv",
                   params=[("months", "2026-11"), ("ai", "A1")])
    text = r.content.decode("utf-8-sig")
    records = list(csv.reader(io.StringIO(text)))
    assert len(records) == 2  # header + one A1 row (multi-line cells don't add rows)
    ai_col = records[0].index("ai_id")
    assert records[1][ai_col] == "A1"


def test_filter_name_in_filename(client):
    r = client.get("/api/export/responses.csv",
                   params=[("months", "2026-11"), ("ai", "A1"), ("group", "A")])
    assert 'filename="responses_2026-11_ai-A1_g-A.csv"' in r.headers["content-disposition"]


# Monthly ZIP -------------------------------------------------------------------
def test_monthly_bundle(client):
    r = client.get("/api/export/monthly/1.zip")
    assert r.status_code == 200
    assert r.headers["content-disposition"].endswith('ai-rec-monitor_2026-11.zip"')
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        names = set(z.namelist())
        assert names == {"responses.csv", "citations.csv", "sites.csv", "README.txt"}
        readme = z.read("README.txt").decode("utf-8")
        assert "2026-11" in readme
        assert "qwen2.5:7b" in readme     # analyser model recorded
        assert "A1=assisted" in readme    # collector modes recorded
        # Exports inside the ZIP must have the BOM too.
        assert z.read("responses.csv").startswith(b"\xef\xbb\xbf")


def test_monthly_bundle_unknown_run(client):
    assert client.get("/api/export/monthly/9999.zip").status_code == 404
