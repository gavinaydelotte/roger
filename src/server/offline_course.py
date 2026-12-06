"""Student-managed course material and tasks for the loopback-only local app."""

import hashlib
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from src.python.reading_notes import MAX_READING_BYTES
from src.server.document_preview import SUPPORTED

STORE = Path.home() / "Library/Application Support/Atlas Reader Class/offline-courses.sqlite"


@contextmanager
def database():
    STORE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(STORE)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS courses (name TEXT PRIMARY KEY)")
            db.execute("""CREATE TABLE IF NOT EXISTS documents
                       (course TEXT, name TEXT, digest TEXT, syllabus INTEGER, data BLOB,
                        PRIMARY KEY(course,name,digest))""")
            db.execute("""CREATE TABLE IF NOT EXISTS tasks
                       (id INTEGER PRIMARY KEY, course TEXT, title TEXT, due TEXT, done INTEGER DEFAULT 0,
                        UNIQUE(course,title,due))""")
            yield db
    finally:
        db.close()


def add_course(name):
    name = name.strip()
    if not 1 <= len(name) <= 100:
        raise ValueError("Enter a course name between 1 and 100 characters.")
    with database() as db:
        db.execute("INSERT OR IGNORE INTO courses VALUES (?)", (name,))
    return name


def courses():
    with database() as db:
        return [r[0] for r in db.execute("SELECT name FROM courses ORDER BY name COLLATE NOCASE")]


def save_document(course, name, data, syllabus):
    if Path(name).name != name or Path(name).suffix.lower() not in SUPPORTED:
        raise ValueError("Choose a supported course document.")
    if not 0 < len(data) <= MAX_READING_BYTES:
        raise ValueError("Choose a nonempty document up to 8 MB.")
    digest = hashlib.sha256(data).hexdigest()
    with database() as db:
        db.execute(
            """INSERT INTO documents VALUES (?,?,?,?,?)
                   ON CONFLICT(course,name,digest) DO UPDATE SET syllabus=excluded.syllabus""",
            (course, name, digest, int(syllabus), data),
        )


def documents(course):
    with database() as db:
        return db.execute(
            "SELECT name,digest,syllabus FROM documents WHERE course=? ORDER BY name", (course,)
        ).fetchall()


def contents(course, name, digest):
    with database() as db:
        row = db.execute(
            "SELECT data FROM documents WHERE course=? AND name=? AND digest=?",
            (course, name, digest),
        ).fetchone()
        if row is None:
            raise ValueError("This document is no longer available.")
        return row[0]


def add_task(course, title, due):
    if not title.strip():
        raise ValueError("Give the assignment a title.")
    with database() as db:
        db.execute(
            "INSERT OR IGNORE INTO tasks(course,title,due) VALUES (?,?,?)",
            (course, title.strip(), due),
        )


def tasks(course):
    with database() as db:
        return db.execute(
            "SELECT id,title,due,done FROM tasks WHERE course=? ORDER BY done,due,title", (course,)
        ).fetchall()


def set_done(course, task, done):
    with database() as db:
        db.execute("UPDATE tasks SET done=? WHERE id=? AND course=?", (int(done), task, course))
