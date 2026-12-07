"""Part 2 — Outliers (Outliers / 1of10-style "videos that beat their channel").

Outlier score = video views / median views of that channel's recent uploads.
A score of 5 means the video did 5x the channel's normal.
"""
from __future__ import annotations

from datetime import datetime

from .utils import iso_days_ago, is_short, safe_median, views_per_day
from .youtube_api import YouTube, video_row


def score_against_baseline(rows: list[dict], baseline: float) -> list[dict]:
    out = []
    for r in rows:
        r = dict(r)
        r["outlier_score"] = round(r["views"] / baseline, 2) if baseline else 0.0
        out.append(r)
    return sorted(out, key=lambda r: r["outlier_score"], reverse=True)


def channel_baseline(yt: YouTube, channel_id: str, sample: int = 30,
                     shorts: bool | None = None) -> float:
    """Median views of recent uploads. Pass shorts=True/False to compare like with like."""
    rows = [video_row(v) for v in yt.videos(yt.recent_video_ids(channel_id, sample))]
    if shorts is not None:
        rows = [r for r in rows if is_short(r) == shorts] or rows
    return safe_median([r["views"] for r in rows])


def channel_outliers(yt: YouTube, ref: str, sample: int = 50,
                     min_score: float = 2.0) -> list[dict]:
    """Which of one channel's own videos broke out."""
    cid = yt.resolve_channel(ref)
    rows = [video_row(v) for v in yt.videos(yt.recent_video_ids(cid, sample))]
    base = safe_median([r["views"] for r in rows])
    return [r for r in score_against_baseline(rows, base) if r["outlier_score"] >= min_score]


def niche_outliers(yt: YouTube, query: str, days: int = 90, limit: int = 25,
                   min_score: float = 3.0, max_subscribers: int | None = None,
                   now: datetime | None = None) -> list[dict]:
    """Search a topic, then score each result against its own channel's baseline.

    Quota: 100 (search) + ~1 per channel + ~1 per video batch.
    """
    ids = yt.search(query, limit=limit, order="viewCount", published_after=iso_days_ago(days))
    rows = [video_row(v) for v in yt.videos(ids)]

    chans = {c["id"]: c for c in yt.channels(sorted({r["channel_id"] for r in rows}))}
    baselines: dict[str, float] = {}
    results = []
    for r in rows:
        c = chans.get(r["channel_id"])
        if not c:
            continue
        subs = int(c["statistics"].get("subscriberCount", 0))
        if max_subscribers and subs > max_subscribers:
            continue
        if r["channel_id"] not in baselines:
            baselines[r["channel_id"]] = channel_baseline(
                yt, r["channel_id"], sample=30, shorts=is_short(r))
        base = baselines[r["channel_id"]]
        score = r["views"] / base if base else 0
        if score >= min_score:
            results.append({**r, "subscribers": subs, "channel_median_views": base,
                            "outlier_score": round(score, 2),
                            "views_per_day": round(views_per_day(r, now))})
    return sorted(results, key=lambda r: r["outlier_score"], reverse=True)
