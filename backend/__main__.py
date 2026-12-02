import threading
import time
import urllib.request
import webbrowser

import uvicorn

from . import config
from .app import create_app


def _open_when_ready(url: str, timeout: float = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url + "/health", timeout=2) as r:
                if r.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.5)


if __name__ == "__main__":
    url = f"http://{config.HOST}:{config.PORT}"
    threading.Thread(target=_open_when_ready, args=(url,), daemon=True).start()
    print(f"AI Recommendation Monitor: {url}  (Ctrl+C to stop)")
    uvicorn.run(create_app(), host=config.HOST, port=config.PORT)
