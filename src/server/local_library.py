"""Index references to course files on this Mac without copying document contents."""

import os
import plistlib
import re
import stat
import subprocess  # noqa: TID251
from pathlib import Path

from src.python.reading_notes import MAX_READING_BYTES
from src.server.document_preview import SUPPORTED, preview

DOWNLOADS = Path.home() / "Downloads"
COURSEWORK = Path.home() / "Library/CloudStorage/OneDrive-BabsonCollege/Coursework"
ORIGIN = re.compile(r"https://babson\.instructure\.com/courses/(\d+)/files/(\d+)(?:[/?#]|$)")


def canvas_source(path):
    attr = subprocess.run(
        ["/usr/bin/xattr", "-px", "com.apple.metadata:kMDItemWhereFroms", str(path)],
        capture_output=True,
        timeout=3,
    )
    if attr.returncode:
        return None
    try:
        for url in plistlib.loads(bytes.fromhex(attr.stdout.decode())):
            match = ORIGIN.match(url)
            if match:
                return match.groups()
    except (TypeError, ValueError, plistlib.InvalidFileException):
        pass
    return None


def catalog():
    result, downloads = {}, {}
    if DOWNLOADS.is_dir():
        for path in DOWNLOADS.iterdir():
            if path.suffix.lower() not in SUPPORTED or path.is_symlink() or not path.is_file():
                continue
            source = canvas_source(path)
            if source and (
                source not in downloads or path.stat().st_mtime > downloads[source].stat().st_mtime
            ):
                downloads[source] = path
    for (course, _), path in downloads.items():
        result.setdefault(f"Canvas course {course}", []).append(path)
    for directory, folders, files in os.walk(COURSEWORK):
        folders[:] = [
            f
            for f in folders
            if not f.startswith(".")
            and not (Path(directory) / f).is_symlink()
            and f not in ("node_modules", "__pycache__")
        ]
        for name in files:
            path = Path(directory) / name
            if (
                name.startswith((".", "~$"))
                or path.suffix.lower() not in SUPPORTED
                or path.is_symlink()
            ):
                continue
            parts = path.relative_to(COURSEWORK).parts
            result.setdefault(parts[0] if len(parts) > 1 else "General coursework", []).append(path)
    return {
        course: sorted(files, key=lambda p: p.name.casefold())
        for course, files in sorted(result.items())
    }


def open_saved(path):
    resolved = path.resolve(strict=True)
    if resolved != path or not (
        resolved.is_relative_to(COURSEWORK)
        or resolved.is_relative_to(ATLAS_COURSES)
        or resolved.parent == DOWNLOADS
    ):
        raise ValueError("The file has moved. Refresh the course list.")
    with os.fdopen(os.open(resolved, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_READING_BYTES:
            raise ValueError("Choose a nonempty document up to 8 MB.")
        data = handle.read(MAX_READING_BYTES + 1)
    return preview(path.name, data)


ATLAS_COURSES = Path.home() / "Atlas/Projects/Coursework"


def current_courses(groups):
    """Read this Mac's saved roster independently of the number of local files."""
    import json

    roster_file = (
        Path.home() / "Library/Application Support/Atlas Reader Class/course-dashboard.json"
    )
    if not roster_file.is_file():
        return "", {}
    roster = json.loads(roster_file.read_text())
    entries = {}
    for course in roster["courses"]:
        documents = set(groups.get("Canvas course " + course["id"], []))
        for relative in course["folders"]:
            root = (ATLAS_COURSES / relative).resolve()
            if not root.is_relative_to(ATLAS_COURSES):
                continue
            for directory, folders, files in os.walk(root):
                folders[:] = [
                    d
                    for d in folders
                    if not d.startswith(".")
                    and d
                    not in {
                        "Atlas Reader",
                        "node_modules",
                        "__pycache__",
                        "cicd-demo",
                        "supabase-demo",
                        "Setup Scripts",
                    }
                    and not (Path(directory) / d).is_symlink()
                ]
                for name in files:
                    path = Path(directory) / name
                    if (
                        path.suffix.lower() in SUPPORTED
                        and not name.startswith((".", "~$"))
                        and not path.is_symlink()
                    ):
                        documents.add(path)
        entries[course["name"]] = sorted(documents, key=lambda p: (p.name.casefold(), str(p)))
    return roster["term"], entries
