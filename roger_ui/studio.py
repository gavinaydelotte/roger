"""Build a study session from selected course pages and personal notes."""

import hashlib
import io
import json
from pathlib import Path
import pandas as pd
import streamlit as st
from pypdf import PdfReader
from src.server.document_preview import SUPPORTED, preview
from src.server.study_cli import PROVIDERS, binary
from src.server.streamlit_page import page_text
from src.server.study_material import MODES, MODELS, calculate, lesson, slides, workbook


def studio():
    st.subheader("Study")
    uploads = st.file_uploader(
        "Course materials", type=[v[1:] for v in SUPPORTED], accept_multiple_files=True
    )
    notes = st.text_area("Paste your notes", max_chars=12000)
    files = [(f.name, f.getvalue()) for f in uploads[:4]]
    current = st.session_state.get("last_study_reading")
    if current and st.checkbox("Include open reading · " + current[0], value=True):
        files.append(current)
    if len(uploads) > 4:
        st.warning("Choose up to four uploads per set.")
        return
    sources = {"Your notes": notes} if notes.strip() else {}
    try:
        for i, (name, data) in enumerate(files, 1):
            ident = hashlib.sha256(data).hexdigest()
            if len(data) > 8 * 1024 * 1024:
                raise ValueError("Choose files up to 8 MB.")
            if Path(name).suffix.lower() == ".txt":
                sources[f"{i}. {name}"] = data.decode("utf-8-sig")
                continue
            cache = st.session_state.setdefault("studio_previews", {})
            if ident not in cache:
                if len(cache) >= 5:
                    cache.pop(next(iter(cache)))
                cache[ident] = preview(name, data)[1]
            pdf = cache[ident]
            pages = len(PdfReader(io.BytesIO(pdf)).pages)
            chosen = st.multiselect(
                f"Pages · {name}",
                range(1, pages + 1),
                default=[1],
                max_selections=8,
                key=f"pick-{i}-{ident}",
            )
            for page in chosen:
                extracted = st.session_state.setdefault("studio_page_text", {})
                if (ident, page) not in extracted:
                    if len(extracted) >= 48:
                        extracted.pop(next(iter(extracted)))
                    extracted[ident, page] = page_text(pdf, page)[0]
                txt = extracted[ident, page]
                sources[f"{i}. {name} · p. {page}"] = txt
    except Exception:
        st.warning(
            "One of the selected files or pages could not be read. Try a different page or paste its text."
        )
        return
    if not sources:
        return
    length = sum(map(len, sources.values()))
    with st.expander(f"Review selected sources · {length:,} characters"):
        for label, value in sources.items():
            st.caption(label)
            st.text(value)
    route = st.radio("Study method", ["Recall practice", "Generate a study set"], horizontal=True)
    if route == "Recall practice":
        label = st.selectbox("Practice source", list(sources))
        fingerprint = hashlib.sha256((label + sources[label]).encode()).hexdigest()
        st.write("Without looking back, explain the central idea and give one example.")
        attempt = st.text_area("Your explanation", key="recall-" + fingerprint)
        if attempt.strip() and st.toggle("Check against the source", key="check-" + fingerprint):
            st.caption(label)
            st.text(sources[label])
            correction = st.text_area(
                "What would you add or correct?", key="correction-" + fingerprint
            )
            st.download_button(
                "Download practice notes",
                f"{label}\n\n{attempt}\n\nRevision\n{correction}",
                "recall-practice.txt",
            )
        return
    if st.get_option("server.address") not in ("localhost", "127.0.0.1", "::1"):
        st.info("AI generation uses a signed-in CLI on your own computer.")
        return
    mode = st.selectbox("Create", MODES)
    goal = st.text_input("What are you trying to learn?", max_chars=600)
    provider = st.selectbox("AI connection", list(PROVIDERS))
    if length > 24000:
        st.warning("Select fewer pages or shorten the notes to fit 24,000 characters.")
        return
    if not binary(provider):
        st.info(f"Install {provider} and sign in on this Mac to use it here.")
        return
    signature = hashlib.sha256(json.dumps([sources, mode, goal, provider]).encode()).hexdigest()
    if st.button("Create with " + provider, type="primary"):
        try:
            with st.spinner("Creating from your selected sources…"):
                cards, model = lesson(provider, mode, goal, sources)
            st.session_state.studio_result = (signature, cards, model)
        except (ValueError, OSError) as error:
            st.warning(str(error))
    result = st.session_state.get("studio_result")
    if not result or result[0] != signature:
        return
    _, cards, model = result
    st.subheader(mode)
    for i, c in enumerate(cards):
        st.text(c["question"])
        if mode in ("Flashcards", "Practice quiz", "Worked examples"):
            st.text_input("Your attempt", key=f"a-{signature}-{i}")
            if st.toggle("Hint", key=f"h-{signature}-{i}"):
                st.text(c["hint"])
            if not st.toggle("Reveal explanation", key=f"r-{signature}-{i}"):
                continue
        st.text(c["answer"])
        st.caption(c["source"])
        st.text(c["quote"])
    st.download_button(
        "Download study notes",
        "\n\n".join(
            "\n".join(c[k] for k in ("question", "hint", "answer", "source", "quote"))
            for c in cards
        ),
        "study-notes.txt",
    )
    if mode == "Presentation":
        st.download_button("Download PowerPoint", slides(cards), "study-slides.pptx")
    if mode == "Formula lab":
        if not model:
            st.info("The selected passages did not support one of Roger’s numerical models.")
            return
        st.write(MODELS[model["kind"]][0])
        x = st.number_input("x · " + model["xlabel"], value=float(model["x"]), key="x-" + signature)
        y = st.number_input("y · " + model["ylabel"], value=float(model["y"]), key="y-" + signature)
        value = calculate(model, x, y)
        if value is None:
            st.warning("These inputs make the result undefined.")
            return
        st.metric(model["output"], f"{value:,.4g}")
        st.caption("What happens when x changes and y stays fixed?")
        step = max(abs(x) * 0.05, 0.01)
        xs = [x + i * step for i in range(-10, 11)]
        st.line_chart(
            pd.DataFrame({"x": xs, "result": [calculate(model, v, y) for v in xs]}),
            x="x",
            y="result",
        )
        st.caption(model["source"])
        st.text(model["quote"])
        st.download_button("Download Excel model", workbook(model, x, y), "study-model.xlsx")
