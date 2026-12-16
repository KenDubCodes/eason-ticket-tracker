"""Daily trend chart: lowest per-ticket price per day, one panel per concert, one line per ticket type."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

_FONT = Path(__file__).resolve().parent / "fonts" / "NotoSansTC-subset.ttf"
if _FONT.exists():  # Chinese album names; subset of Noto Sans TC (OFL)
    from matplotlib import font_manager

    font_manager.fontManager.addfont(str(_FONT))
    matplotlib.rcParams["font.family"] = font_manager.FontProperties(fname=str(_FONT)).get_name()

COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # validated categorical slots, fixed order
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def concert_label(concert: str, albums: dict | None, fmt: str = "%d %b") -> str:
    label = datetime.fromisoformat(concert).strftime(fmt)
    album = (albums or {}).get(concert)
    return f"{label} {album}" if album else label


def daily_lows(rows: list[dict], tz: ZoneInfo) -> dict[tuple[str, str], dict[date, float]]:
    out: dict[tuple[str, str], dict[date, float]] = defaultdict(dict)
    for r in rows:
        if r["price"] is None:
            continue
        d = r["checked_at"].astimezone(tz).date()
        key = (r["concert_date"], r["category"])
        cur = out[key].get(d)
        out[key][d] = r["price"] if cur is None else min(cur, r["price"])
    return out


def build_chart(rows: list[dict], concerts: list[str], categories: list[str], tz: ZoneInfo,
                path: Path, today: date, albums: dict | None = None) -> Path:
    lows = daily_lows(rows, tz)
    n = len(concerts)
    cols = 2 if n > 1 else 1
    nrows = (n + cols - 1) // cols
    fig, axes = plt.subplots(nrows, cols, figsize=(6.2 * cols, 3.4 * nrows), squeeze=False)
    fig.patch.set_facecolor("white")
    for i, concert in enumerate(concerts):
        ax = axes[i // cols][i % cols]
        title = concert_label(concert, albums, "%a %d %b %Y")
        ax.set_title(title, loc="left", fontsize=11, color=TEXT)
        any_data = False
        for j, cat in enumerate(categories):
            series = sorted(lows.get((concert, cat), {}).items())
            if not series:
                continue
            any_data = True
            xs, ys = zip(*series)
            c = COLORS[j % len(COLORS)]
            ax.plot(xs, ys, color=c, linewidth=2, marker="o", markersize=4, label=cat)
            ax.annotate(f"HK${ys[-1]:,.0f}", (xs[-1], ys[-1]), xytext=(6, 0), textcoords="offset points",
                        va="center", fontsize=9, color=TEXT)
        if not any_data:
            ax.text(0.5, 0.5, "No 2-together listings yet", transform=ax.transAxes, ha="center",
                    va="center", color=TEXT2)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=7))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color("#bbbbbb")
        ax.tick_params(colors=TEXT2, labelsize=8)
        ax.set_ylabel("HK$ per ticket", fontsize=8, color=TEXT2)
        ax.margins(x=0.12)
    for k in range(n, nrows * cols):
        axes[k // cols][k % cols].axis("off")
    handles = [plt.Line2D([], [], color=COLORS[j % len(COLORS)], linewidth=2, marker="o", markersize=4)
               for j in range(len(categories))]
    fig.legend(handles, [f"{c} face value" for c in categories], loc="upper right", ncol=len(categories),
               frameon=False, fontsize=9)
    fig.suptitle(f"Lowest price for 2 seats together, daily low (HKT) - {today:%d %b %Y}",
                 x=0.01, ha="left", fontsize=12, color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def summary_text(rows: list[dict], concerts: list[str], categories: list[str], tz: ZoneInfo,
                 today: date, albums: dict | None = None) -> str:
    lows = daily_lows(rows, tz)
    lines = []
    for concert in concerts:
        parts = []
        for cat in categories:
            s = lows.get((concert, cat), {})
            t = s.get(today)
            if t is None:
                parts.append(f"{cat}: none")
                continue
            prev = [v for d, v in sorted(s.items()) if d < today]
            delta = ""
            if prev:
                diff = t - prev[-1]
                delta = f" ({'+' if diff >= 0 else '-'}{abs(diff):,.0f})"
            parts.append(f"{cat}: HK${t:,.0f}{delta}")
        lines.append(f"{concert_label(concert, albums)}: " + ", ".join(parts))
    return "\n".join(lines)
