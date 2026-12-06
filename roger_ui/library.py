"""Local course library and fixed syllabus shortcut."""

import re
import streamlit as st
from roger_ui.offline import assignment_list, import_document, open_reader
from src.server import offline_course as store
from src.server.document_preview import preview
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
    current = dict(current)
    for name in store.courses():
        current.setdefault(name, [])

    def label(key):
        if key.startswith("Canvas course "):
            for file in groups[key]:
                code = re.match(r"([A-Z]{2,5})[ -]?(\d{4})\b", file.name)
                if code:
                    return f"{code[1]} {code[2]} · Canvas downloads"
        return key

    course = st.session_state.get("chosen_course")
    if course not in current and course not in groups:
        if current:
            st.subheader("Current courses")
            st.caption(f"{term} · Saved coursework")
        with st.expander("Add your own course", expanded=not bool(current)):
            with st.form("create-course", clear_on_submit=True):
                name = st.text_input("Course name", max_chars=100)
                if st.form_submit_button("Create course"):
                    try:
                        st.session_state.chosen_course = store.add_course(name)
                        st.rerun()
                    except ValueError as error:
                        st.warning(str(error))
        names = list(current)
        for offset in range(0, len(names), 2):
            columns = st.columns(2)
            for index, (column, name) in enumerate(
                zip(columns, names[offset : offset + 2]), offset
            ):
                with column.container(key=f"course_card_{index}"):
                    count = len(current[name]) + len(store.documents(name))
                    if st.button(name, key="open_" + name, width="stretch", help=f"Open {name}"):
                        st.session_state.chosen_course = name
                        st.rerun()
                    st.caption(f"{count} saved document" + ("" if count == 1 else "s"))
        with st.expander("Other saved coursework", expanded=not bool(current)):
            other = st.selectbox("Course folder", list(groups), format_func=label, index=None)
            if other and st.button("Open folder"):
                st.session_state.chosen_course = other
                st.rerun()
            if st.button("Refresh saved files"):
                st.session_state.pop("local_catalog", None)
                st.rerun()
        return
    if st.button("All courses", icon=":material/arrow_back:", type="tertiary"):
        st.session_state.pop("chosen_course", None)
        st.rerun()
    st.subheader(course if course in current else label(course))
    section = st.radio(
        "Show", ["Documents", "Syllabus", "Assignments"], horizontal=True, key="view_" + course
    )
    if section == "Assignments":
        assignment_list(course)
        return
    import_document(course)
    files = current[course] if course in current else groups[course]
    if section == "Syllabus":
        files = [p for p in files if re.search(r"syllab|course outline", p.name, re.I)]
    options = [(p.name, p, None) for p in files]
    for name, digest, syllabus in store.documents(course):
        if section != "Syllabus" or syllabus or re.search(r"syllab|course outline", name, re.I):
            options.append((name, None, digest))
    if not options:
        st.info(
            "Add a syllabus above." if section == "Syllabus" else "Add a document to start reading."
        )
        return
    name, path, digest = st.selectbox("Saved document", options, format_func=lambda item: item[0])
    if st.button("Open in reader", type="primary"):
        try:
            source = (
                open_saved(path) if path else preview(name, store.contents(course, name, digest))
            )
            open_reader(source)
        except (OSError, ValueError) as error:
            st.error(
                str(error)
                if isinstance(error, ValueError)
                else "This file is unavailable on this Mac."
            )
