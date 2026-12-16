"""One tracker run: fetch prices, record them, send alerts, and send the daily report when due.

Usage: python -m tracker.run            (normal scheduled run)
       python -m tracker.run --report   (force the daily report now)
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from . import alerts, notify, report, site, store

ROOT = Path(__file__).resolve().parent.parent


def load_config(path: Path = ROOT / "config.yaml") -> dict:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg["albums"] = {str(c["date"]): c.get("album", "") for c in cfg["concerts"]}
    cfg["concerts"] = [str(c["date"]) for c in cfg["concerts"]]
    cfg["end_date"] = str(cfg["end_date"])
    return cfg


def active_concerts(cfg: dict, today: date) -> list[str]:
    return [c for c in cfg["concerts"] if date.fromisoformat(c) >= today]


def fetch(cfg: dict, concerts: list[str], now: datetime, client: site.Client) -> tuple[list[dict], dict]:
    tour_id = client.tour_id(cfg["tour_code"])
    by_date: dict[str, dict] = {}
    for s in client.sessions(tour_id):
        d = (s.get("startAt") or s.get("sessionName") or "")[:10]
        by_date.setdefault(d, s)
    rows, links, missing = [], {}, []
    for c in concerts:
        s = by_date.get(c)
        if not s:
            missing.append(c)
            continue
        listings = client.listings(s["showId"], s["sessionId"], cfg["ticket_quantity"], cfg["seated_together"])
        links[c] = site.pick_seat_url(tour_id, s["showId"], s["sessionId"], cfg["ticket_quantity"])
        for cat, v in site.lowest_by_category(listings, cfg["categories"]).items():
            rows.append({"checked_at": now, "concert_date": c, "category": cat, **v})
    if missing:
        print(f"Warning: no session found for {missing}")
    return rows, {"links": links, "missing": missing}


def run(force_report: bool = False, client: site.Client | None = None, now: datetime | None = None) -> int:
    cfg = load_config()
    tz = ZoneInfo(cfg.get("timezone", "Asia/Hong_Kong"))
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    today = now.astimezone(tz).date()
    if today > date.fromisoformat(cfg["end_date"]):
        print("Past end_date; nothing to do.")
        return 0
    concerts = active_concerts(cfg, today)
    state = store.load_state()
    history = store.load_prices()

    try:
        rows, meta = fetch(cfg, concerts, now, client or site.Client())
    except Exception as e:  # site blocked, changed, or down
        print(f"Fetch failed: {e}", file=sys.stderr)
        if alerts.cooled_down(state.get("last_error_notice"), now, 6):
            notify.send("Ticket tracker: price check failed", f"{type(e).__name__}: {str(e)[:300]}",
                        tags="warning", priority="low")
            state["last_error_notice"] = now.isoformat()
            store.save_state(state)
        return 1

    store.append_prices(rows)
    print(f"Recorded {len(rows)} prices at {now.isoformat()}")
    for r in rows:
        print(f"  {r['concert_date']} {r['category']}: {r['price']} ({r['listings']} listings)")

    # Alerts, per concert + ticket type
    last_alert = state.setdefault("last_alert", {})
    for r in rows:
        key = f"{r['concert_date']}|{r['category']}"
        past = [h for h in history if h["concert_date"] == r["concert_date"] and h["category"] == r["category"]]
        reasons = alerts.check(past, r["price"], now, cfg["alerts"])
        if reasons and alerts.cooled_down(last_alert.get(key), now, cfg["alerts"]["cooldown_hours"]):
            when = report.concert_label(r["concert_date"], cfg["albums"], "%a %d %b")
            seat = f", row {r['row']}" if r["row"] else ""
            msg = (f"{r['category']} ticket, 2 seats together: HK${r['price']:,.0f} each{seat}.\n"
                   + "\n".join(f"- {x}" for x in reasons)
                   + f"\n{r['listings']} listings in this ticket type.")
            if notify.send(f"Eason Chan {when}: HK${r['price']:,.0f}", msg, tags="rotating_light",
                           priority="high", click=meta["links"].get(r["concert_date"])):
                last_alert[key] = now.isoformat()

    # Daily report at/after the configured hour (scheduled runs can be late), once per day
    local = now.astimezone(tz)
    due = local.hour >= cfg["report"]["hour_hkt"] and state.get("last_report_date") != today.isoformat()
    if force_report or due:
        all_rows = history + rows
        chart = report.build_chart(all_rows, concerts, cfg["categories"], tz, ROOT / "reports" / "latest.png", today,
                                   albums=cfg["albums"])
        text = report.summary_text(all_rows, concerts, cfg["categories"], tz, today, albums=cfg["albums"])
        if notify.send(f"Eason Chan daily price report {today:%d %b}", text, tags="chart_with_upwards_trend",
                       attachment=chart) or force_report:
            state["last_report_date"] = today.isoformat()
    store.save_state(state)
    return 0


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--report", action="store_true", help="send the daily report now")
    sys.exit(run(force_report=p.parse_args().report))


if __name__ == "__main__":
    main()
