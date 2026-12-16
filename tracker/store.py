"""Price history (CSV, committed to the repo) and small state file."""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
PRICES = DATA / "prices.csv"
STATE = DATA / "state.json"
FIELDS = ["checked_at", "concert_date", "category", "price", "listings", "row", "section", "inventory_id"]


def load_prices(path: Path | None = None) -> list[dict]:
    path = path or PRICES
    if not path.exists():
        return []
    rows = []
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["checked_at"] = datetime.fromisoformat(r["checked_at"])
            r["price"] = float(r["price"]) if r["price"] else None
            r["listings"] = int(r["listings"] or 0)
            rows.append(r)
    return rows


def append_prices(rows: list[dict], path: Path | None = None) -> None:
    path = path or PRICES
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            out = dict(r)
            out["checked_at"] = r["checked_at"].isoformat(timespec="seconds")
            out["price"] = "" if r["price"] is None else f"{r['price']:.0f}"
            w.writerow({k: out.get(k, "") for k in FIELDS})


def load_state(path: Path | None = None) -> dict:
    path = path or STATE
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict, path: Path | None = None) -> None:
    path = path or STATE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
