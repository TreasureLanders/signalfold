"""Offline tests: a fake YouTube client stands in for the real API."""
from datetime import datetime, timedelta, timezone

import pytest

from signalfold import channel, competitors, earnings, outliers, tags, titles, trending
from signalfold.youtube_api import parse_duration

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _iso(days_ago):
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _video(vid, ch, views, days_ago, title="A video", dur="PT10M", tags_=None, desc=""):
    return {"id": vid,
            "snippet": {"title": title, "channelId": ch, "channelTitle": ch.upper(),
                        "publishedAt": _iso(days_ago), "tags": tags_ or [],
                        "description": desc, "categoryId": "27"},
            "statistics": {"viewCount": str(views), "likeCount": str(views // 25),
                           "commentCount": str(views // 200)},
            "contentDetails": {"duration": dur}}


class FakeYT:
    def __init__(self):
        a = [_video(f"a{i:010d}", "UCa", 1000 + 10 * i, 3 * i + 1, tags_=["python"]) for i in range(10)]
        a.append(_video("aBREAKOUT00", "UCa", 50_000, 5, title="Python mistakes"))
        b = [_video(f"b{i:010d}", "UCb", 200_000, 7 * i + 2) for i in range(6)]
        self.v = {x["id"]: x for x in a + b}
        self.ch = {"UCa": a, "UCb": b}
        self.quota_used = 0

    def resolve_channel(self, ref): return ref
    def recent_video_ids(self, cid, limit=50): return [x["id"] for x in self.ch[cid]][:limit]
    def videos(self, ids): return [self.v[i] for i in ids if i in self.v]
    def search(self, q, **kw): return ["aBREAKOUT00", "b0000000000", "a0000000001"]

    def channels(self, ids):
        subs = {"UCa": 5_000, "UCb": 2_000_000}
        return [{"id": i, "snippet": {"title": i, "publishedAt": _iso(900)},
                 "statistics": {"subscriberCount": str(subs[i]), "viewCount": "1",
                                "videoCount": str(len(self.ch[i]))}} for i in ids]

    def channel(self, ref): return self.channels([ref])[0]


def test_parse_duration():
    assert parse_duration("PT1H2M3S") == 3723
    assert parse_duration("PT45S") == 45


def test_channel_outliers_finds_breakout():
    res = outliers.channel_outliers(FakeYT(), "UCa", min_score=5)
    assert [r["id"] for r in res] == ["aBREAKOUT00"]


def test_niche_outliers_respects_sub_cap():
    res = outliers.niche_outliers(FakeYT(), "python", min_score=3, max_subscribers=100_000, now=NOW)
    assert res and all(r["subscribers"] <= 100_000 for r in res)
    assert res[0]["id"] == "aBREAKOUT00"


def test_audit_has_findings():
    a = channel.audit(FakeYT(), "UCa", now=NOW)
    assert a["sample_size"] == 11 and a["findings"]


def test_title_scoring_prefers_good_titles():
    good = titles.score_title("7 Python Mistakes Beginners Make (And How to Fix Them)", "python")
    bad = titles.score_title("vid", "python")
    assert good["score"] > bad["score"]
    assert titles.title_ideas("python")[0]["score"] >= titles.title_ideas("python")[-1]["score"]


def test_seo_check():
    r = tags.seo_check("Python tips", "Python tips for you\n00:00 intro #python "
                       "subscribe " + "x" * 300, ["python", "a", "b", "c", "d"], "python")
    assert r["score"] == 100


def test_earnings_ranges():
    e = earnings.estimate(100_000, "finance", audience="tier1")
    assert e["estimate_low_usd"] < e["estimate_high_usd"]
    s = earnings.estimate(100_000, shorts=True)
    assert s["estimate_high_usd"] < e["estimate_low_usd"]


def test_compare_competitors():
    rows = competitors.compare(FakeYT(), ["UCa", "UCb"], now=NOW)
    assert rows[0]["channel"] == "UCb"


def test_topic_words():
    rows = [{"title": "Python mistakes beginners make"}, {"title": "python mistakes to avoid"}]
    assert ("python mistakes", 2) in trending.topic_words(rows)
