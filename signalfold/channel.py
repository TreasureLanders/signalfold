"""Part 1 — Channel stats & audit (Channel Stats / Channel Audit)."""
from __future__ import annotations

from collections import Counter
from datetime import datetime

from .utils import (age_days, engagement_rate, fmt_num, is_short, safe_median,
                    views_per_day)
from .youtube_api import YouTube, video_row


def channel_stats(yt: YouTube, ref: str) -> dict:
    c = yt.channel(ref)
    s, st = c["snippet"], c["statistics"]
    return {
        "id": c["id"],
        "title": s["title"],
        "handle": s.get("customUrl", ""),
        "country": s.get("country", ""),
        "created": s["publishedAt"],
        "subscribers": int(st.get("subscriberCount", 0)),
        "total_views": int(st.get("viewCount", 0)),
        "video_count": int(st.get("videoCount", 0)),
        "keywords": c.get("brandingSettings", {}).get("channel", {}).get("keywords", ""),
    }


def channel_videos(yt: YouTube, ref: str, limit: int = 50) -> list[dict]:
    cid = yt.resolve_channel(ref)
    return [video_row(v) for v in yt.videos(yt.recent_video_ids(cid, limit))]


def audit(yt: YouTube, ref: str, limit: int = 50, now: datetime | None = None) -> dict:
    """Health check of the last `limit` uploads, with plain-language findings."""
    stats = channel_stats(yt, ref)
    rows = channel_videos(yt, stats["id"], limit)
    if not rows:
        return {"channel": stats, "findings": ["No public uploads found."]}

    longs = [r for r in rows if not is_short(r)]
    shorts = [r for r in rows if is_short(r)]
    ages = sorted(age_days(r["published"], now) for r in rows)
    gaps = [b - a for a, b in zip(ages, ages[1:])]
    weekday = Counter(datetime.fromisoformat(r["published"].replace("Z", "+00:00"))
                      .strftime("%A") for r in rows)
    hour = Counter(datetime.fromisoformat(r["published"].replace("Z", "+00:00")).hour
                   for r in rows)

    med_views_long = safe_median([r["views"] for r in longs])
    med_views_short = safe_median([r["views"] for r in shorts])
    med_eng = safe_median([engagement_rate(r) for r in rows])
    best = max(rows, key=lambda r: views_per_day(r, now))
    worst = min(rows, key=lambda r: views_per_day(r, now))
    no_tags = sum(1 for r in rows if not r["tags"])
    short_desc = sum(1 for r in rows if len(r["description"]) < 200)

    findings = []
    avg_gap = safe_median(gaps)
    findings.append(f"Uploads about every {avg_gap:.1f} days (median gap).")
    if avg_gap > 14:
        findings.append("Upload gaps over 2 weeks — consistency usually helps the algorithm.")
    if shorts and longs:
        findings.append(f"Long-form median {fmt_num(med_views_long)} views vs Shorts "
                        f"{fmt_num(med_views_short)}.")
    findings.append(f"Median engagement rate {med_eng:.2f}% "
                    f"({'healthy' if med_eng >= 3 else 'below the ~3% rule of thumb'}).")
    if no_tags:
        findings.append(f"{no_tags}/{len(rows)} videos have no tags.")
    if short_desc:
        findings.append(f"{short_desc}/{len(rows)} descriptions are under 200 characters.")
    findings.append(f"Most common upload day: {weekday.most_common(1)[0][0]}, "
                    f"hour (UTC): {hour.most_common(1)[0][0]}:00.")

    return {
        "channel": stats,
        "sample_size": len(rows),
        "long_form": len(longs),
        "shorts": len(shorts),
        "median_views_long": med_views_long,
        "median_views_short": med_views_short,
        "median_engagement_pct": round(med_eng, 2),
        "median_upload_gap_days": round(avg_gap, 1),
        "best_recent": {"title": best["title"], "url": best["url"],
                        "views_per_day": round(views_per_day(best, now))},
        "worst_recent": {"title": worst["title"], "url": worst["url"],
                         "views_per_day": round(views_per_day(worst, now))},
        "findings": findings,
    }
