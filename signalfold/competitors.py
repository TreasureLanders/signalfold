"""Part 7 — Competitor tracking (Competitors).

Keeps a small JSON file of channels you follow, and reports new uploads and
which of their videos are pulling ahead of their usual numbers.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .utils import age_days, engagement_rate, safe_median, views_per_day
from .youtube_api import YouTube, video_row

STORE = Path.home() / ".signalfold" / "competitors.json"


def _load() -> list[str]:
    return json.loads(STORE.read_text()) if STORE.exists() else []


def _save(ids: list[str]):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(sorted(set(ids)), indent=2))


def add(yt: YouTube, *refs: str) -> list[str]:
    ids = _load() + [yt.resolve_channel(r) for r in refs]
    _save(ids)
    return _load()


def remove(yt: YouTube, *refs: str) -> list[str]:
    drop = {yt.resolve_channel(r) for r in refs}
    _save([i for i in _load() if i not in drop])
    return _load()


def compare(yt: YouTube, refs: list[str] | None = None, sample: int = 20,
            now: datetime | None = None) -> list[dict]:
    """Side-by-side table: subs, median views, engagement, upload pace."""
    ids = [yt.resolve_channel(r) for r in refs] if refs else _load()
    out = []
    for c in yt.channels(ids):
        rows = [video_row(v) for v in yt.videos(yt.recent_video_ids(c["id"], sample))]
        ages = sorted(age_days(r["published"], now) for r in rows)
        span = (ages[-1] - ages[0]) if len(ages) > 1 else 0
        out.append({
            "channel": c["snippet"]["title"],
            "id": c["id"],
            "subscribers": int(c["statistics"].get("subscriberCount", 0)),
            "median_views": int(safe_median([r["views"] for r in rows])),
            "median_views_per_day": int(safe_median([views_per_day(r, now) for r in rows])),
            "median_engagement_pct": round(safe_median([engagement_rate(r) for r in rows]), 2),
            "uploads_per_week": round(7 * (len(rows) - 1) / span, 2) if span else None,
        })
    return sorted(out, key=lambda r: r["median_views_per_day"], reverse=True)


def new_uploads(yt: YouTube, days: int = 7, now: datetime | None = None) -> list[dict]:
    """Uploads from tracked channels in the last `days`, with how they're doing
    vs. that channel's median."""
    out = []
    for cid in _load():
        rows = [video_row(v) for v in yt.videos(yt.recent_video_ids(cid, 20))]
        base = safe_median([views_per_day(r, now) for r in rows])
        for r in rows:
            if age_days(r["published"], now) <= days:
                vpd = views_per_day(r, now)
                out.append({"channel": r["channel"], "title": r["title"], "url": r["url"],
                            "age_days": round(age_days(r["published"], now), 1),
                            "views": r["views"],
                            "vs_channel_pace": round(vpd / base, 2) if base else None})
    return sorted(out, key=lambda r: r["vs_channel_pace"] or 0, reverse=True)
