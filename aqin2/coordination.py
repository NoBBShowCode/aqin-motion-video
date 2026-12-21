"""Cross-process write serialization, independent from long-running browser jobs."""
from contextlib import contextmanager
import sqlite3


@contextmanager
def transaction(project):
    directory = project.path / ".aqin"
    directory.mkdir(exist_ok=True)
    db = sqlite3.connect(directory / "engine.sqlite", timeout=30)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()
