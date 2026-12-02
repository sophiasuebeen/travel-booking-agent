"""Point the app at a throwaway SQLite database and fixtures before anything imports app.db."""
import os
import tempfile
from pathlib import Path

_db_file = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["USE_FIXTURES"] = "1"
os.environ["REDIS_URL"] = "redis://localhost:1/0"  # nothing listens here; cache must degrade gracefully

from app.db import Base, engine  # noqa: E402
from app import db_models  # noqa: E402,F401

Base.metadata.create_all(engine)
