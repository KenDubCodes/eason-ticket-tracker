"""Decides when a price is worth an alert."""
from __future__ import annotations

from datetime import datetime, timedelta


def check(history: list[dict], price: float | None, now: datetime, cfg: dict) -> list[str]:
    """Reasons to alert for one concert + ticket type. `history` is earlier rows for that pair only."""
    if price is None:
        return []
    past = [r for r in history if r["price"] is not None]
    if not past:
        return []
    first = min(r["checked_at"] for r in past)
    if now - first < timedelta(days=cfg["warmup_days"]):
        return []
    reasons = []
    prior_min = min(r["price"] for r in past)
    if cfg.get("all_time_low", True) and price < prior_min:
        reasons.append(f"new all-time low (previous low HK${prior_min:,.0f})")
    window_start = now - timedelta(days=cfg["average_window_days"])
    recent = [r["price"] for r in past if r["checked_at"] >= window_start]
    if recent:
        avg = sum(recent) / len(recent)
        pct = cfg["below_average_pct"]
        if price <= avg * (1 - pct / 100):
            drop = (1 - price / avg) * 100
            reasons.append(f"{drop:.0f}% below the {cfg['average_window_days']}-day average of HK${avg:,.0f}")
    return reasons


def cooled_down(last_iso: str | None, now: datetime, hours: float) -> bool:
    if not last_iso:
        return True
    return now - datetime.fromisoformat(last_iso) >= timedelta(hours=hours)
