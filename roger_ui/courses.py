from html.parser import HTMLParser

import streamlit as st
from roger_ui.library import library
from roger_ui.offline import sample_course
from src.server.document_preview import SUPPORTED, preview
from src.server.streamlit_canvas import ORIGIN, download, owner_token, request_page, save_connection

SECTIONS = {
    "Assignments": "assignments",
    "Modules": "modules",
    "Files": "files",
    "Discussions": "discussion_topics",
    "Announcements": "discussion_topics?only_announcements=true",
}


def listing(path, token):
    url = ORIGIN + "/api/v1/" + path + ("&" if "?" in path else "?") + "per_page=100"
    cache = st.session_state.setdefault("canvas_pages", {})
    if url not in cache:
        page, rows = url, []
        for _ in range(30):
            items, page = request_page(page, token)
            rows.extend(items)
            if not page:
                break
        else:
            raise ValueError("Course list exceeds the current page limit.")
        if len(cache) >= 30:
            cache.pop(next(iter(cache)))
        cache[url] = rows
    return cache[url]


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def clear_connection():
    for key in ("canvas_pages", "course_reading", "canvas_reconnect"):
        st.session_state.pop(key, None)


def dashboard():
    local = st.get_option("server.address") in ("127.0.0.1", "localhost", "::1")
    sources = ["Saved coursework", "Sample course", "Live Canvas"] if local else ["Sample course"]
    view = st.radio("Course source", sources, horizontal=True, key="course_source")
    if view == "Sample course":
        sample_course()
        return
    if view == "Saved coursework":
        library()
        return
    if not st.session_state.get("canvas_requested"):
        if not st.button("Connect to Babson Canvas", type="primary"):
            return
        st.session_state.canvas_requested = True
    try:
        with st.expander(
            "Canvas connection", expanded=st.session_state.get("canvas_reconnect", False)
        ):
            replacement = st.text_input(
                "Babson Canvas access token",
                type="password",
                key="session_canvas_token",
                on_change=clear_connection,
            )
            if replacement.strip() and st.button("Save connection on this Mac"):
                save_connection(replacement.strip())
                st.success("Verified and saved for future sessions.")
        token = replacement.strip() or owner_token()
        if st.button("Refresh courses"):
            st.session_state.pop("canvas_pages", None)
        courses = [c for c in listing("courses?enrollment_state=active", token) if c.get("name")]
        selected = st.selectbox("Course", courses, format_func=lambda c: c["name"], index=None)
        if not selected:
            return
        cid = int(selected["id"])
        section = st.radio("Browse", ["Syllabus", *SECTIONS], horizontal=True, index=1)
        if section == "Syllabus":
            detail, _ = request_page(
                ORIGIN + f"/api/v1/courses/{cid}?include[]=syllabus_body", token
            )
            body = PlainText()
            body.feed(detail.get("syllabus_body") or "")
            if body.parts:
                st.text(" ".join(body.parts))
            matches = listing(f"courses/{cid}/files?search_term=syllab", token)
            if matches:
                file = st.selectbox(
                    "Syllabus files", matches, format_func=lambda r: r["display_name"]
                )
                if st.button("Open in reader"):
                    st.session_state.course_reading = preview(
                        file["display_name"], download(cid, file, token)
                    )
                    st.session_state.open_reader = True
                    st.rerun()
            elif not body.parts:
                st.info(
                    "Canvas returned no syllabus text or file matching ‘syllab’ for this course."
                )
            return
        rows = listing(f"courses/{cid}/{SECTIONS[section]}", token)

        def title(row):
            return row.get("display_name") or row.get("title") or row.get("name") or str(row["id"])

        if not rows:
            st.info(f"No visible {section.lower()} in this course.")
            return
        item = st.selectbox(section, rows, format_func=title, key=f"item-{cid}-{section}")
        if section == "Modules":
            for entry in listing(f"courses/{cid}/modules/{int(item['id'])}/items", token):
                st.text(entry["title"])
        elif section == "Files":
            if title(item).lower().endswith(SUPPORTED) and st.button("Open in reader"):
                st.session_state.course_reading = preview(title(item), download(cid, item, token))
                st.session_state.open_reader = True
                st.rerun()
            else:
                st.caption(title(item))
        else:
            if item.get("due_at"):
                st.caption("Due " + item["due_at"])
            body = PlainText()
            body.feed(item.get("description") or item.get("message") or "")
            st.text(" ".join(body.parts).strip() or "No description.")
            if section == "Discussions":
                for reply in listing(
                    f"courses/{cid}/discussion_topics/{int(item['id'])}/entries", token
                ):
                    body = PlainText()
                    body.feed(reply.get("message") or "")
                    st.text(" ".join(body.parts))
    except (OSError, ValueError, KeyError) as error:
        if "401" in str(error):
            st.session_state.canvas_reconnect = True
            st.warning(
                "Babson rejected the saved connection. An administrator-issued Babson Canvas token can be saved under Canvas connection."
            )
            return
        st.warning(
            str(error) if type(error) is ValueError else "Canvas is unavailable. Try refreshing."
        )
