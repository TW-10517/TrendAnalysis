"""ChatGPT changed its page (Dec 2026). These run the real adapter in a real Chrome against
(1) the logged-out page saved on the user's PC and (2) a stand-in that streams an answer."""
import shutil

import pytest

from collector.adapters.base import WaitConfig
from collector.adapters.chatgpt import ChatGPTAdapter

CHROME = shutil.which("google-chrome") or shutil.which("chrome")
pytestmark = pytest.mark.skipif(CHROME is None, reason="needs Chrome")


@pytest.fixture()
def page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1400, "height": 900}, java_script_enabled=True)
        yield pg
        b.close()


def test_finds_question_box_and_send_button_on_saved_page(page, fixtures):
    html = (fixtures / "pages" / "chatgpt-2026-12-loggedout.html").read_text(encoding="utf-8")
    page.route("**/*", lambda r: r.abort())  # offline: the saved page's scripts must not load
    page.set_content(html, wait_until="domcontentloaded")
    a = ChatGPTAdapter()
    box = a.visible(page, a.input_selector, timeout=5)
    assert box.get_attribute("name") == "prompt"
    # the send button is in the page but only shown once text is typed (by the site's scripts);
    # submit() presses Enter when it is not visible
    assert page.locator(a.send_selector).count() >= 1


STANDIN = """<main><div id="log"></div>
<form onsubmit="event.preventDefault(); ask();"><textarea name="prompt" style="width:400px"></textarea>
<textarea id="mobile-composer-prompt" name="prompt" style="display:none"></textarea>
<button type="submit" aria-label="メッセージを送信します">→</button></form></main>
<script>
function ask(){
  const q = document.querySelector('textarea[name=prompt]').value;
  const log = document.getElementById('log');
  log.insertAdjacentHTML('beforeend', '<p>'+q+'</p><div id="a"></div><button id="stop" aria-label="ストリーミングの停止">■</button>');
  const words = ['画像生成AIには', 'GPU搭載PCが向いています。', 'おすすめは GALLERIA XA7C-R47 と', 'マウスコンピューター DAIV です。',
                 '<a href="https://www.dospara.co.jp/gamepc/">ドスパラ</a>'];
  let i = 0; const t = setInterval(() => { document.getElementById('a').innerHTML += words[i++] + ' ';
    if (i === words.length) { clearInterval(t); document.getElementById('stop').remove(); } }, 400);
}
</script>"""


def test_types_question_waits_for_stream_and_reads_answer_without_marker(page):
    page.set_content(STANDIN)
    a = ChatGPTAdapter()
    a.wait = WaitConfig(max_seconds=20, stable_seconds=1.5, poll=0.3)  # instance copy, not the shared default
    q = "画像生成AIにおすすめのPCは？"
    a.submit(page, q)
    assert a.wait_done(page)
    ex = a.extract(page.content(), page.url)
    assert ex.status == "ok" and "GALLERIA XA7C-R47" in ex.text and "DAIV" in ex.text
    assert "check this answer" in ex.status_reason  # read by the fallback, flagged for review
    assert [c.url for c in ex.citations] == ["https://www.dospara.co.jp/gamepc/"]
