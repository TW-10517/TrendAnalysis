"""Phase 2 tests: adapters on saved pages (T-006), assisted capture (T-004), agent import format (T-005), run controller (T-007)."""
import json

import pytest
from sqlalchemy import select

from backend.db import init_db, make_engine, session_factory
from backend.importer import validate_folder
from backend.models import Citation, Response, Run
from backend.seed import seed
from collector.adapters import ADAPTERS
from collector.extract import Extraction, detect_block
from collector.runner import RunController


def page(fixtures, name):
    return (fixtures / "pages" / name).read_text(encoding="utf-8")


def test_chatgpt_extract(fixtures):
    ex = ADAPTERS["A1"].extract(page(fixtures, "chatgpt.html"))
    assert ex.status == "ok" and ex.model_name == "gpt-5"
    assert "GALLERIA XA7C-R57" in ex.text and "Copy" not in ex.text
    urls = [c.url for c in ex.citations]
    assert urls[0].startswith("https://www.dospara.co.jp/gamepc/ai.html")
    from analysis.urls import domain_of
    assert not any(domain_of(u).endswith("chatgpt.com") for u in urls)  # the AI's own links are not citations
    placements = {c.url: c.placement for c in ex.citations}
    assert placements["https://kakaku.com/item/123/"] == "product_card"
    assert placements["https://pc.watch.impress.co.jp/docs/ai.html"] == "related"
    assert ex.citations[0].galleria_nearby is True and ex.citations[1].galleria_nearby is False
    assert [c.position for c in ex.citations] == [1, 2, 3, 4]


def test_google_overview_extract(fixtures):
    ex = ADAPTERS["A3"].extract(page(fixtures, "google_overview.html"))
    assert ex.status == "ok" and ex.text.startswith("AI用途に強いBTOメーカー")
    assert "organic result" not in ex.text
    assert len(ex.citations) == 3
    assert ex.citations[0].anchor == "1"  # footnote number kept as the anchor
    assert ex.citations[1].galleria_nearby is True


def test_google_no_overview_and_block(fixtures):
    assert ADAPTERS["A3"].extract(page(fixtures, "google_no_overview.html")).status == "not_shown"
    ex = ADAPTERS["A3"].extract(page(fixtures, "google_sorry.html"), "https://www.google.co.jp/sorry/index")
    assert ex.status == "blocked_captcha"


def test_google_mode_extract(fixtures):
    ex = ADAPTERS["A3b"].extract(page(fixtures, "google_mode.html"))
    assert ex.status == "ok" and "VRAM 16GB" in ex.text
    assert [c.placement for c in ex.citations] == ["body", "related"]  # duplicate in sidebar dropped


def test_perplexity_extract(fixtures):
    ex = ADAPTERS["A4"].extract(page(fixtures, "perplexity.html"))
    assert ex.status == "ok"
    assert [c.anchor for c in ex.citations[:2]] == ["[1]", "[2]"]
    assert ex.citations[2].url == "https://gamingpcs.jp/ai/" and ex.citations[2].placement == "related"
    assert ex.special == "collapsed" and ex.collapsed_count == 3


@pytest.mark.parametrize("html,status", [
    ("<p>Verify you are human</p>", "blocked_captcha"),
    ("<p>You've reached our limit of messages</p>", "rate_limited"),
    ("<p>Log in to continue</p>", "login_wall"),
    ("<p>普通の回答</p>", None),
])
def test_detect_block(html, status):
    got = detect_block(html)
    assert (got[0] if got else None) == status


def test_agent_prompt_documents_every_status():
    from backend.models import STATUS_CODES
    from backend import config
    text = (config.ROOT / "collector/agent/AGENT_PROMPT.md").read_text(encoding="utf-8")
    for code in STATUS_CODES:
        if code != "not_collected_other":
            assert f"`{code}`" in text


# ---- run controller with a fake browser -----------------------------------------------------------
class FakePage:
    def __init__(self, html):
        self.html, self.url = html, "https://example.test/"

    def content(self):
        return self.html

    def screenshot(self, full_page=True):
        return b"\x89PNG fake"

    def goto(self, url, wait_until=None):
        self.url = url


class FakeWorker:
    def __init__(self, html):
        self.p = FakePage(html)

    def page(self, ai_id):
        return self.p

    def call(self, fn, timeout=300):
        return fn(self)


class FakeAdapter:
    def __init__(self, ai_id, results):
        self.ai_id, self.results, self.home_url = ai_id, list(results), "https://example.test/"

    def asks_by_url(self):
        return False

    def extract(self, html, url=""):
        return Extraction(text="answer", citations=[])

    def collect(self, page, question):
        ex = self.results.pop(0)
        return ex, "<html></html>"


@pytest.fixture()
def factory(tmp_path):
    engine = make_engine(tmp_path / "r.sqlite3")
    init_db(engine)
    f = session_factory(engine)
    with f() as s:
        seed(s)
        s.commit()
    return f


def test_assisted_capture_resume_and_finish(factory, tmp_path, fixtures):
    rc = RunController(factory, tmp_path / "runs", worker=FakeWorker(page(fixtures, "chatgpt.html")))
    run_id = rc.create_run("2026-12", "test", ["Q01", "Q08", "N01"], {"A1": "assisted"})
    assert [i.key for i in rc.plan(run_id)] == ["A1-Q01-1", "A1-Q01-2", "A1-Q08-1", "A1-Q08-2", "A1-N01-1"]
    first = rc.assisted_open(run_id, "A1")
    assert first.key == "A1-Q01-1"
    rc.assisted_capture(run_id, "A1")
    rc.assisted_capture(run_id, "A1", status="login_wall", reason="login prompt")
    # a new controller (e.g. after a crash) resumes at the next item
    rc2 = RunController(factory, tmp_path / "runs", worker=FakeWorker("<html></html>"))
    assert rc2.pending(run_id)[0].key == "A1-Q08-1"
    p = rc2.progress(run_id)["per_ai"]["A1"]
    assert p["done"] == 2 and p["failed"] == 1 and p["total"] == 5
    rc2.finish(run_id)
    with factory() as s:
        run = s.get(Run, run_id)
        assert run.status == "collected" and "A1" in run.ai_timings
        resp = s.scalars(select(Response).where(Response.run_id == run_id).order_by(Response.id)).all()
        assert [r.status for r in resp] == ["ok", "login_wall"]
        assert resp[0].collector_mode == "assisted" and resp[0].screenshot_path.endswith(".png")
        assert s.scalar(select(Citation).where(Citation.response_id == resp[0].id)) is not None


def test_automatic_loop_stops_ai_on_block(factory, tmp_path):
    results = [Extraction(text="a1"), Extraction(status="blocked_captcha", status_reason="bot check"), Extraction(text="never")]
    rc = RunController(factory, tmp_path / "runs", worker=FakeWorker(""), adapters={"A1": FakeAdapter("A1", results)}, pause=(0, 0))
    run_id = rc.create_run("2026-12", "auto", ["Q01", "Q02"], {"A1": "automatic"}, attempts={"A": 1})
    rc.start_automatic(run_id)
    rc._threads[run_id].join(5)
    lines = [json.loads(l) for l in (rc.folder(run_id) / "responses.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [l["status"] for l in lines] == ["ok", "blocked_captcha"]
    validate_folder(rc.folder(run_id), factory())  # the collect folder is a valid import


def test_unknown_question_rejected(factory, tmp_path):
    rc = RunController(factory, tmp_path / "runs", worker=FakeWorker(""))
    with pytest.raises(ValueError):
        rc.create_run("2026-12", "x", ["Q99"], {"A1": "assisted"})
