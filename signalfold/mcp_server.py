"""Expose signalfold to Claude as an MCP server.

Claude Desktop config (claude_desktop_config.json):
{
  "mcpServers": {
    "signalfold": {
      "command": "python",
      "args": ["-m", "signalfold.mcp_server"],
      "env": {"YOUTUBE_API_KEY": "your-key"}
    }
  }
}
"""
from __future__ import annotations

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP

from signalfold import (channel, comments, competitors, earnings, keywords, outliers, tags,
                    titles, trending)
from signalfold.youtube_api import YouTube

mcp = FastMCP("signalfold")
_yt: YouTube | None = None


def yt() -> YouTube:
    global _yt
    _yt = _yt or YouTube()
    return _yt


@mcp.tool()
def channel_stats(channel_ref: str) -> dict:
    """Subscribers, views and video count for a channel (ID, @handle or URL)."""
    return channel.channel_stats(yt(), channel_ref)


@mcp.tool()
def channel_audit(channel_ref: str, limit: int = 50) -> dict:
    """Audit a channel's recent uploads: pace, engagement, Shorts vs long-form, gaps."""
    return channel.audit(yt(), channel_ref, limit)


@mcp.tool()
def niche_outliers(query: str, days: int = 90, min_score: float = 3.0,
                   max_subscribers: int | None = None) -> list[dict]:
    """Videos on a topic that beat their own channel's median views by min_score×."""
    return outliers.niche_outliers(yt(), query, days, min_score=min_score,
                                   max_subscribers=max_subscribers)


@mcp.tool()
def channel_outliers(channel_ref: str, min_score: float = 2.0) -> list[dict]:
    """A channel's own videos that broke out vs. its median."""
    return outliers.channel_outliers(yt(), channel_ref, min_score=min_score)


@mcp.tool()
def keyword_suggestions(seed: str, deep: bool = False) -> list[str]:
    """YouTube autocomplete keywords for a seed (deep=True adds a–z and questions)."""
    return keywords.expand(seed) if deep else keywords.autocomplete(seed)


@mcp.tool()
def keyword_score(phrase: str) -> dict:
    """Estimated 0–100 keyword score from demand vs. competition (approximation)."""
    return keywords.keyword_score(yt(), phrase)


@mcp.tool()
def score_title(title: str, keyword: str | None = None) -> dict:
    """Score a video title 0–100 with improvement notes."""
    return titles.score_title(title, keyword)


@mcp.tool()
def title_ideas(keyword: str) -> list[dict]:
    """Templated, pre-scored title ideas for a keyword."""
    return titles.title_ideas(keyword)


@mcp.tool()
def video_tags(video: str) -> dict:
    """Public tags, hashtags and chapter presence of a video (ID or URL)."""
    return tags.extract_tags(yt(), video)


@mcp.tool()
def tag_analysis(query: str) -> list[dict]:
    """Tags most shared by the top results for a search."""
    return tags.tag_analysis(yt(), query)


@mcp.tool()
def seo_check(title: str, description: str, tags_list: list[str], keyword: str) -> dict:
    """Pre-publish SEO checklist for your own video."""
    return tags.seo_check(title, description, tags_list, keyword)


@mcp.tool()
def trending_videos(region: str = "US", category: str | None = None) -> list[dict]:
    """YouTube's trending chart for a region and optional category (e.g. gaming)."""
    return trending.trending(yt(), region, category)


@mcp.tool()
def daily_ideas(niche: str) -> list[dict]:
    """Video ideas from the fastest-rising recent uploads in a niche."""
    return trending.daily_ideas(yt(), niche)


@mcp.tool()
def competitors_compare(channel_refs: list[str] | None = None) -> list[dict]:
    """Compare channels (or your saved competitor list) side by side."""
    return competitors.compare(yt(), channel_refs)


@mcp.tool()
def competitors_new_uploads(days: int = 7) -> list[dict]:
    """New uploads from saved competitors, ranked by pace vs. their usual."""
    return competitors.new_uploads(yt(), days)


@mcp.tool()
def earnings_estimate(views: int, niche: str = "general", shorts: bool = False,
                      audience: str = "mixed") -> dict:
    """Rough ad-revenue range for a number of views."""
    return earnings.estimate(views, niche, shorts, audience)


@mcp.tool()
def comment_insights(video: str) -> dict:
    """Questions, video requests, praise and complaints from a video's comments."""
    return comments.comment_insights(yt(), video)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
