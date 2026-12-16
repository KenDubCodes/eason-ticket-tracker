"""Sends a sample alert and a sample daily report with made-up numbers, to check ntfy works.

Usage: python -m tracker.test_notify
Nothing is written to the price history.
"""
from __future__ import annotations

import random
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import notify, report
from .run import load_config

TEST = "[TEST - made-up numbers] "


def main() -> int:
    cfg = load_config()
    tz = ZoneInfo(cfg.get("timezone", "Asia/Hong_Kong"))
    now = datetime.now(timezone.utc)
    concerts, cats, albums = cfg["concerts"], cfg["categories"], cfg["albums"]
    rng = random.Random(7)
    rows = []
    for i in range(14 * 4):  # two weeks, every 6 hours
        t = now - timedelta(hours=6 * (14 * 4 - i))
        for c in concerts:
            for cat, base in zip(cats, [9500, 11500]):
                rows.append({"checked_at": t, "concert_date": c, "category": cat,
                             "price": base - i * 25 + rng.randint(-500, 500)})
    today = now.astimezone(tz).date()
    chart = report.build_chart(rows, concerts, cats, tz, Path(tempfile.gettempdir()) / "test-report.png", today,
                               albums=albums)
    text = report.summary_text(rows, concerts, cats, tz, today, albums=albums)

    ok1 = notify.send(
        TEST + f"Eason Chan {report.concert_label(concerts[0], albums, '%a %d %b')}: HK$7,800",
        "THIS IS A TEST MESSAGE. Prices below are made up.\n"
        "HKD 980 ticket, 2 seats together: HK$7,800 each, row D.\n"
        "- new all-time low (previous low HK$8,200)\n"
        "- 22% below the 7-day average of HK$10,000\n"
        "3 listings in this ticket type.",
        tags="rotating_light,test_tube", priority="high",
        click="https://www.moretickets.com/tour-detail/easonchan-2026-concert")
    ok2 = notify.send(TEST + f"Eason Chan daily price report {today:%d %b}",
                      "THIS IS A TEST MESSAGE. Chart and prices are made up.\n" + text,
                      tags="chart_with_upwards_trend,test_tube", attachment=chart)
    print(f"alert sent: {ok1}, report sent: {ok2}")
    return 0 if ok1 and ok2 else 1


if __name__ == "__main__":
    sys.exit(main())
