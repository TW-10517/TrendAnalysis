"""Start the app: python -m backend [--open]. Binds to 127.0.0.1 only."""
import argparse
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
    print(f"Server did not answer within {timeout:.0f}s; open {url} manually.")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--open", action="store_true", help="open the dashboard once the server is ready")
    a = p.parse_args()
    url = f"http://{config.HOST}:{config.PORT}"
    if a.open:
        threading.Thread(target=_open_when_ready, args=(url,), daemon=True).start()
    print(f"AI Recommendation Monitor: {url}  (Ctrl+C to stop)")
    uvicorn.run(create_app(), host=config.HOST, port=config.PORT)


if __name__ == "__main__":
    main()
