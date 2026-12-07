"""Part 5 — Tags & SEO (tag extractor, SEO score, description checks)."""
from __future__ import annotations

import re
from collections import Counter

from .utils import safe_median
from .youtube_api import YouTube, video_row


def extract_tags(yt: YouTube, video_id: str) -> dict:
    """Public tags, hashtags and chapters of any video."""
    vid = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", video_id)
    vid = vid.group(1) if vid else video_id
    rows = [video_row(v) for v in yt.videos([vid])]
    if not rows:
        return {"error": "Video not found"}
    r = rows[0]
    return {
        "title": r["title"],
        "tags": r["tags"],
        "hashtags": re.findall(r"#\w+", r["description"]),
        "has_chapters": bool(re.search(r"^\s*0?0:00", r["description"], re.M)),
    }


def tag_analysis(yt: YouTube, query: str, sample: int = 20) -> list[dict]:
    """Which tags the top results for a query share, and the median views
    of videos using each one."""
    rows = [video_row(v) for v in yt.videos(yt.search(query, limit=sample))]
    counts: Counter = Counter()
    views: dict[str, list[int]] = {}
    for r in rows:
        for t in {t.lower() for t in r["tags"]}:
            counts[t] += 1
            views.setdefault(t, []).append(r["views"])
    rows = [{"tag": t, "used_by": c, "median_views": int(safe_median(views[t]))}
            for t, c in counts.items()]
    rows.sort(key=lambda r: (-r["used_by"], -r["median_views"], r["tag"]))
    return rows[:30]


def seo_check(title: str, description: str, tags: list[str], keyword: str) -> dict:
    """SEO checklist for your own upload, before publishing."""
    k = keyword.lower()
    d = description.lower()
    checks = {
        "keyword in title": k in title.lower(),
        "keyword in first 2 lines of description": k in "\n".join(d.splitlines()[:2]),
        "description 250+ characters": len(description) >= 250,
        "keyword in tags": any(k == t.lower() or k in t.lower() for t in tags),
        "5–15 tags": 5 <= len(tags) <= 15,
        "tags under 500 characters total": sum(len(t) for t in tags) + len(tags) <= 500,
        "has chapters (00:00)": bool(re.search(r"^\s*0?0:00", description, re.M)),
        "has 1–3 hashtags": 1 <= len(re.findall(r"#\w+", description)) <= 3,
        "has a link or call to action": bool(re.search(r"https?://|subscribe", d)),
    }
    passed = sum(checks.values())
    return {"score": round(100 * passed / len(checks)), "checks": checks,
            "fix_next": [name for name, ok in checks.items() if not ok]}
