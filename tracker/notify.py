"""Push notifications through ntfy (https://ntfy.sh)."""
from __future__ import annotations

import os
from pathlib import Path

import requests


def _target() -> str | None:
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return None
    server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    return f"{server}/{topic}"


def send(title: str, message: str, *, tags: str = "ticket", priority: str = "default",
         click: str | None = None, attachment: Path | None = None) -> bool:
    url = _target()
    if not url:
        print(f"[ntfy disabled] {title}\n{message}")
        return False
    # Options go in query parameters, which carry UTF-8 (Chinese album names) and newlines safely.
    params = {"title": title, "tags": tags, "priority": priority}
    if click:
        params["click"] = click
    headers = {}
    token = os.environ.get("NTFY_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if attachment:
        params["message"] = message
        params["filename"] = attachment.name
        r = requests.put(url, params=params, data=attachment.read_bytes(), headers=headers, timeout=60)
    else:
        r = requests.post(url, params=params, data=message.encode("utf-8"), headers=headers, timeout=30)
    if r.status_code >= 300:
        print(f"ntfy error {r.status_code}: {r.text[:200]}")
        return False
    return True
