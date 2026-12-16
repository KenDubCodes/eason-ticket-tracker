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


def _headers(title: str, tags: str, priority: str, click: str | None) -> dict:
    h = {"Title": title, "Tags": tags, "Priority": priority}
    if click:
        h["Click"] = click
    token = os.environ.get("NTFY_TOKEN", "").strip()
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def send(title: str, message: str, *, tags: str = "ticket", priority: str = "default",
         click: str | None = None, attachment: Path | None = None) -> bool:
    url = _target()
    if not url:
        print(f"[ntfy disabled] {title}\n{message}")
        return False
    h = _headers(title, tags, priority, click)
    if attachment:
        # ntfy takes the file as the body and the text in the Message header.
        h["Filename"] = attachment.name
        h["Message"] = message.replace("\n", "\\n")
        r = requests.put(url, data=attachment.read_bytes(), headers=h, timeout=60)
    else:
        r = requests.post(url, data=message.encode("utf-8"), headers=h, timeout=30)
    if r.status_code >= 300:
        print(f"ntfy error {r.status_code}: {r.text[:200]}")
        return False
    return True
