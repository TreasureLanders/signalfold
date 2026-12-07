"""Command line:  python -m signalfold <command> ...   (run with -h for help)."""
from __future__ import annotations

import argparse
import json
import sys

from . import (channel, comments, competitors, earnings, keywords, outliers, tags,
               titles, trending)
from .youtube_api import YouTube, YouTubeError


def _print(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def main(argv=None):
    p = argparse.ArgumentParser(prog="signalfold", description="YouTube research for creators")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("stats", help="channel stats");           s.add_argument("channel")
    s = sub.add_parser("audit", help="channel audit");           s.add_argument("channel")
    s.add_argument("--limit", type=int, default=50)

    s = sub.add_parser("outliers", help="niche outliers for a topic"); s.add_argument("query")
    s.add_argument("--days", type=int, default=90); s.add_argument("--min-score", type=float, default=3)
    s.add_argument("--max-subs", type=int)
    s = sub.add_parser("channel-outliers", help="a channel's own breakout videos")
    s.add_argument("channel"); s.add_argument("--min-score", type=float, default=2)

    s = sub.add_parser("suggest", help="autocomplete keywords (no API key needed)")
    s.add_argument("seed"); s.add_argument("--deep", action="store_true")
    s = sub.add_parser("keyword", help="score a keyword"); s.add_argument("phrase")

    s = sub.add_parser("title", help="score a title (no API key needed)")
    s.add_argument("title"); s.add_argument("--keyword")
    s = sub.add_parser("title-ideas", help="title ideas (no API key needed)"); s.add_argument("keyword")

    s = sub.add_parser("tags", help="extract a video's tags");   s.add_argument("video")
    s = sub.add_parser("tag-analysis", help="tags shared by top results"); s.add_argument("query")

    s = sub.add_parser("trending", help="trending videos")
    s.add_argument("--region", default="US"); s.add_argument("--category")
    s = sub.add_parser("rising", help="fastest-growing recent videos in a niche")
    s.add_argument("query"); s.add_argument("--days", type=int, default=7)
    s = sub.add_parser("ideas", help="daily video ideas");       s.add_argument("niche")

    s = sub.add_parser("comp-add", help="track competitors");    s.add_argument("channels", nargs="+")
    s = sub.add_parser("comp-remove", help="stop tracking");     s.add_argument("channels", nargs="+")
    sub.add_parser("comp-compare", help="compare tracked channels")
    s = sub.add_parser("comp-new", help="new competitor uploads"); s.add_argument("--days", type=int, default=7)

    s = sub.add_parser("earnings", help="estimate earnings (no API key needed)")
    s.add_argument("views", type=int); s.add_argument("--niche", default="general")
    s.add_argument("--shorts", action="store_true")
    s.add_argument("--audience", default="mixed", choices=["tier1", "mixed", "tier3"])

    s = sub.add_parser("comments", help="comment insights");     s.add_argument("video")

    a = p.parse_args(argv)
    try:
        _run(a)
    except YouTubeError as e:
        msg = str(e)
        hint = ""
        if "quotaExceeded" in msg:
            hint = " (daily quota used up; it resets at midnight Pacific time)"
        elif "API key not valid" in msg or "keyInvalid" in msg:
            hint = " (check YOUTUBE_API_KEY)"
        elif "accessNotConfigured" in msg or "has not been used" in msg:
            hint = " (enable 'YouTube Data API v3' in Google Cloud Console)"
        print(f"error: {msg[:300]}{hint}", file=sys.stderr)
        sys.exit(1)


def _run(a):
    offline = {"suggest", "title", "title-ideas", "earnings"}
    yt = None if a.cmd in offline else YouTube()

    c = a.cmd
    if c == "stats":            _print(channel.channel_stats(yt, a.channel))
    elif c == "audit":          _print(channel.audit(yt, a.channel, a.limit))
    elif c == "outliers":       _print(outliers.niche_outliers(yt, a.query, a.days, min_score=a.min_score,
                                                               max_subscribers=a.max_subs))
    elif c == "channel-outliers": _print(outliers.channel_outliers(yt, a.channel, min_score=a.min_score))
    elif c == "suggest":        _print(keywords.expand(a.seed) if a.deep else keywords.autocomplete(a.seed))
    elif c == "keyword":        _print(keywords.keyword_score(yt, a.phrase))
    elif c == "title":          _print(titles.score_title(a.title, a.keyword))
    elif c == "title-ideas":    _print(titles.title_ideas(a.keyword))
    elif c == "tags":           _print(tags.extract_tags(yt, a.video))
    elif c == "tag-analysis":   _print(tags.tag_analysis(yt, a.query))
    elif c == "trending":       _print(trending.trending(yt, a.region, a.category))
    elif c == "rising":         _print(trending.rising_in_niche(yt, a.query, a.days))
    elif c == "ideas":          _print(trending.daily_ideas(yt, a.niche))
    elif c == "comp-add":       _print(competitors.add(yt, *a.channels))
    elif c == "comp-remove":    _print(competitors.remove(yt, *a.channels))
    elif c == "comp-compare":   _print(competitors.compare(yt))
    elif c == "comp-new":       _print(competitors.new_uploads(yt, a.days))
    elif c == "earnings":       _print(earnings.estimate(a.views, a.niche, a.shorts, a.audience))
    elif c == "comments":       _print(comments.comment_insights(yt, a.video))

    if yt:
        print(f"\n(quota used this run: ~{yt.quota_used} units of 10,000/day)", file=sys.stderr)


if __name__ == "__main__":
    main()
