from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tracker import alerts, run as runmod, site, store

CFG = {"below_average_pct": 20, "average_window_days": 7, "warmup_days": 7, "all_time_low": True,
       "cooldown_hours": 2}
T0 = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)


def hist(prices, start=T0, step=timedelta(hours=6)):
    return [{"checked_at": start + i * step, "price": p} for i, p in enumerate(prices)]


def test_no_alert_during_warmup():
    h = hist([10000] * 10)  # 2.5 days
    assert alerts.check(h, 1000, T0 + timedelta(days=3), CFG) == []


def test_all_time_low_after_warmup():
    h = hist([10000] * 32)  # 8 days
    r = alerts.check(h, 9900, T0 + timedelta(days=8, hours=1), CFG)
    assert len(r) == 1 and "all-time low" in r[0]


def test_below_average_and_low():
    h = hist([10000] * 32)
    r = alerts.check(h, 7900, T0 + timedelta(days=8, hours=1), CFG)
    assert any("below the 7-day average" in x for x in r) and any("all-time" in x for x in r)


def test_no_alert_when_not_lower():
    h = hist([10000] * 32)
    assert alerts.check(h, 10000, T0 + timedelta(days=8, hours=1), CFG) == []


def test_cooldown():
    assert alerts.cooled_down(None, T0, 2)
    assert not alerts.cooled_down((T0 - timedelta(hours=1)).isoformat(), T0, 2)
    assert alerts.cooled_down((T0 - timedelta(hours=2)).isoformat(), T0, 2)


LISTINGS = [
    {"mtsCategoryName": "HKD 1280", "price": {"minSalePrice": "12000"}, "rowName": None, "inventoryId": "a"},
    {"mtsCategoryName": "HKD 1280", "price": {"minSalePrice": "11500"}, "rowName": "C", "inventoryId": "b"},
    {"mtsCategoryName": "HKD 980", "price": {"minSalePrice": "12500"}, "rowName": "D", "inventoryId": "c"},
]


def test_lowest_by_category():
    out = site.lowest_by_category(LISTINGS, ["HKD 980", "HKD 1280", "HKD 1680"])
    assert out["HKD 1280"]["price"] == 11500 and out["HKD 1280"]["row"] == "C" and out["HKD 1280"]["listings"] == 2
    assert out["HKD 980"]["price"] == 12500
    assert out["HKD 1680"]["price"] is None


class FakeClient:
    def __init__(self, price_1280):
        self.p = price_1280

    def tour_id(self, code):
        return "tour"

    def sessions(self, tour_id):
        return [{"startAt": f"{d}T20:00:00+08:00", "showId": "show", "sessionId": f"s{d}"}
                for d in ["2027-01-30", "2027-02-13", "2027-02-17", "2027-02-20"]]

    def listings(self, show, sess, qty, together):
        assert qty == 2 and together is True
        return [{"mtsCategoryName": "HKD 1280", "price": {"minSalePrice": str(self.p)}},
                {"mtsCategoryName": "HKD 980", "price": {"minSalePrice": "9000"}}]


@pytest.fixture
def tmpdata(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "PRICES", tmp_path / "prices.csv")
    monkeypatch.setattr(store, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(runmod, "ROOT", Path(runmod.__file__).resolve().parent.parent)
    sent = []
    monkeypatch.setattr(runmod.notify, "send", lambda title, msg, **kw: sent.append((title, msg, kw)) or True)
    return sent


def test_end_to_end(tmpdata, tmp_path, monkeypatch):
    sent = tmpdata
    monkeypatch.setattr(runmod.report, "build_chart", lambda *a, **k: tmp_path / "x.png")
    # 8 days of runs every 6h at HK$12,000 (before noon HKT = 04:00 UTC daily report)
    t = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    for i in range(32):
        runmod.run(client=FakeClient(12000), now=t + i * timedelta(hours=6))
    reports = [s for s in sent if "daily price report" in s[0]]
    assert len(reports) == 8  # one per day
    assert not [s for s in sent if s[0].startswith("Eason Chan 2")]  # no alerts yet... (titles start with weekday)
    alerts_before = [s for s in sent if "HK$" in s[0]]
    assert alerts_before == []
    now = t + timedelta(days=8, hours=1)
    runmod.run(client=FakeClient(9000), now=now)
    hits = [s for s in sent if "HK$9,000" in s[0]]
    assert len(hits) == 4  # one per concert for HKD 1280; HKD 980 unchanged
    # within 2h: no repeat
    runmod.run(client=FakeClient(8000), now=now + timedelta(hours=1))
    assert len([s for s in sent if "HK$8,000" in s[0]]) == 0
    runmod.run(client=FakeClient(7000), now=now + timedelta(hours=2, minutes=5))
    assert len([s for s in sent if "HK$7,000" in s[0]]) == 4


def test_chart_renders(tmp_path):
    from zoneinfo import ZoneInfo
    from tracker import report
    rows = []
    for i in range(10):
        for c in ["2027-01-30", "2027-02-13", "2027-02-17", "2027-02-20"]:
            rows.append({"checked_at": T0 + timedelta(days=i), "concert_date": c, "category": "HKD 980",
                         "price": 9000 - i * 150})
            rows.append({"checked_at": T0 + timedelta(days=i), "concert_date": c, "category": "HKD 1280",
                         "price": 12000 - i * 100 if c != "2027-02-20" else None})
    p = report.build_chart(rows, ["2027-01-30", "2027-02-13", "2027-02-17", "2027-02-20"],
                           ["HKD 980", "HKD 1280"], ZoneInfo("Asia/Hong_Kong"), tmp_path / "c.png",
                           (T0 + timedelta(days=9)).date())
    assert p.stat().st_size > 10000
    txt = report.summary_text(rows, ["2027-01-30"], ["HKD 980", "HKD 1280"], ZoneInfo("Asia/Hong_Kong"),
                              (T0 + timedelta(days=9)).date())
    assert "HK$7,650 (-150)" in txt
