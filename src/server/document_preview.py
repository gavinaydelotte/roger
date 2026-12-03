"""Convert office attachments into private, paginated PDF previews on this Mac."""

import io
import shutil
import subprocess  # noqa: TID251
import tempfile
import zipfile
from pathlib import Path

from src.python.reading_notes import MAX_READING_BYTES

OFFICE = (".pptx", ".docx", ".xlsx", ".odt", ".odp", ".ods")
SUPPORTED = (".pdf", ".txt", *OFFICE)


def preview(name, data):
    suffix = Path(name).suffix.lower()
    if suffix not in OFFICE:
        return name, data
    if not 0 < len(data) <= MAX_READING_BYTES:
        raise ValueError("This document exceeds the 8 MB limit.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 96 << 20:
                raise ValueError("This document is too large to render.")
    except zipfile.BadZipFile as error:
        raise ValueError("This document is damaged or encrypted.") from error
    binary = shutil.which("soffice")
    bundled = (
        Path.home()
        / ".cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice"
    )
    binary = binary or (str(bundled) if bundled.is_file() else None)
    if not binary:
        raise ValueError("Office previews require LibreOffice on this computer.")
    with tempfile.TemporaryDirectory(prefix="roger-preview-") as directory:
        work = Path(directory).resolve()
        (work / ("source" + suffix)).write_bytes(data)
        args = [
            binary,
            "-env:UserInstallation=" + (work / "profile").as_uri(),
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(work),
            str(work / ("source" + suffix)),
        ]
        if Path("/usr/bin/sandbox-exec").exists():
            policy = '(version 1)(allow default)(deny network*)(deny file-read-data (subpath (param "OWNER")))(allow file-read-data (subpath (param "RUNTIME")))(deny file-write*)(allow file-write* (subpath (param "WORK")) (literal "/dev/null"))'
            runtime = (
                bundled.resolve().parents[2]
                if Path(binary).resolve() == bundled.resolve()
                else Path(binary).resolve().parent
            )
            args = [
                "/usr/bin/sandbox-exec",
                "-D",
                "OWNER=" + str(Path.home()),
                "-D",
                "RUNTIME=" + str(runtime),
                "-D",
                "WORK=" + str(work),
                "-p",
                policy,
                *args,
            ]
        try:
            subprocess.run(
                args,
                cwd=work,
                env={
                    "HOME": str(work),
                    "TMPDIR": str(work),
                    "PATH": "/usr/bin:/bin",
                    "LANG": "en_US.UTF-8",
                },
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=60,
                check=True,
            )
            pdf = work / "source.pdf"
            if pdf.stat().st_size > MAX_READING_BYTES:
                raise ValueError("Rendered preview exceeds 8 MB.")
            return name + ".pdf", pdf.read_bytes()
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError("Roger could not render this document.") from error
