"""Thin wrapper around the YouTube Data API v3.

Every other module goes through this client, so quota handling and
batching live in one place. Quota costs (default 10,000 units/day):
  search.list = 100 units  |  videos/channels/playlistItems.list = 1 unit
"""
from __future__ import annotations

import os
import re
from typing import Iterable

import requests

API = "https://www.googleapis.com/youtube/v3"


class YouTubeError(RuntimeError):
    pass


def _chunks(items: list, size: int = 50) -> Iterable[list]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def parse_duration(iso: str) -> int:
    """ISO 8601 duration (PT1H2M3S) -> seconds."""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def load_dotenv(path: str | os.PathLike = ".env") -> None:
    """Read KEY=VALUE lines from a .env file (current folder) into the
    environment, without overriding variables that are already set.
    Also accepts a file accidentally saved as .env.txt (Windows Notepad)."""
    from pathlib import Path

    p = Path(path)
    if not p.exists() and Path(str(p) + ".txt").exists():
        p = Path(str(p) + ".txt")
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().removeprefix("export ").strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


class YouTube:
    def __init__(self, api_key: str | None = None, timeout: int = 20):
        load_dotenv()
        self.key = api_key or os.environ.get("YOUTUBE_API_KEY")
        if not self.key:
            raise YouTubeError("No API key found. Put YOUTUBE_API_KEY=your-key in a .env file in this folder, or set it in your terminal.")
        self.timeout = timeout
        self.quota_used = 0

    # -- low level -------------------------------------------------------
    def _get(self, endpoint: str, cost: int, **params) -> dict:
        params["key"] = self.key
        r = requests.get(f"{API}/{endpoint}", params=params, timeout=self.timeout)
        self.quota_used += cost
        if r.status_code != 200:
            raise YouTubeError(f"{endpoint}: {r.status_code} {r.text[:300]}")
        return r.json()

    # -- channels --------------------------------------------------------
    def resolve_channel(self, ref: str) -> str:
        """Accepts a channel ID, @handle or channel URL; returns the channel ID."""
        ref = ref.strip()
        m = re.search(r"(UC[\w-]{22})", ref)
        if m:
            return m.group(1)
        handle = re.search(r"@([\w.\-]+)", ref)
        name = handle.group(1) if handle else ref
        data = self._get("channels", 1, part="id", forHandle="@" + name)
        if data.get("items"):
            return data["items"][0]["id"]
        raise YouTubeError(f"Channel not found: {ref}")

    def channels(self, ids: list[str]) -> list[dict]:
        out = []
        for chunk in _chunks(ids):
            data = self._get(
                "channels", 1,
                part="snippet,statistics,contentDetails,brandingSettings",
                id=",".join(chunk),
            )
            out.extend(data.get("items", []))
        return out

    def channel(self, ref: str) -> dict:
        items = self.channels([self.resolve_channel(ref)])
        if not items:
            raise YouTubeError(f"Channel not found: {ref}")
        return items[0]

    def recent_video_ids(self, channel_id: str, limit: int = 50) -> list[str]:
        """Latest uploads via the uploads playlist (1 unit per 50, not 100 like search)."""
        uploads = "UU" + channel_id[2:]
        ids, token = [], None
        while len(ids) < limit:
            data = self._get(
                "playlistItems", 1, part="contentDetails", playlistId=uploads,
                maxResults=min(50, limit - len(ids)), **({"pageToken": token} if token else {}),
            )
            ids += [i["contentDetails"]["videoId"] for i in data.get("items", [])]
            token = data.get("nextPageToken")
            if not token:
                break
        return ids

    # -- videos ----------------------------------------------------------
    def videos(self, ids: list[str]) -> list[dict]:
        out = []
        for chunk in _chunks(ids):
            data = self._get(
                "videos", 1, part="snippet,statistics,contentDetails", id=",".join(chunk)
            )
            out.extend(data.get("items", []))
        return out

    def search(self, q: str, limit: int = 25, order: str = "relevance",
               published_after: str | None = None, region: str | None = None,
               video_duration: str | None = None) -> list[str]:
        """Returns video IDs. Costs 100 units per page — use sparingly."""
        params = dict(part="id", q=q, type="video", maxResults=min(limit, 50), order=order)
        if published_after:
            params["publishedAfter"] = published_after
        if region:
            params["regionCode"] = region
        if video_duration:
            params["videoDuration"] = video_duration  # short | medium | long
        data = self._get("search", 100, **params)
        return [i["id"]["videoId"] for i in data.get("items", [])]

    def search_total(self, q: str) -> int:
        """YouTube's (rough) total result count for a query."""
        data = self._get("search", 100, part="id", q=q, type="video", maxResults=1)
        return int(data.get("pageInfo", {}).get("totalResults", 0))

    def most_popular(self, region: str = "US", category_id: str | None = None,
                     limit: int = 50) -> list[dict]:
        params = dict(part="snippet,statistics,contentDetails", chart="mostPopular",
                      regionCode=region, maxResults=min(limit, 50))
        if category_id:
            params["videoCategoryId"] = category_id
        return self._get("videos", 1, **params).get("items", [])

    def comments(self, video_id: str, limit: int = 100) -> list[str]:
        data = self._get("commentThreads", 1, part="snippet", videoId=video_id,
                         maxResults=min(limit, 100), order="relevance", textFormat="plainText")
        return [i["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
                for i in data.get("items", [])]


def video_row(v: dict) -> dict:
    """Flatten an API video item into the fields the modules use."""
    s, st = v.get("snippet", {}), v.get("statistics", {})
    return {
        "id": v["id"],
        "url": f"https://youtu.be/{v['id']}",
        "title": s.get("title", ""),
        "channel_id": s.get("channelId", ""),
        "channel": s.get("channelTitle", ""),
        "published": s.get("publishedAt", ""),
        "tags": s.get("tags", []),
        "description": s.get("description", ""),
        "category_id": s.get("categoryId", ""),
        "views": int(st.get("viewCount", 0)),
        "likes": int(st.get("likeCount", 0)),
        "comments": int(st.get("commentCount", 0)),
        "duration_s": parse_duration(v.get("contentDetails", {}).get("duration", "")),
    }
