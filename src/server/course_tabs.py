"""Open an explicitly selected Canvas file through the owner's Chrome UI on macOS."""

import plistlib
import re
import subprocess  # noqa: TID251
import time
from pathlib import Path
from urllib.parse import urlsplit  # noqa: TID251

from src.server.document_preview import SUPPORTED, preview
from src.python.reading_notes import MAX_READING_BYTES, open_reading

FILE = re.compile(r"/courses/[1-9]\d*/files/[1-9]\d*/?")
DOWNLOADS = Path.home() / "Downloads"


def course_path(url):
    parts = urlsplit(url)
    if (
        parts.scheme == "https"
        and parts.netloc == "babson.instructure.com"
        and FILE.fullmatch(parts.path)
    ):
        return parts.path.rstrip("/")
    return None


def chrome_tabs():
    script = """
tell application "Google Chrome"
set resultRows to ""
repeat with w in windows
repeat with t in tabs of w
set u to URL of t
if u starts with "https://babson.instructure.com/courses/" and u contains "/files/" then
set resultRows to resultRows & (id of t as text) & (ASCII character 9) & u & (ASCII character 9) & (title of t as text) & linefeed
end if
end repeat
end repeat
return resultRows
end tell"""
    output = subprocess.run(
        ["/usr/bin/osascript", "-e", script], capture_output=True, text=True, timeout=8, check=True
    ).stdout
    rows = []
    for line in output.splitlines():
        fields = line.split("\t", 2)
        if len(fields) == 3 and fields[0].isdigit() and course_path(fields[1]):
            rows.append((int(fields[0]), course_path(fields[1]), fields[2]))
    return rows


def provenance(path, source):
    output = subprocess.run(
        ["/usr/bin/xattr", "-px", "com.apple.metadata:kMDItemWhereFroms", str(path)],
        capture_output=True,
        timeout=3,
    )
    if output.returncode:
        return False
    try:
        urls = plistlib.loads(bytes.fromhex(output.stdout.decode()))
        return any(course_path(u) == source for u in urls)
    except (ValueError, TypeError, plistlib.InvalidFileException):
        return False


def read_tab(row):
    tab_id, source, _ = row
    existing = {p for p in DOWNLOADS.iterdir() if p.suffix.lower() in SUPPORTED}
    previous = subprocess.run(
        [
            "/usr/bin/osascript",
            "-e",
            'tell application "Google Chrome" to get id of active tab of front window',
        ],
        capture_output=True,
        text=True,
    ).stdout.strip()
    try:
        selected = subprocess.run(
            [
                "/usr/bin/osascript",
                "-e",
                f'''tell application "Google Chrome"
repeat with w in windows
repeat with i from 1 to count tabs of w
if (id of tab i of w as text) is "{int(tab_id)}" then
set active tab index of w to i
set index of w to 1
activate
reload tab i of w
return URL of tab i of w
end if
end repeat
end repeat
end tell''',
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        if course_path(selected.stdout.strip()) != source:
            raise ValueError("The course tab has changed.")
        subprocess.run(
            [
                "/usr/bin/swift",
                str(Path(__file__).with_name("OpenCanvasFile.swift")),
                str(tab_id),
                source,
            ],
            capture_output=True,
            timeout=25,
            check=True,
        )
        for _ in range(80):
            for path in {
                p for p in DOWNLOADS.iterdir() if p.suffix.lower() in SUPPORTED
            } - existing:
                if (
                    not path.is_symlink()
                    and path.is_file()
                    and 0 < path.stat().st_size <= MAX_READING_BYTES
                    and provenance(path, source)
                ):
                    with path.open("rb") as file:
                        data = file.read(MAX_READING_BYTES + 1)
                    source = preview(path.name, data)
                    open_reading(*source)
                    return source
            time.sleep(0.25)
        raise ValueError(
            "Chrome did not finish the selected document in Downloads. Check the Canvas tab and Chrome download settings."
        )
    finally:
        if previous.isdigit():
            subprocess.run(
                [
                    "/usr/bin/osascript",
                    "-e",
                    f'tell application "Google Chrome" to repeat with w in windows\nrepeat with i from 1 to count tabs of w\nif (id of tab i of w as text) is "{int(previous)}" then set active tab index of w to i\nend repeat\nend repeat',
                ],
                capture_output=True,
                timeout=4,
            )
