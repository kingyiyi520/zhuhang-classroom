import hashlib
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB = Path(os.environ.get("CLASSROOM_DB", Path(__file__).resolve().parent.parent / ".runtime" / "classroom.db"))


@contextmanager
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=8)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("""CREATE TABLE IF NOT EXISTS mistakes (
            owner TEXT NOT NULL, fingerprint TEXT NOT NULL, topic TEXT NOT NULL,
            title TEXT NOT NULL, detail TEXT NOT NULL, language TEXT NOT NULL,
            course TEXT NOT NULL, source TEXT NOT NULL, line INTEGER,
            created TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
            PRIMARY KEY(owner, fingerprint))""")
        db.execute("""CREATE TABLE IF NOT EXISTS practice_progress (
            owner TEXT NOT NULL, course TEXT NOT NULL, language TEXT NOT NULL,
            attempts INTEGER NOT NULL, best_score INTEGER NOT NULL, completed INTEGER NOT NULL,
            PRIMARY KEY(owner, course, language))""")


def save(owner, language, course, code, findings, grade=None):
    with connect() as db:
        for issue in findings:
            if issue["level"] == "hint":
                continue
            key = "\0".join((language, course, code, issue["key"], str(issue["line"])))
            fingerprint = hashlib.sha256(key.encode()).hexdigest()
            db.execute("""INSERT OR IGNORE INTO mistakes
                       (owner,fingerprint,topic,title,detail,language,course,source,line)
                       VALUES (?,?,?,?,?,?,?,?,?)""", (owner, fingerprint, issue["topic"], issue["title"],
                       issue["detail"], language, course, code, issue["line"]))
        if grade:
            db.execute("""INSERT INTO practice_progress (owner,course,language,attempts,best_score,completed)
                       VALUES (?,?,?,1,?,?)
                       ON CONFLICT(owner,course,language) DO UPDATE SET
                         attempts = attempts + 1,
                         best_score = max(best_score, excluded.best_score),
                         completed = max(completed, excluded.completed)""",
                       (owner, course, language, grade["score"], int(grade["passed"])))


def practice_progress(owner):
    with connect() as db:
        rows = db.execute("""SELECT course,language,attempts,best_score,completed
                             FROM practice_progress WHERE owner=?""", (owner,)).fetchall()
    return [{**dict(row), "completed": bool(row["completed"])} for row in rows]


def all_entries(owner):
    with connect() as db:
        rows = db.execute("""SELECT fingerprint,topic,title,detail,language,course,source,line,created
                             FROM mistakes WHERE owner=? ORDER BY created DESC,rowid DESC""", (owner,)).fetchall()
    return [dict(row) for row in rows]

