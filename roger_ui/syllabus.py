"""One syllabus control across Canvas courses."""

import subprocess  # noqa: TID251

import streamlit as st

from src.server.syllabus import CanvasWindow, courses, discover, resolve_material


def syllabus_control():
    try:
        if "registered_courses" not in st.session_state:
            if st.session_state.get("needs_login"):
                st.link_button("Sign in at Babson", "https://babson.instructure.com/courses")
            if not st.button(
                "Continue after sign-in"
                if st.session_state.get("needs_login")
                else "Connect to Babson Canvas",
                type="primary",
            ):
                return
            with st.spinner("Getting your courses from Canvas…"):
                catalog = courses()
                if not catalog:
                    raise ValueError("No visible courses.")
                st.session_state.registered_courses = catalog
                st.session_state.pop("needs_login", None)
        catalog = st.session_state.registered_courses
        base = st.selectbox("My courses", list(catalog), format_func=catalog.get, index=None)
        if not base:
            return
        records = st.session_state.setdefault("syllabi", {})
        clicked = st.button("Syllabus", key="course_syllabus", type="primary")
        if clicked:
            if base not in records:
                with st.spinner("Finding the syllabus in your course…"):
                    records[base] = discover(base)
            st.session_state.viewing_syllabus = base
        if st.session_state.get("viewing_syllabus") != base:
            return
        candidates, missed = records[base]
        if not candidates:
            st.info("Roger couldn’t identify a syllabus in the course locations it checked.")
        else:
            target = st.selectbox(
                "Syllabus source",
                list(candidates),
                format_func=lambda key: candidates[key]["name"] + " · " + candidates[key]["origin"],
            )
            if (clicked and len(candidates) == 1) or st.button("Read syllabus"):
                with CanvasWindow() as browser:
                    source, location = resolve_material(browser, base, target, candidates[target])
                if source is None:
                    records[base] = location, missed
                    st.rerun()
                records[base] = {location: candidates[target]}, missed
                st.session_state.course_reading = source
                st.session_state.open_reader = True
                st.rerun()
        if missed:
            st.caption("Unavailable during search: " + ", ".join(missed))
        if st.button("Search again"):
            records.pop(base, None)
            st.session_state.pop("viewing_syllabus", None)
            st.rerun()
    except (ValueError, OSError, subprocess.SubprocessError):
        if "registered_courses" not in st.session_state:
            st.session_state.needs_login = True
            st.link_button("Open Babson sign-in", "https://babson.instructure.com/courses")
        st.warning(
            "Roger couldn’t open that Canvas location. Check that Chrome is signed in to Babson."
        )
