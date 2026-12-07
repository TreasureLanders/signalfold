"""Part 3 — Keyword research (Keywords tool / keyword score).

Real search-volume data is not public, so this module
builds an *approximation* from public signals:
  - demand:      how high the term appears in YouTube autocomplete, plus how
                 many views the top results get per day
  - competition: how big the ranking channels are, and how well the top
                 results already match the exact phrase in their titles
Score = demand vs. competition on a 0-100 scale. Treat it as a ranking signal,
not a real search-volume figure.
"""
from __future__ import annotations

import json
import math
import string
from datetime import datetime

import requests

from .utils import safe_median, views_per_day
from .youtube_api import YouTube, video_row

SUGGEST = "https://suggestqueries.google.com/complete/search"


def autocomplete(seed: str, lang: str = "en", country: str = "us") -> list[str]:
    """YouTube search suggestions for a seed phrase (free, no API key)."""
    r = requests.get(SUGGEST, params={"client": "firefox", "ds": "yt", "q": seed,
                                      "hl": lang, "gl": country}, timeout=15)
    r.raise_for_status()
    data = json.loads(r.text)
    return [s for s in data[1] if s.lower() != seed.lower()]


def expand(seed: str, alphabet: bool = True, questions: bool = True, **kw) -> list[str]:
    """Related keywords: seed + a..z and question prefixes, a related-keywords list."""
    found: dict[str, int] = {}

    def add(items: list[str]):
        for rank, s in enumerate(items):
            found.setdefault(s, rank)

    add(autocomplete(seed, **kw))
    if alphabet:
        for ch in string.ascii_lowercase:
            add(autocomplete(f"{seed} {ch}", **kw))
    if questions:
        for q in ("how to", "what is", "why", "best", "vs"):
            add(autocomplete(f"{q} {seed}", **kw))
    return sorted(found, key=found.get)


def _title_match(title: str, phrase: str) -> float:
    t, words = title.lower(), phrase.lower().split()
    if phrase.lower() in t:
        return 1.0
    return sum(w in t for w in words) / len(words) if words else 0.0


def keyword_score(yt: YouTube, phrase: str, sample: int = 15,
                  now: datetime | None = None) -> dict:
    """Score one keyword. Quota: ~102 units (1 search + videos + channels)."""
    suggestions = autocomplete(phrase)
    # Is the phrase itself a popular completion of its own first word(s)?
    head = " ".join(phrase.split()[:-1]) or phrase[: max(1, len(phrase) // 2)]
    head_sugs = [s.lower() for s in autocomplete(head)]
    ac_rank = head_sugs.index(phrase.lower()) if phrase.lower() in head_sugs else None

    ids = yt.search(phrase, limit=sample)
    rows = [video_row(v) for v in yt.videos(ids)]
    chans = {c["id"]: int(c["statistics"].get("subscriberCount", 0))
             for c in yt.channels(sorted({r["channel_id"] for r in rows}))}

    med_vpd = safe_median([views_per_day(r, now) for r in rows])
    med_subs = safe_median([chans.get(r["channel_id"], 0) for r in rows])
    match = safe_median([_title_match(r["title"], phrase) for r in rows])
    small = sum(1 for r in rows if chans.get(r["channel_id"], 0) < 10_000)

    # 0-100 sub-scores (log scales so one giant video doesn't dominate)
    demand = min(100, 12 * math.log10(1 + med_vpd) + (40 - 4 * ac_rank if ac_rank is not None else 0))
    competition = min(100, 12 * math.log10(1 + med_subs) + 30 * match - 2 * small)
    competition = max(0, competition)
    overall = round(max(0, min(100, 50 + (demand - competition) / 2)))

    return {
        "keyword": phrase,
        "score": overall,
        "demand": round(demand),
        "competition": round(competition),
        "autocomplete_rank": ac_rank,
        "median_views_per_day_top_results": round(med_vpd),
        "median_subscribers_top_results": int(med_subs),
        "exact_title_match_share": round(match, 2),
        "small_channels_ranking": small,
        "related": suggestions[:10],
        "top_results": [{"title": r["title"], "channel": r["channel"], "url": r["url"],
                         "views": r["views"]} for r in rows[:5]],
    }
