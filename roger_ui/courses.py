from html.parser import HTMLParser

import streamlit as st
import subprocess  # noqa: TID251
from roger_ui.syllabus import syllabus_control
from src.server.document_preview import SUPPORTED, preview
from src.server.course_tabs import chrome_tabs, read_tab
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
    st.subheader("Courses")
    if st.get_option("server.address") not in ("127.0.0.1", "localhost", "::1"):
        st.info("The saved Babson connection is available in Roger’s local preview.")
        return
    syllabus_control()
    with st.expander("Open a document from signed-in Chrome", expanded=True):
        if st.button("Find open Canvas files"):
            try:
                st.session_state.canvas_file_tabs = chrome_tabs()
            except (OSError, subprocess.SubprocessError):
                st.warning("Chrome could not list your open Canvas files.")
        tabs = st.session_state.get("canvas_file_tabs")
        if tabs:
            row = st.selectbox("Course file", tabs, format_func=lambda item: item[2])
            if st.button("Read course document", type="primary"):
                try:
                    with st.spinner("Opening the selected Canvas document…"):
                        st.session_state.course_reading = read_tab(row)
                    st.session_state.open_reader = True
                    st.rerun()
                except (ValueError, OSError, subprocess.SubprocessError):
                    st.error(
                        "Roger could not open that document. Check that the file page is open in signed-in Chrome and downloads go to Downloads."
                    )
        elif tabs == []:
            st.info(
                "Open a document’s file page in your Canvas course, then find open files again."
            )
    if not st.toggle("Use Canvas API connection", value=False):
        return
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
        section = st.radio("Browse", list(SECTIONS), horizontal=True)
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
                "Babson rejected the saved token. Open Canvas connection and enter a current token."
            )
            return
        st.warning(
            str(error) if type(error) is ValueError else "Canvas is unavailable. Try refreshing."
        )
