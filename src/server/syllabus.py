"""Course-scoped syllabus discovery through the user's signed-in Canvas UI."""

import json
import re
import subprocess  # noqa: TID251
from pathlib import Path

HOST = "https://babson.instructure.com"
COURSE = re.compile(r"/courses/([1-9]\d*)(?:/(?:[\w%./~-]+))?/?$")
SYLLABUS = re.compile(r"\bsyllab(?:us|i)\b|course outline", re.I)
INTRO = re.compile(r"welcome|start here|orientation|course info|overview|syllab", re.I)


class CanvasWindow:
    def __enter__(self):
        result = self.script(
            'tell application "Google Chrome" to tell front window to make new tab with properties {URL:"about:blank"}'
        )
        self.tab = int(re.search(r"tab id (\d+)", result)[1])
        return self

    @staticmethod
    def script(code):
        return subprocess.run(
            ["osascript", "-e", code], check=True, capture_output=True, text=True, timeout=10
        ).stdout.strip()

    def page(self, path):
        if path != "/courses" and not COURSE.fullmatch(path):
            raise ValueError("Unknown course address.")
        address = HOST + path
        landed = self.script(f'''tell application "Google Chrome"
activate
set targetTab to first tab of front window whose id is "{self.tab}"
set URL of targetTab to "{address}"
repeat 40 times
delay 0.12
if not loading of targetTab then exit repeat
end repeat
return URL of targetTab
end tell''')
        from urllib.parse import urlsplit  # noqa: TID251

        final = urlsplit(landed)
        if (
            final.scheme != "https"
            or final.netloc != "babson.instructure.com"
            or (
                final.path != path
                and not (
                    COURSE.fullmatch(final.path)
                    and final.path.split("/")[:3] == path.split("/")[:3]
                )
            )
        ):
            raise ValueError("Canvas redirected outside the course.")
        self.current_path = final.path
        output = subprocess.run(
            [
                "/usr/bin/swift",
                str(Path(__file__).with_name("CourseLinks.swift")),
                self.current_path,
            ],
            capture_output=True,
            check=True,
            timeout=20,
        )
        return json.loads(output.stdout)

    def __exit__(self, *args):
        try:
            self.script(
                f'tell application "Google Chrome" to close (first tab of front window whose id is "{self.tab}")'
            )
        except subprocess.SubprocessError:
            pass


def courses():
    with CanvasWindow() as window:
        links = window.page("/courses")["links"]
    return {
        item["path"].rstrip("/"): item["name"]
        for item in links
        if re.fullmatch(r"/courses/\d+/?", item["path"])
    }


def discover(base):
    if not re.fullmatch(r"/courses/[1-9]\d*", base):
        raise ValueError("Invalid course.")
    candidates, follows, missing = {}, {}, []
    with CanvasWindow() as window:

        def scan(path, origin):
            try:
                page = window.page(path)
            except (subprocess.SubprocessError, ValueError):
                missing.append(origin)
                return
            for link in page["links"]:
                target, name = link["path"].rstrip("/"), link["name"]
                if not target.startswith(base + "/") or not COURSE.fullmatch(target):
                    continue
                if target.endswith("/download"):
                    target = target[:-9]
                if target == base + "/assignments/syllabus":
                    continue
                if SYLLABUS.search(name) and target != path:
                    candidates.setdefault(target, {"name": name, "origin": origin})
                elif re.search(r"/(?:pages|discussion_topics)/[^/]+$", target):
                    follows.setdefault(target, name)
            if path == base + "/assignments/syllabus":
                lines = page["lines"]
                starts = [
                    i
                    for i, line in enumerate(lines)
                    if line.strip().lower() in ("course syllabus", "syllabus")
                ]
                if starts:
                    body = lines[starts[-1] + 1 :]
                    end = next(
                        (i for i, line in enumerate(body) if line.startswith("Course Summary")),
                        len(body),
                    )
                    content = "\n".join(body[:end]).strip()
                    if len(content) > 100:
                        candidates[path] = {
                            "name": "Course syllabus",
                            "origin": origin,
                            "text": content,
                        }

        for suffix, label in [
            ("", "Home"),
            ("/assignments/syllabus", "Syllabus"),
            ("/modules", "Modules"),
            ("/discussion_topics", "Discussions"),
            ("/files", "Files"),
            ("/pages", "Pages"),
        ]:
            scan(base + suffix, label)
        for path, name in sorted(follows.items(), key=lambda pair: not INTRO.search(pair[1]))[:12]:
            if candidates and not INTRO.search(name):
                break
            scan(path, name)
    return candidates, missing


def resolve_material(browser, base, target, item):
    """Resolve module and page links within the selected course."""
    from src.server.course_tabs import FILE, read_tab

    page = browser.page(target)
    actual = browser.current_path
    if not FILE.fullmatch(actual):
        files = {
            x["path"]: x
            for x in page["links"]
            if x["path"].startswith(base + "/")
            and FILE.fullmatch(x["path"])
            and SYLLABUS.search(x["name"])
        }
        if len(files) == 1:
            actual = next(iter(files))
            browser.page(actual)
        elif len(files) > 1:
            return None, {k: {"name": v["name"], "origin": item["name"]} for k, v in files.items()}
    if FILE.fullmatch(actual):
        return read_tab((browser.tab, actual, item["name"])), actual
    text = item.get("text") or "\n".join(page["lines"])
    if not text.strip():
        raise ValueError("No readable syllabus found.")
    return (item["name"] + ".txt", text.encode()), actual
