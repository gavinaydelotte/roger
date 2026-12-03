"""Roger's small Streamlit design layer, without a separate frontend runtime."""

import base64
from pathlib import Path

import streamlit as st


def apply_design():
    stylesheet = Path(__file__).with_name("reading_desk.css").read_text()
    st.html(f"<style>{stylesheet}</style>")


def header(character):
    """Render only trusted local artwork and fixed application labels."""
    artwork = base64.b64encode(character.read_bytes()).decode("ascii")
    st.html(
        '<header class="roger-brand">'
        f'<img src="data:image/png;base64,{artwork}" alt="" width="52" height="52">'
        '<div class="roger-brand-name"><h1>Roger</h1><span>Course workspace</span></div>'
        '<span class="roger-session">Session only</span>'
        "</header>"
    )
