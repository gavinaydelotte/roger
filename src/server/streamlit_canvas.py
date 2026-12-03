"""Read-only Canvas transport for the local Streamlit app."""

import json
import os
import stat
import tempfile
from pathlib import Path
from urllib.parse import urljoin, urlsplit  # noqa: TID251

import requests  # noqa: TID251

ORIGIN = "https://babson.instructure.com"


def owner_connection():
    directory = Path.home() / "Library/Application Support/Atlas Reader Class"
    parent = directory.lstat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("Private Canvas connection unavailable.")
    with os.fdopen(os.open(directory / "canvas-owner.json", os.O_RDONLY | os.O_NOFOLLOW)) as file:
        meta = os.fstat(file.fileno())
        if (
            not stat.S_ISREG(meta.st_mode)
            or meta.st_uid != os.getuid()
            or meta.st_nlink != 1
            or meta.st_mode & 0o077
            or meta.st_size > 8192
        ):
            raise ValueError("Private Canvas connection unavailable.")
        data = json.load(file)
    if data["origin"] != ORIGIN or data["version"] != 1:
        raise ValueError("Unexpected Canvas connection.")
    return data


def owner_token():
    return owner_connection()["token"]


def save_connection(token):
    old = owner_connection()
    profile, _ = request_page(ORIGIN + "/api/v1/users/self/profile", token)
    if str(profile.get("id")) != str(old["profile"]["id"]):
        raise ValueError("Connect the Babson account already associated with this Mac.")
    path = Path.home() / "Library/Application Support/Atlas Reader Class/canvas-owner.json"
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump({**old, "token": token}, handle)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)



def request_page(url, token):
    if not url.startswith(ORIGIN + "/api/v1/"):
        raise ValueError("Unexpected Canvas page.")
    with requests.get(
        url, headers={"Authorization": "Bearer " + token}, timeout=12, allow_redirects=False
    ) as response:
        if response.status_code != 200:
            raise ValueError(f"Canvas returned {response.status_code}.")
        return response.json(), response.links.get("next", {}).get("url")


def download(course, item, token):
    fid = int(item["id"])
    hosts = [
        "babson.instructure.com",
        f"a1-{fid}.cluster1.canvas-user-content.com",
        "inst-fs-iad-prod.inscloudgate.net",
        "cdn.inst-fs-iad-prod.inscloudgate.net",
    ]
    url = item["url"]
    for hop, host in enumerate(hosts):
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != host:
            break
        if hop <= 1 and parts.path.rstrip("/") not in (
            f"/files/{fid}/download",
            f"/courses/{course}/files/{fid}/download",
        ):
            break
        headers = {"Authorization": "Bearer " + token} if hop == 0 else {}
        with requests.get(
            url, headers=headers, timeout=12, allow_redirects=False, stream=True
        ) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["Location"])
                continue
            if response.status_code != 200:
                break
            content = bytearray()
            for chunk in response.iter_content(65536):
                content.extend(chunk)
                if len(content) > 8 * 1024 * 1024:
                    raise ValueError("This file exceeds the 8 MB reader limit.")
            return bytes(content)
    raise ValueError("Canvas could not open this file in Roger.")
