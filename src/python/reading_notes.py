"""Small, provider-free reading and note rules for the Streamlit interface."""

import hashlib
from pathlib import PurePosixPath

MAX_READING_BYTES = 8 * 1024 * 1024
MAX_NOTE_CHARACTERS = 20000
MAX_NOTEBOOK_READINGS = 8


def open_reading(name, data):
    """Identify an uploaded reading without executing or writing its contents."""
    name = PurePosixPath(name.replace("\\", "/")).name[:120]
    if not name or not data or len(data) > MAX_READING_BYTES:
        raise ValueError("Choose a nonempty reading no larger than 8 MB.")
    suffix = PurePosixPath(name).suffix.lower()
    if suffix == ".pdf":
        if b"%PDF-" not in data[:1024]:
            raise ValueError("This file does not have a PDF header. Try exporting it as PDF again.")
        text = None
    elif suffix == ".txt":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("Save the text file using UTF-8, then open it again.") from error
    else:
        raise ValueError("Choose a PDF or a UTF-8 text file.")
    return {
        "id": hashlib.sha256(name.encode("utf-8") + b"\0" + data).hexdigest(),
        "name": name,
        "kind": suffix[1:],
        "text": text,
    }


def export_notes(readings):
    """Produce a plain text download, without treating notes as commands or markup."""
    sections = ["Roger reading notes"]
    for entry in readings.values():
        if entry["text"].strip():
            sections.append(f"{entry['name']}\n{'-' * 32}\n{entry['text']}")
    return "\n\n".join(sections) + "\n"
