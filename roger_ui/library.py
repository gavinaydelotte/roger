"""Local course library and fixed syllabus shortcut."""

import re
import streamlit as st
from src.server.local_library import catalog, open_saved


def library():
    refresh = st.button("Refresh saved files")
    if "local_catalog" not in st.session_state or refresh:
        try:
            st.session_state.local_catalog = catalog()
        except OSError:
            st.warning("Roger could not read your coursework folders.")
            return
    groups = st.session_state.local_catalog
    if not groups:
        st.info(
            "Saved Canvas downloads and documents in your Babson OneDrive Coursework folder appear here."
        )
        return

    def label(key):
        if key.startswith("Canvas course "):
            for file in groups[key]:
                code = re.match(r"([A-Z]{2,5})[ -]?(\d{4})\b", file.name)
                if code:
                    return f"{code[1]} {code[2]} · Canvas downloads"
        return key

    course = st.selectbox(
        "My courses", list(groups), format_func=label, index=None, placeholder="Choose a course"
    )
    if not course:
        return
    section = st.radio("Show", ["Documents", "Syllabus"], horizontal=True)
    files = groups[course]
    if section == "Syllabus":
        files = [p for p in files if re.search(r"syllab|course outline", p.name, re.I)]
    if not files:
        st.info("No saved syllabus was found for this course.")
        return
    path = st.selectbox("Saved document", files, format_func=lambda p: p.name)
    if st.button("Open in reader", type="primary"):
        try:
            st.session_state.course_reading = open_saved(path)
        except (OSError, ValueError) as error:
            st.error(
                str(error)
                if isinstance(error, ValueError)
                else "This file is unavailable on this Mac. Check its OneDrive download status."
            )
            return
        st.session_state.open_reader = True
        st.rerun()
