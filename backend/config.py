"""Runtime settings. Everything is local: the server only listens on 127.0.0.1."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("AIREC_DATA_DIR", ROOT / "data"))
DB_PATH = Path(os.environ.get("AIREC_DB", DATA_DIR / "airec.sqlite3"))
RUNS_DIR = DATA_DIR / "runs"

HOST = "127.0.0.1"  # never bind to other interfaces (REQ-NF3)
PORT = int(os.environ.get("AIREC_PORT", "8765"))

OLLAMA_URL = os.environ.get("AIREC_OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("AIREC_OLLAMA_MODEL", "qwen2.5:7b")  # installed on the run PC; CPU only (D-012)
