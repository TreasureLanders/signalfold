"""Part 4 — Title scoring & ideas (Title score / Title generator).

Pure heuristics, no API calls. Optionally pass top-ranking titles for the
target keyword so the score also rewards matching what already works.
"""
from __future__ import annotations

import re

POWER_WORDS = {
    "secret", "mistake", "mistakes", "never", "best", "worst", "ultimate", "proven",
    "easy", "fast", "free", "new", "truth", "stop", "why", "how", "finally", "insane",
    "simple", "beginner", "beginners", "guide", "real", "actually", "hidden", "shocking",
}
CLICKBAIT = {"gone wrong", "not clickbait", "you won't believe", "must watch", "!!!"}


def score_title(title: str, keyword: str | None = None,
                competitor_titles: list[str] | None = None) -> dict:
    t = title.strip()
    low = t.lower()
    words = re.findall(r"[\w']+", low)
    score, notes = 50, []

    n = len(t)
    if 40 <= n <= 70:
        score += 15
    elif n < 25:
        score -= 10; notes.append("Very short — add a benefit or hook.")
    elif n > 90:
        score -= 15; notes.append("Over ~90 characters — it will be cut off in search and on mobile.")
    else:
        notes.append("Aim for 40–70 characters.")

    if keyword:
        k = keyword.lower()
        if k in low:
            score += 15
            if low.find(k) <= 20:
                score += 5
            else:
                notes.append("Move the keyword nearer the start.")
        else:
            score -= 10; notes.append(f'Missing the keyword "{keyword}".')

    if any(re.search(r"\d", w) for w in words):
        score += 5
    else:
        notes.append("Numbers (a count, year, time, price) often lift click-through.")

    pw = POWER_WORDS.intersection(words)
    score += min(10, 4 * len(pw))
    if not pw:
        notes.append("No curiosity/benefit word (e.g. mistake, secret, easy, why).")

    if re.search(r"[(\[].+[)\]]", t):
        score += 3
    caps = [w for w in re.findall(r"[A-Za-z]{3,}", t) if w.isupper()]
    if len(caps) > 2:
        score -= 8; notes.append("Too many ALL-CAPS words.")
    if any(c in low for c in CLICKBAIT):
        score -= 10; notes.append("Reads as clickbait.")
    if t.count("!") > 1:
        score -= 5

    if competitor_titles:
        comp_words = set(w for ct in competitor_titles for w in re.findall(r"[\w']+", ct.lower()))
        overlap = len(set(words) & comp_words) / max(1, len(set(words)))
        if overlap > 0.85:
            score -= 5; notes.append("Almost identical to what already ranks — add a twist.")
        elif overlap < 0.2:
            notes.append("Very different from ranking titles — check it matches search intent.")

    return {"title": t, "score": max(0, min(100, score)), "length": n,
            "power_words": sorted(pw), "notes": notes}


TEMPLATES = [
    "{n} {kw} Mistakes Beginners Make (And How to Fix Them)",
    "How to {kw} in {year} (Step-by-Step)",
    "I Tried {kw} for 30 Days — Here's What Happened",
    "The Truth About {kw} Nobody Tells You",
    "{kw}: The Complete Beginner's Guide",
    "Stop Doing This If You Want Better {kw}",
    "{kw} Explained in {n} Minutes",
    "Best {kw} Tips I Wish I Knew Sooner",
    "Why Your {kw} Isn't Working (Easy Fix)",
    "{kw} vs Everything Else — Which Is Actually Worth It?",
]


def title_ideas(keyword: str, n: int = 5, year: int | None = None) -> list[dict]:
    from datetime import date
    year = year or date.today().year
    kw = keyword.strip().title()
    ideas = [tpl.format(kw=kw, n=n, year=year) for tpl in TEMPLATES]
    scored = [score_title(i, keyword) for i in ideas]
    return sorted(scored, key=lambda s: s["score"], reverse=True)
