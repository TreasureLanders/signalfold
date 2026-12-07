"""Part 6 — Trending & daily ideas (Trending / Daily Ideas)."""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime

from .utils import iso_days_ago, views_per_day
from .youtube_api import YouTube, video_row

CATEGORIES = {
    "film": "1", "autos": "2", "music": "10", "pets": "15", "sports": "17",
    "travel": "19", "gaming": "20", "people": "22", "comedy": "23",
    "entertainment": "24", "news": "25", "howto": "26", "education": "27",
    "science": "28",
}
STOP = set("the a an and or of to in on for with is are my your i you this that it how "
           "what why vs from at by be new video official full".split())


def trending(yt: YouTube, region: str = "US", category: str | None = None,
             limit: int = 25) -> list[dict]:
    cat = CATEGORIES.get(category, category) if category else None
    rows = [video_row(v) for v in yt.most_popular(region, cat, limit)]
    return [{**r, "views_per_day": round(views_per_day(r))} for r in rows]


def rising_in_niche(yt: YouTube, query: str, days: int = 7, limit: int = 25,
                    now: datetime | None = None) -> list[dict]:
    """Fastest-growing recent uploads for a topic (views per day)."""
    rows = [video_row(v) for v in
            yt.videos(yt.search(query, limit=limit, order="viewCount",
                                published_after=iso_days_ago(days)))]
    for r in rows:
        r["views_per_day"] = round(views_per_day(r, now))
    return sorted(rows, key=lambda r: r["views_per_day"], reverse=True)


def topic_words(rows: list[dict], top: int = 20) -> list[tuple[str, int]]:
    """Most common words/phrases across titles — quick read on what's hot."""
    c: Counter = Counter()
    for r in rows:
        words = [w for w in re.findall(r"[a-z0-9']+", r["title"].lower()) if w not in STOP]
        c.update(words)
        c.update(" ".join(p) for p in zip(words, words[1:]))
    return c.most_common(top)


def daily_ideas(yt: YouTube, niche: str, n: int = 10) -> list[dict]:
    """Ideas = rising videos in your niche, each turned into an angle to try."""
    rising = rising_in_niche(yt, niche, days=14, limit=25)
    ideas = []
    for r in rising[:n]:
        ideas.append({
            "inspired_by": r["title"],
            "url": r["url"],
            "views_per_day": r["views_per_day"],
            "angle": f"Your take on: {r['title']} — for {niche} viewers, "
                     f"with a different hook or a beginner/advanced twist.",
        })
    return ideas
