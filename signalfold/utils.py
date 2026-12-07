from __future__ import annotations

from datetime import datetime, timezone
from statistics import median


def age_days(published_iso: str, now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    if not published_iso:
        return 0.0
    t = datetime.fromisoformat(published_iso.replace("Z", "+00:00"))
    return max((now - t).total_seconds() / 86400, 1 / 24)  # floor at 1 hour


def views_per_day(row: dict, now: datetime | None = None) -> float:
    return row["views"] / age_days(row["published"], now)


def engagement_rate(row: dict) -> float:
    """(likes + comments) / views, as a percentage."""
    return 100 * (row["likes"] + row["comments"]) / row["views"] if row["views"] else 0.0


def safe_median(xs: list[float]) -> float:
    return median(xs) if xs else 0.0


def is_short(row: dict) -> bool:
    return 0 < row.get("duration_s", 0) <= 180


def fmt_num(n: float) -> str:
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(n) >= div:
            return f"{n / div:.1f}{unit}"
    return f"{n:.0f}"


def iso_days_ago(days: int) -> str:
    from datetime import timedelta
    t = datetime.now(timezone.utc) - timedelta(days=days)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")
