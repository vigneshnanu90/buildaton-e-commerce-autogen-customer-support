import secrets
from datetime import date, datetime, timedelta, timezone


def now_iso(offset: timedelta | None = None) -> str:
    """Current UTC time as ISO 8601 with a Z suffix, e.g. 2026-12-06T08:17:00Z."""
    t = datetime.now(timezone.utc).replace(microsecond=0)
    if offset:
        t += offset
    return t.isoformat().replace("+00:00", "Z")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def day_only(value: str | None) -> str:
    """'2026-12-07T20:00:00Z' -> 'Mon, Dec 7' (same as dayOnly in the UI)."""
    dt = parse_iso(value)
    return f"{dt:%a, %b} {dt.day}" if dt else "—"


def relative_day(value: str | None, today: date | None = None) -> str | None:
    """'2026-12-07T20:00:00Z' -> 'Mon, Dec 7 (tomorrow)', compared with today's date in UTC."""
    dt = parse_iso(value)
    if not dt:
        return None
    today = today or datetime.now(timezone.utc).date()
    delta = (dt.astimezone(timezone.utc).date() - today).days
    label = {0: "today", 1: "tomorrow", -1: "yesterday"}.get(delta)
    if label is None:
        label = f"in {delta} days" if delta > 0 else f"{-delta} days ago"
    return f"{day_only(value)} ({label})"


def is_overdue(status: str, eta: str | None, today: date | None = None) -> bool:
    """An open order whose expected delivery day has already passed (it is running late)."""
    dt = parse_iso(eta)
    if not dt or status in ("delivered", "cancelled"):
        return False
    return dt.astimezone(timezone.utc).date() < (today or datetime.now(timezone.utc).date())


def money(amount: float, currency: str = "USD") -> str:
    symbol = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹"}.get(currency, currency + " ")
    return f"{symbol}{amount:,.2f}"


def short_id(prefix: str = "", length: int = 8) -> str:
    return prefix + secrets.token_hex(length)[:length]


def digits(n: int) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(n))
