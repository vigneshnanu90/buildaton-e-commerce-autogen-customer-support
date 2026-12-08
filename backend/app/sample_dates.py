"""Keeps the sample orders' dates current.

The sample data (app/seed.py) is written as of SAMPLE_DAY: an order "out for delivery, arriving tomorrow",
one "shipped, arriving today" and so on. Left as it is, a few days later every open order is overdue
("expected Mon, Dec 7" on Dec 8). So on startup, and once a day while the server runs, the sample orders'
dates move forward by the days that have passed: the same story, told relative to today.
Only the sample orders move (orders placed through the app keep their real dates), and the day the data
was last moved to is kept in data/sample_day.txt. Turn it off with SAMPLE_DATES_FOLLOW_TODAY=false.
"""

import logging
from datetime import date, datetime, timedelta, timezone

from app.config import get_settings
from app.storage.stores import orders_store

log = logging.getLogger(__name__)

SAMPLE_DAY = date(2026, 12, 6)  # the "today" the sample orders in app/seed.py were written for
_ORDER_FIELDS = ("ordered_at", "eta", "updated_at")


def _marker():
    return get_settings().resolved_data_dir / "sample_day.txt"


def reset_marker() -> None:
    """The sample data was just written again: it is back at SAMPLE_DAY."""
    _marker().unlink(missing_ok=True)


def _shift(value, days: int):
    if isinstance(value, datetime):
        return value + timedelta(days=days)
    if isinstance(value, str) and len(value) >= 10 and value[4] == "-":
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
        return (dt + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return value


def refresh(today: date | None = None) -> int:
    """Move the sample orders forward to today. Returns the number of days moved (0 if already current)."""
    if not get_settings().sample_dates_follow_today:
        return 0
    from app.seed import ORDERS  # the sample order IDs

    marker = _marker()
    try:
        current = date.fromisoformat(marker.read_text().strip()) if marker.exists() else SAMPLE_DAY
    except ValueError:
        current = SAMPLE_DAY
    today = today or datetime.now(timezone.utc).date()
    days = (today - current).days
    if days <= 0:
        return 0
    sample = {o["order_id"] for o in ORDERS}
    with orders_store().transaction() as tx:
        orders, events = tx.table("orders"), tx.table("order_events")
        for row in orders.all():
            if row["order_id"] in sample:
                orders.update({"order_id": row["order_id"]}, {f: _shift(row.get(f), days) for f in _ORDER_FIELDS})
        for row in events.all():
            if row["order_id"] in sample and row.get("at"):
                events.update({"order_id": row["order_id"], "status": row["status"]}, {"at": _shift(row["at"], days)})
    marker.write_text(today.isoformat())
    log.info("Moved the sample orders' dates forward %d day(s) to %s", days, today)
    return days
