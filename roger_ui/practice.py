"""Read, annotate and rehearse a selected source page."""

import json
from src.server.streamlit_page import page_text
from src.server.study_cli import FORMATS, PROVIDERS, binary, generate

import streamlit as st
import streamlit.components.v1 as components

PROMPTS = {
    "Reading": "What claim does this passage make? Recall one detail that supports it.",
    "Finance": "Choose a relationship on this page. What inputs does it need, and how would a change in one input affect the result?",
    "Accounting": "Explain one transaction or rule. Which accounts change, in which direction, and why?",
    "Operations": "Describe the decision or process. Which constraint matters most and why?",
    "Writing": "What is the writer trying to achieve? Recall a specific choice and explain its effect.",
    "Technology": "Predict what happens when one input changes. Explain the steps that lead to your prediction.",
    "Science": "Explain the mechanism from memory. What observation would support your explanation?",
}


def listen(text):
    # User text enters the script only as JSON with HTML delimiters escaped.
    payload = json.dumps(text).replace("<", r"\u003c")
    components.html(
        r"""
<button id="play">Read aloud</button> <button id="stop">Stop</button>
<span id="status" role="status"></span>
<script>
const text = PAYLOAD, synth = window.speechSynthesis;
let chunks=[], current, serial=0;
function stop(){serial++;if(synth)synth.cancel();document.querySelector('#status').textContent='';}
document.querySelector('#play').onclick=()=>{
 stop();let run=serial,i=0;
 if(!synth){document.querySelector('#status').textContent='Voice unavailable in this browser';return;}
 chunks=text.match(/[\s\S]{1,180}(?:\s|$)|[\s\S]{1,180}/g)||[];
 function next(){if(run!==serial||i>=chunks.length)return;
 current=new SpeechSynthesisUtterance(chunks[i++]);current.onend=next;
 current.onerror=()=>{if(run===serial)document.querySelector('#status').textContent='Voice unavailable';};
 synth.speak(current);}
 next();};
document.querySelector('#stop').onclick=stop;window.addEventListener('pagehide',stop);
</script>""".replace("PAYLOAD", payload),
        height=42,
    )


@st.fragment
def tools(reading, data):
    key = reading["id"]
    page = (
        st.number_input("Source page", 1, 150, key=f"page-{key}") if reading["kind"] == "pdf" else 1
    )
    source = f"{key}-{page}"
    if reading["kind"] == "pdf":
        if st.button("Read this page", key=f"extract-{source}"):
            try:
                text, method = page_text(data, page)
                st.session_state.active_passage = (source, text, method)
            except (ValueError, KeyError, IndexError, OSError, TypeError):
                st.warning(
                    "Roger could not read that page. Check the page number or try another PDF."
                )
        passage = st.session_state.get("active_passage")
        if not passage or passage[0] != source:
            return
        _, text, method = passage
    else:
        text, method = reading["text"], "Original text"
    st.caption(f"{reading['name']} · Page {page} · {method}")
    listen(text)
    passages = [line.strip() for line in text.splitlines() if line.strip()]
    if not passages:
        return
    selected = st.selectbox("Passage", passages, key=f"passage-{source}")
    note = st.text_input("Annotation", max_chars=1000, key=f"annotation-{source}")
    marks = st.session_state.setdefault("page_marks", {})
    if st.button("Save annotation", disabled=not note.strip()):
        marks.setdefault(key, []).append(f"Page {page} · {selected}\n{note}")
    if marks.get(key):
        st.text("\n\n".join(marks[key]))
        st.download_button("Download annotations", "\n\n".join(marks[key]), "annotations.txt")
    with st.expander("Study this page"):
        subject = st.selectbox("Practice for", list(PROMPTS), key=f"subject-{source}")
        st.write(PROMPTS[subject])
        attempt = st.text_area("Your answer from memory", key=f"attempt-{source}-{subject}")
        if attempt.strip() and st.toggle(
            "Compare with the source", key=f"compare-{source}-{subject}"
        ):
            st.text(text)

        if st.get_option("server.address") in ("localhost", "127.0.0.1", "::1"):
            provider = st.selectbox("Study with AI", list(PROVIDERS), key="study-provider")
            form = st.selectbox("Make a study set", FORMATS, key="study-format")
            excerpt = text if len(text) <= 12000 else selected[:12000]
            with st.expander("Source sent to " + provider):
                st.text(excerpt)
            if not binary(provider):
                st.info(f"Install and sign in to {provider} on the computer running Roger.")
            elif st.button("Send passage to " + provider, key="generate-" + source):
                try:
                    with st.spinner("Creating your study set…"):
                        cards = generate(provider, form, subject, excerpt)
                    st.session_state.generated_set = (source, form, provider, cards)
                except (ValueError, OSError) as error:
                    st.warning(
                        str(error) if isinstance(error, ValueError) else "Could not start the CLI."
                    )
            saved = st.session_state.get("generated_set")
            if saved and saved[0] == source:
                _, kind, author, cards = saved
                st.subheader(kind)
                st.caption(f"{author} · {reading['name']} · Page {page}")
                for index, card in enumerate(cards, 1):
                    st.text(f"{index}. {card['question']}")
                    if st.toggle(
                        "Reveal answer", key=f"reveal-{source}-{index}-{card['question'][:40]}"
                    ):
                        st.text(card["answer"])
                        st.text("Source: " + card["quote"])
                export = "\n\n".join(
                    c["question"] + "\n" + c["answer"] + "\nSource: " + c["quote"] for c in cards
                )
                st.download_button(
                    "Download study set",
                    f"{reading['name']} · Page {page}\n\n" + export,
                    "roger-study.txt",
                )
