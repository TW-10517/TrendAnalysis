import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.db import init_db, make_engine, session_factory  # noqa: E402
from backend.seed import seed  # noqa: E402


@pytest.fixture()
def session(tmp_path):
    engine = make_engine(tmp_path / "test.sqlite3")
    init_db(engine)
    factory = session_factory(engine)
    s = factory()
    seed(s)
    s.commit()
    yield s
    s.close()
    engine.dispose()


@pytest.fixture()
def fixtures() -> Path:
    return ROOT / "tests" / "fixtures"
