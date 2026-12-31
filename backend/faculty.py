"""Private single-faculty identity store. No academic tables or data here."""
import argparse
import getpass
import hashlib
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import time
import warnings
from contextlib import closing, contextmanager

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError

PRIVATE = Path(__file__).resolve().parents[1] / "data" / "faculty.sqlite3"
HASHER = PasswordHasher(type=Type.ID, memory_cost=65536, time_cost=3, parallelism=2,
                        salt_len=16, hash_len=32)
IDLE = int(os.getenv("TRACKER_IDLE_SECONDS", "1800"))
ABSOLUTE = int(os.getenv("TRACKER_ABSOLUTE_SECONDS", "28800"))
if min(IDLE, ABSOLUTE) < 1:
    raise ValueError("Session timeouts must be positive seconds.")
LIMIT, WINDOW, COOLDOWN = 5, 300, 300


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        yield db


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise RuntimeError("Use a local authentication database.")
    with transaction(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS faculty(
            id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL, verifier TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS sessions(
            digest TEXT PRIMARY KEY, origin TEXT NOT NULL, issued INTEGER NOT NULL, seen INTEGER NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS attempts(
            id INTEGER PRIMARY KEY CHECK(id=1), since INTEGER, failures INTEGER, until INTEGER)""")
        db.execute("INSERT OR IGNORE INTO attempts VALUES (1,0,0,0)")
    if os.name != "nt":
        path.chmod(0o600)


def configure(path, name, password, *, reset=False):
    if not 1 <= len(name) <= 128 or not name.isprintable() or name != name.strip():
        raise ValueError("Enter a username or email without surrounding spaces.")
    if not 15 <= len(password) <= 1024 or not password.strip():
        raise ValueError("Use a passphrase of 15 to 1024 characters.")
    initialize(path)
    verifier = HASHER.hash(password)
    with transaction(path) as db:
        if reset:
            if not db.execute("UPDATE faculty SET verifier=? WHERE name=?", (verifier, name)).rowcount:
                raise ValueError("Check the local faculty username and account setup.")
        elif db.execute("SELECT 1 FROM faculty").fetchone():
            raise ValueError("Faculty already configured. Use reset.")
        else:
            db.execute("INSERT INTO faculty VALUES (1,?,?)", (name, verifier))
        db.execute("DELETE FROM sessions")
        db.execute("UPDATE attempts SET since=0, failures=0, until=0")


def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def sign_in(path, origin, name, password, previous):
    # Serialize attempts for this single account, including concurrent requests.
    with transaction(path) as db:
        now = int(time.time())
        since, failures, until = db.execute("SELECT since, failures, until FROM attempts").fetchone()
        if until > now:
            return None, until - now
        if now - since >= WINDOW or until:
            since, failures = now, 0
        account = db.execute("SELECT name, verifier FROM faculty").fetchone()
        valid = False
        if account:
            try:
                valid = HASHER.verify(account[1], password) and name == account[0]
            except VerificationError:
                pass
        if not valid:
            failures += 1
            delay = COOLDOWN if failures >= LIMIT else 0
            db.execute("UPDATE attempts SET since=?,failures=?,until=?",
                       (since, failures, now + delay if delay else 0))
            return None, delay
        db.execute("UPDATE attempts SET since=0, failures=0, until=0")
        db.execute("DELETE FROM sessions WHERE digest=? OR issued<=? OR seen<=?",
                   (digest(previous), now - ABSOLUTE, now - IDLE))
        token = secrets.token_urlsafe(32)
        db.execute("INSERT INTO sessions VALUES (?,?,?,?)", (digest(token), origin, now, now))
        return token, 0


def lookup(path, origin, raw, touch):
    if not raw:
        return None
    key = digest(raw)
    with transaction(path) as db:
        now = int(time.time())
        row = db.execute("""SELECT name, issued, seen FROM sessions CROSS JOIN faculty
                            WHERE digest=? AND origin=?""", (key, origin)).fetchone()
        if not row:
            return None
        name, issued, seen = row
        if now >= min(issued + ABSOLUTE, seen + IDLE):
            db.execute("DELETE FROM sessions WHERE digest=?", (key,))
            return None
        if touch:
            seen = now
            db.execute("UPDATE sessions SET seen=? WHERE digest=?", (now, key))
        return dict(name=name, remaining=min(issued + ABSOLUTE, seen + IDLE) - now,
                    csrf=digest("csrf:" + raw))


def revoke(path, raw):
    with transaction(path) as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (digest(raw),))


def cli():
    parser = argparse.ArgumentParser(description="Manage the one local Student Tracker faculty account.")
    parser.add_argument("operation", choices=("setup", "reset"))
    args = parser.parse_args()
    if not sys.stdin.isatty():
        parser.error("Use a local interactive terminal.")
    warnings.simplefilter("error", getpass.GetPassWarning)
    name = input("Faculty username or email: ").strip()
    password = getpass.getpass("New passphrase (15–1024 characters): ")
    if password != getpass.getpass("Confirm passphrase: "):
        parser.error("Passphrases do not match.")
    try:
        configure(PRIVATE, name, password, reset=args.operation == "reset")
    except ValueError as error:
        parser.error(str(error))
    print("Faculty account saved. Previous sessions have been revoked.")


if __name__ == "__main__":
    cli()
