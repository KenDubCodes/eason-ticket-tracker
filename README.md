# Eason Chan ticket price tracker

Checks [MoreTickets](https://www.moretickets.com/tour-detail/easonchan-2026-concert) on a schedule for the
lowest price per ticket when buying **2 seats together**, separately for the **HKD 980** and **HKD 1280**
face-value tickets, and sends phone notifications through [ntfy](https://ntfy.sh).

- **Daily report** at 12:00 Hong Kong time: a chart of each day's lowest price per concert and ticket type.
- **Alerts** for each concert and ticket type when the price is a new all-time low or at least 20% below
  the trailing 7-day average. Alerts start after 7 days of history, max one per concert + ticket type every 2 hours.
- Stops after the last concert (`end_date` in `config.yaml`).

## Setup
1. Install the ntfy app (iOS / Android) and subscribe to your topic name (a long random string).
2. Repo **Settings > Secrets and variables > Actions > New repository secret**: `NTFY_TOPIC` = that topic name.
3. **Actions** tab > *Track ticket prices* > *Run workflow* to test (tick "Send the daily report now").

## Changing what is tracked
Edit `config.yaml`: concert dates and albums, ticket types, alert threshold, cooldown, report hour.
Chart font: a small subset of Noto Sans TC (`tracker/fonts`, OFL) covering the 26 album titles; re-subset it if a new title uses other Chinese characters.

## Data
- `data/prices.csv`: every check (UTC time, concert, ticket type, lowest price per ticket, listing count, row).
- `data/state.json`: last alert / report times.
- `reports/latest.png`: the latest daily chart.

## How it reads prices
It calls the same public JSON endpoints the MoreTickets page uses (no login), with a few seconds'
pause between requests: one call for the tour, one for the date list, and one per concert.
