"""Local course controls and a self-contained classroom demonstration."""

import streamlit as st
from src.server import offline_course as store
from src.server.document_preview import SUPPORTED

CASE = """Campus Coffee Cart | Break-even case

A student team is deciding whether to rent a coffee cart for one campus event.
The rental and permits cost $180 for the day. Each coffee sells for $5.00.
Coffee, milk, and the cup together cost $2.00 per drink.

Contribution margin is the selling price minus the variable cost of one unit.
Each drink contributes $3 toward the fixed costs. At 60 drinks the team covers
its $180 fixed cost. Each additional drink earns $3 before other expenses.

The event organizer expects 80 customers. If each buys one drink, the team
expects a $60 operating profit. Rain could cut attendance to 40 customers.
At 40 drinks the team would lose $60.

Decision prompt
Would you book the cart? Identify one assumption you would check first.
"""


def open_reader(source):
    st.session_state.course_reading = source
    st.session_state.open_reader = True
    st.rerun()


def sample_course():
    st.subheader("Campus Coffee Cart")
    st.caption("Sample course · Managerial accounting")
    st.write("Should a student team rent a coffee cart for a one-day event?")
    if st.button("Open the case reading", type="primary"):
        open_reader(("Campus Coffee Cart.txt", CASE.encode()))
    st.subheader("Practice the decision")
    answer = st.number_input(
        "How many drinks cover the fixed costs?", min_value=0, value=None, step=1
    )
    if answer is not None:
        if answer == 60:
            st.success(
                "Correct. Each drink contributes $3. Selling 60 covers the $180 rental and permits."
            )
        else:
            st.info(
                "Start with the $5 price and subtract $2 per drink. Divide $180 by what remains."
            )
    with st.expander("Try a different turnout"):
        volume = st.slider("Drinks sold", 0, 150, 80)
        st.metric("Profit after fixed costs", f"${volume * 3 - 180:,}")
        st.caption("Drinks sold × ($5 price − $2 variable cost) − $180 fixed costs")


def assignment_list(course):
    st.caption(
        "Your assignment checklist on this Mac. Completion is personal and does not submit to Canvas."
    )
    with st.form("task-" + course, clear_on_submit=True):
        title = st.text_input("Assignment title", max_chars=150)
        due = st.date_input("Due date")
        if st.form_submit_button("Add assignment"):
            try:
                store.add_task(course, title, due.isoformat())
            except ValueError as error:
                st.warning(str(error))
    rows = store.tasks(course)
    if not rows:
        st.info("Add your first assignment above.")
    for task, title, due, done in rows:
        key = f"task-check-{task}"

        def update(task=task, key=key):
            store.set_done(course, task, st.session_state[key])

        st.checkbox(f"{title} · {due}", value=bool(done), key=key, on_change=update)


def import_document(course):
    with st.expander("Add a course document"):
        with st.form("add-doc-" + course, clear_on_submit=True):
            upload = st.file_uploader("Choose a file", type=[s[1:] for s in SUPPORTED])
            syllabus = st.checkbox("List this under Syllabus")
            if st.form_submit_button("Save to course"):
                if upload is None:
                    st.warning("Choose a file first.")
                else:
                    try:
                        store.save_document(course, upload.name, upload.getvalue(), syllabus)
                        st.success("Saved on this Mac.")
                    except ValueError as error:
                        st.warning(str(error))
