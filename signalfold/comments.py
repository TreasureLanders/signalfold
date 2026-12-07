"""Part 9 — Comment insights (Comments / audience questions).

Simple, dependency-free: pulls top comments and groups them into questions,
requests ("make a video on..."), praise and complaints.
"""
from __future__ import annotations

import re
from collections import Counter

from .youtube_api import YouTube, YouTubeError

REQUEST = re.compile(r"\b(can you|could you|please (make|do)|make a video|do a video|"
                     r"next video|part 2|tutorial on)\b", re.I)
PRAISE = re.compile(r"\b(love|great|amazing|helpful|thank|best|awesome)\b", re.I)
COMPLAINT = re.compile(r"\b(too long|boring|clickbait|wrong|audio|hate|annoying|"
                       r"misleading|waste)\b", re.I)
STOP = set("the a an and or of to in on for with is are i you this that it was be "
           "your my so just what how do can video".split())


def comment_insights(yt: YouTube, video_id: str, limit: int = 100) -> dict:
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", video_id)
    try:
        texts = yt.comments(m.group(1) if m else video_id, limit)
    except YouTubeError as e:
        if "commentsDisabled" in str(e):
            return {"analysed": 0, "note": "Comments are disabled on this video."}
        raise
    questions = [t for t in texts if "?" in t]
    requests_ = [t for t in texts if REQUEST.search(t)]
    praise = sum(bool(PRAISE.search(t)) for t in texts)
    complaints = [t for t in texts if COMPLAINT.search(t)]
    words = Counter(w for t in texts for w in re.findall(r"[a-z']{3,}", t.lower())
                    if w not in STOP)
    return {
        "analysed": len(texts),
        "questions": questions[:15],
        "video_requests": requests_[:15],
        "praise_count": praise,
        "complaints": complaints[:10],
        "top_words": words.most_common(20),
    }
