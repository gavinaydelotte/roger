import io
import json
import shutil
import subprocess  # noqa: TID251
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

OCR = Path.home() / "Library/Application Support/Atlas/current/runtime/atlas-pdf-ocr"


def _extract(data, page):
    executable = shutil.which("pdftotext")
    env = {"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"}
    if executable:
        result = subprocess.run(
            [executable, "-f", str(page), "-l", str(page), "-", "-"],
            input=data,
            capture_output=True,
            timeout=12,
            env=env,
        )
        if result.returncode:
            raise ValueError("This page could not be read. Check the page number.")
        text = result.stdout.decode("utf-8").strip()
        if text:
            return text, "Embedded text"
    else:
        try:
            pages = PdfReader(io.BytesIO(data)).pages
            if not 1 <= page <= len(pages):
                raise ValueError("Choose a page in this document.")
            text = (pages[page - 1].extract_text() or "").strip()
            if text:
                return text, "Embedded text"
        except (PdfReadError, IndexError, KeyError) as error:
            raise ValueError("This PDF page could not be opened.") from error
    if page <= 150 and OCR.is_file():
        result = subprocess.run(
            [str(OCR), str(page)], input=data, capture_output=True, timeout=45, check=True, env=env
        )
        item = json.loads(result.stdout)["pages"][0]
        if item["page"] == page and item["text"].strip():
            return item["text"], "Recognized text"
    raise ValueError("No readable text was found on this page.")


def page_text(data, page):
    try:
        return _extract(data, page)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Page extraction failed.") from error
