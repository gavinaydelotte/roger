"""Local course library and fixed syllabus shortcut."""

import re
import streamlit as st
from src.server.local_library import catalog, current_courses, open_saved


def library():
    if "local_catalog" not in st.session_state:
        try:
            st.session_state.local_catalog = catalog()
            st.session_state.roster = current_courses(st.session_state.local_catalog)
        except OSError:
            st.warning("Roger could not read your coursework folders.")
            return
    groups = st.session_state.local_catalog
    term, current = st.session_state.get("roster", ("", {}))
    if not groups and not current:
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

    if current:
        st.subheader("Current courses")
        st.caption(f"{term} · Saved course list")
    names = list(current)
    for offset in range(0, len(names), 2):
        columns = st.columns(2)
        for column, name in zip(columns, names[offset : offset + 2]):
            with column.container(border=True, key=f"course_card_{names.index(name)}"):
                st.markdown("**" + name + "**")
                count = len(current[name])
                st.caption(f"{count} saved document" + ("" if count == 1 else "s"))
                if st.button("Open course", key="open_" + name, width="stretch"):
                    st.session_state.chosen_course = name
    with st.expander("Other saved coursework", expanded=not bool(current)):
        other = st.selectbox("Course folder", list(groups), format_func=label, index=None)
        if other and st.button("Open folder"):
            st.session_state.chosen_course = other
        if st.button("Refresh saved files"):
            st.session_state.pop("local_catalog", None)
            st.rerun()
    course = st.session_state.get("chosen_course")
    if course not in current and course not in groups:
        return
    st.subheader(course if course in current else label(course))
    section = st.radio("Show", ["Documents", "Syllabus"], horizontal=True, key="view_" + course)
    files = current[course] if course in current else groups[course]
    if section == "Syllabus":
        files = [p for p in files if re.search(r"syllab|course outline", p.name, re.I)]
    if not files:
        st.info(
            "No saved syllabus was found for this course."
            if section == "Syllabus"
            else "No documents are saved for this course yet."
        )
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
