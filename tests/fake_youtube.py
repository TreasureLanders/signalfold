"""A simulated YouTube Data API + autocomplete endpoint for offline tests.

It replaces `requests.get`, so the real HTTP code in youtube_api.py and
keywords.py runs unchanged: URLs, parameters, paging, batching and JSON
parsing are all exercised. Responses follow the real API's shape.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

NOW = datetime.now(timezone.utc)


def _iso(days_ago: float) -> str:
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _vid(i: int, prefix: str) -> str:
    return f"{prefix}{i:010d}"[:11]


class Resp:
    def __init__(self, status: int, payload):
        self.status_code = status
        self._p = payload
        self.text = json.dumps(payload)

    def json(self):
        return self._p

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeYouTube:
    """Two channels: a small one with one breakout video, and a big one."""

    def __init__(self):
        self.calls: list[tuple[str, dict]] = []
        self.channels = {
            "UCsmallchannel0000000001": dict(title="Small Fitness", handle="@smallfit",
                                            subs=4_000, views=900_000),
            "UCbigchannel000000000002": dict(title="Big Fitness", handle="@bigfit",
                                            subs=3_000_000, views=900_000_000),
        }
        self.videos: dict[str, dict] = {}
        self.uploads: dict[str, list[str]] = {c: [] for c in self.channels}
        # 60 small-channel uploads (tests paging past 50), every 3 days
        for i in range(60):
            v = _vid(i, "s")
            views = 50_000 if i == 4 else 1_000 + 15 * i
            dur = "PT45S" if i % 5 == 0 else "PT11M20S"
            self._add(v, "UCsmallchannel0000000001", views, 3 * i + 1,
                      f"Home workout day {i}" if i != 4 else "7 Home Workout Mistakes Beginners Make",
                      dur, tags=["home workout", "fitness"] if i % 2 else [],
                      desc="Short desc" if i % 3 else "Full routine\n00:00 intro\n#homeworkout " + "x" * 300)
        for i in range(12):
            self._add(_vid(i, "b"), "UCbigchannel000000000002", 400_000 + 1000 * i, 4 * i + 2,
                      f"Full body home workout {i}", "PT20M", tags=["home workout"], desc="d" * 400)

    def _add(self, vid, ch, views, days, title, dur, tags=None, desc=""):
        self.videos[vid] = {
            "kind": "youtube#video", "id": vid,
            "snippet": {"publishedAt": _iso(days), "channelId": ch,
                        "title": title, "description": desc,
                        "channelTitle": self.channels[ch]["title"],
                        "tags": tags or [], "categoryId": "17"},
            "contentDetails": {"duration": dur},
            "statistics": {"viewCount": str(views), "likeCount": str(views // 30),
                           "commentCount": str(views // 300)},
        }
        if not tags:
            del self.videos[vid]["snippet"]["tags"]  # real API omits empty tags
        self.uploads[ch].append(vid)

    # ---- router -----------------------------------------------------------
    def get(self, url, params=None, timeout=None):
        params = dict(params or {})
        self.calls.append((url, params))
        host = urlparse(url).netloc
        if host == "suggestqueries.google.com":
            q = params["q"]
            return Resp(200, [q, [f"{q} for beginners", f"{q} no equipment", f"{q} 10 minutes"]])
        assert params.get("key") == "TESTKEY", "API key must be sent"
        endpoint = url.rsplit("/", 1)[-1]
        return getattr(self, "_" + endpoint)(params)

    def _channels(self, p):
        if "forHandle" in p:
            ids = [c for c, d in self.channels.items() if d["handle"] == p["forHandle"]]
        else:
            ids = p["id"].split(",")
            assert len(ids) <= 50
        items = []
        for c in ids:
            if c not in self.channels:
                continue
            d = self.channels[c]
            items.append({"id": c,
                          "snippet": {"title": d["title"], "customUrl": d["handle"],
                                      "publishedAt": _iso(2000), "country": "US"},
                          "statistics": {"subscriberCount": str(d["subs"]),
                                         "viewCount": str(d["views"]),
                                         "videoCount": str(len(self.uploads[c]))},
                          "contentDetails": {"relatedPlaylists": {"uploads": "UU" + c[2:]}},
                          "brandingSettings": {"channel": {"keywords": "fitness workout"}}})
        return Resp(200, {"items": items})

    def _playlistItems(self, p):
        ch = "UC" + p["playlistId"][2:]
        if ch not in self.uploads:
            return Resp(404, {"error": {"message": "playlistNotFound"}})
        ids = self.uploads[ch]
        start = int(p.get("pageToken", 0))
        n = min(int(p["maxResults"]), 50)
        page = ids[start:start + n]
        body = {"items": [{"contentDetails": {"videoId": v}} for v in page]}
        if start + n < len(ids):
            body["nextPageToken"] = str(start + n)
        return Resp(200, body)

    def _videos(self, p):
        if p.get("chart") == "mostPopular":
            vids = sorted(self.videos.values(),
                          key=lambda v: -int(v["statistics"]["viewCount"]))
            return Resp(200, {"items": vids[: int(p["maxResults"])]})
        ids = p["id"].split(",")
        assert len(ids) <= 50, "videos.list accepts at most 50 ids"
        return Resp(200, {"items": [self.videos[i] for i in ids if i in self.videos]})

    def _search(self, p):
        assert p["type"] == "video"
        q = p["q"].lower()
        hits = [v for v in self.videos.values()
                if any(w in v["snippet"]["title"].lower() for w in q.split())]
        if "publishedAfter" in p:
            hits = [v for v in hits if v["snippet"]["publishedAt"] >= p["publishedAfter"]]
        if p.get("order") == "viewCount":
            hits.sort(key=lambda v: -int(v["statistics"]["viewCount"]))
        n = int(p["maxResults"])
        return Resp(200, {"pageInfo": {"totalResults": len(hits) * 1000},
                          "items": [{"id": {"kind": "youtube#video", "videoId": v["id"]}}
                                    for v in hits[:n]]})

    def _commentThreads(self, p):
        if p["videoId"] == "sDISABLED00":
            return Resp(403, {"error": {"errors": [{"reason": "commentsDisabled"}]}})
        texts = ["Can you make a video on knee-friendly workouts?",
                 "Love this, so helpful!", "Audio is too quiet", "What mat do you use?",
                 "Please do a part 2", "Great routine thanks"]
        return Resp(200, {"items": [{"snippet": {"topLevelComment": {"snippet": {
            "textDisplay": t}}}} for t in texts]})
