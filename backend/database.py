"""Shared SQLite lifecycle. One connection per unit of work."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


@contextmanager
def connection(path, *, readonly=False):
    uri = Path(path).resolve().as_uri()
    with closing(sqlite3.connect(uri + ("?mode=ro" if readonly else ""), uri=True)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA recursive_triggers = ON")
        with db:
            db.execute("BEGIN" if readonly else "BEGIN IMMEDIATE")
            yield db


def initialize(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with connection(path) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 1:
            return
        if version != 0:
            raise RuntimeError("Unknown database version")
        # executescript would commit the active transaction before running DDL.
        statement = ""
        for line in Path(__file__).with_name("schema.sql").read_text(encoding="utf8").splitlines(True):
            statement += line
            if sqlite3.complete_statement(statement):
                db.execute(statement)
                statement = ""
        if statement.strip():
            raise RuntimeError("Incomplete schema")
        db.execute("PRAGMA user_version = 1")
