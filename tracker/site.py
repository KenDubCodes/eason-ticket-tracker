"""Reads ticket listings from MoreTickets' public JSON endpoints (the same ones its web page uses)."""
from __future__ import annotations

import random
import time

import requests

BASE = "https://unify.moretickets.com"
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Origin": "https://www.moretickets.com",
    "Referer": "https://www.moretickets.com/",
    "cc": "HKD",          # currency
    "lan": "en-US",
    "lc": "CN-HK",        # location
    "channel": "PC",
    "src": "PC",
    "oc": "MTS",
    "ver": "2.5.0",
}


class SiteError(RuntimeError):
    pass


class Client:
    def __init__(self, session: requests.Session | None = None, pause=(2.0, 5.0)):
        self.s = session or requests.Session()
        self.s.headers.update(HEADERS)
        self.pause = pause

    def _call(self, method: str, path: str, **kw) -> dict:
        if self.pause:
            time.sleep(random.uniform(*self.pause))  # be gentle between requests
        r = self.s.request(method, BASE + path, timeout=30, **kw)
        if r.status_code != 200:
            raise SiteError(f"{path}: HTTP {r.status_code}: {r.text[:200]}")
        try:
            j = r.json()
        except ValueError as e:
            raise SiteError(f"{path}: not JSON (possible bot check): {r.text[:200]}") from e
        if j.get("statusCode") != 200 or "data" not in j:
            raise SiteError(f"{path}: unexpected response: {str(j)[:200]}")
        return j["data"]

    def tour_id(self, tour_code: str) -> str:
        d = self._call("GET", "/user/foundation/pub/tour/detail/v1", params={"tourCode": tour_code})
        return d["tourId"]

    def sessions(self, tour_id: str) -> list[dict]:
        out, page = [], 0
        while True:
            d = self._call("POST", "/user/foundation/pub/session/list/v1",
                           json={"tourId": tour_id, "pageIndex": page, "pageSize": 50})
            batch = d.get("sessionList") or []
            out.extend(batch)
            if len(batch) < 50:
                return out
            page += 1

    def listings(self, show_id: str, session_id: str, qty: int, together: bool) -> list[dict]:
        return self._call("POST", "/user/inventory/list/v1", json={
            "showId": show_id,
            "sessionId": session_id,
            "ticketNumber": qty,
            "seatedTogether": together,
            "sortItem": {"sortField": "PRICE", "direction": "ASC"},
        }) or []


def lowest_by_category(listings: list[dict], categories: list[str]) -> dict[str, dict]:
    """Cheapest per-ticket price for each face-value category, plus how many listings exist."""
    out: dict[str, dict] = {}
    for c in categories:
        rows = [l for l in listings if (l.get("mtsCategoryName") or "").strip() == c]
        prices = []
        for l in rows:
            p = (l.get("price") or {}).get("minSalePrice") or l.get("discountPrice") or l.get("originPrice")
            try:
                prices.append((float(p), l))
            except (TypeError, ValueError):
                continue
        if prices:
            price, best = min(prices, key=lambda x: x[0])
            out[c] = {
                "price": price,
                "listings": len(prices),
                "row": best.get("rowName") or "",
                "section": best.get("seatRemark") or "",
                "inventory_id": best.get("inventoryId") or "",
            }
        else:
            out[c] = {"price": None, "listings": 0, "row": "", "section": "", "inventory_id": ""}
    return out


def pick_seat_url(tour_id: str, show_id: str, session_id: str, qty: int) -> str:
    return (f"https://www.moretickets.com/pick-seat?sessionId={session_id}&showId={show_id}"
            f"&tourId={tour_id}&lang=en-US&ticketNumber={qty}")
