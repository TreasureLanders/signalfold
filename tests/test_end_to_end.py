"""End-to-end tests: every CLI command and every MCP tool, run through the
real HTTP code against the simulated YouTube in fake_youtube.py."""
from __future__ import annotations

import asyncio
import json

import pytest

from signalfold import cli, competitors
from signalfold.youtube_api import YouTube, YouTubeError

from .fake_youtube import FakeYouTube


@pytest.fixture
def fake(monkeypatch, tmp_path):
    f = FakeYouTube()
    monkeypatch.setattr("requests.get", f.get)
    monkeypatch.setenv("YOUTUBE_API_KEY", "TESTKEY")
    monkeypatch.setattr(competitors, "STORE", tmp_path / "competitors.json")
    return f


def run(capsys, *argv):
    cli.main(list(argv))
    out = capsys.readouterr()
    return json.loads(out.out), out.err


# ---- API client -------------------------------------------------------------

def test_missing_key_is_clear(monkeypatch, tmp_path):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)  # an empty folder, so a real .env can't be found
    with pytest.raises(YouTubeError, match="YOUTUBE_API_KEY"):
        YouTube()


@pytest.mark.parametrize("ref", ["@smallfit", "smallfit",
                                 "https://www.youtube.com/@smallfit",
                                 "UCsmallchannel0000000001",
                                 "https://youtube.com/channel/UCsmallchannel0000000001"])
def test_resolve_channel_formats(fake, ref):
    assert YouTube().resolve_channel(ref) == "UCsmallchannel0000000001"


def test_unknown_channel(fake):
    with pytest.raises(YouTubeError, match="not found"):
        YouTube().resolve_channel("@nobody")


def test_paging_and_batching(fake):
    yt = YouTube()
    ids = yt.recent_video_ids("UCsmallchannel0000000001", limit=60)
    assert len(ids) == 60 and len(set(ids)) == 60           # paged past 50
    assert len(yt.videos(ids)) == 60                          # split into 2 batches
    assert sum(1 for u, _ in fake.calls if u.endswith("/videos")) == 2
    assert yt.quota_used == 4


# ---- every CLI command --------------------------------------------------------

def test_stats(fake, capsys):
    out, err = run(capsys, "stats", "@smallfit")
    assert out["subscribers"] == 4000 and out["video_count"] == 60
    assert "quota used" in err


def test_audit(fake, capsys):
    out, _ = run(capsys, "audit", "@smallfit", "--limit", "50")
    assert out["sample_size"] == 50
    assert out["shorts"] == 10 and out["long_form"] == 40
    assert out["best_recent"]["title"] == "7 Home Workout Mistakes Beginners Make"
    assert any("no tags" in f for f in out["findings"])


def test_channel_outliers(fake, capsys):
    out, _ = run(capsys, "channel-outliers", "@smallfit", "--min-score", "5")
    assert [r["title"] for r in out] == ["7 Home Workout Mistakes Beginners Make"]


def test_niche_outliers(fake, capsys):
    out, _ = run(capsys, "outliers", "home workout", "--days", "90", "--min-score", "3")
    assert out and out[0]["id"] == "s0000000004"
    assert all(r["outlier_score"] >= 3 for r in out)
    # big channel videos are normal for that channel, so they must not appear
    assert not any(r["channel"] == "Big Fitness" for r in out)


def test_niche_outliers_sub_cap(fake, capsys):
    out, _ = run(capsys, "outliers", "home workout", "--min-score", "0", "--max-subs", "10000")
    assert out and all(r["subscribers"] <= 10000 for r in out)


def test_suggest_no_key_needed(fake, capsys, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY")
    out, _ = run(capsys, "suggest", "home workout")
    assert "home workout for beginners" in out
    deep, _ = run(capsys, "suggest", "home workout", "--deep")
    assert len(deep) > len(out)


def test_keyword_score(fake, capsys):
    out, _ = run(capsys, "keyword", "home workout")
    assert 0 <= out["score"] <= 100
    assert out["top_results"] and out["related"]
    assert out["exact_title_match_share"] > 0.5


def test_title_and_ideas(fake, capsys):
    out, _ = run(capsys, "title", "7 Home Workout Mistakes Beginners Make", "--keyword", "home workout")
    assert out["score"] >= 70
    ideas, _ = run(capsys, "title-ideas", "home workout")
    assert len(ideas) == 10 and ideas[0]["score"] >= ideas[-1]["score"]


@pytest.mark.parametrize("ref", ["s0000000001", "https://youtu.be/s0000000001",
                                 "https://www.youtube.com/watch?v=s0000000001&t=3",
                                 "https://youtube.com/shorts/s0000000001"])
def test_tags_any_url(fake, capsys, ref):
    out, _ = run(capsys, "tags", ref)
    assert out["tags"] == ["home workout", "fitness"]


def test_tag_analysis(fake, capsys):
    out, _ = run(capsys, "tag-analysis", "home workout")
    by_tag = {r["tag"]: r for r in out}
    assert by_tag["home workout"]["used_by"] >= by_tag["fitness"]["used_by"]
    again, _ = run(capsys, "tag-analysis", "home workout")
    assert again == out  # deterministic order


def test_trending_and_rising_and_ideas(fake, capsys):
    tr, _ = run(capsys, "trending", "--region", "US", "--category", "sports")
    assert tr and "views_per_day" in tr[0]
    rising, _ = run(capsys, "rising", "home workout", "--days", "30")
    vpd = [r["views_per_day"] for r in rising]
    assert vpd == sorted(vpd, reverse=True)
    ideas, _ = run(capsys, "ideas", "home workout")
    assert ideas and ideas[0]["angle"]


def test_competitors_flow(fake, capsys):
    saved, _ = run(capsys, "comp-add", "@smallfit", "@bigfit")
    assert len(saved) == 2
    table, _ = run(capsys, "comp-compare")
    assert {r["channel"] for r in table} == {"Small Fitness", "Big Fitness"}
    new, _ = run(capsys, "comp-new", "--days", "7")
    assert new and all(r["age_days"] <= 7 for r in new)
    left, _ = run(capsys, "comp-remove", "@bigfit")
    assert left == ["UCsmallchannel0000000001"]


def test_earnings(fake, capsys):
    out, _ = run(capsys, "earnings", "250000", "--niche", "tech", "--audience", "tier1")
    assert 0 < out["estimate_low_usd"] < out["estimate_high_usd"]


def test_comments(fake, capsys):
    out, _ = run(capsys, "comments", "https://youtu.be/s0000000001")
    assert out["analysed"] == 6
    assert any("knee" in q for q in out["video_requests"])
    assert any("Audio" in c for c in out["complaints"])


def test_comments_disabled_is_graceful(fake, capsys):
    out, _ = run(capsys, "comments", "sDISABLED00")
    assert out["analysed"] == 0 and "disabled" in out.get("note", "").lower()


# ---- MCP server: every tool callable -------------------------------------------

def test_mcp_all_tools(fake):
    from signalfold import mcp_server

    mcp_server._yt = None
    calls = {
        "channel_stats": {"channel_ref": "@smallfit"},
        "channel_audit": {"channel_ref": "@smallfit", "limit": 20},
        "niche_outliers": {"query": "home workout"},
        "channel_outliers": {"channel_ref": "@smallfit"},
        "keyword_suggestions": {"seed": "home workout"},
        "keyword_score": {"phrase": "home workout"},
        "score_title": {"title": "Home Workout for Beginners", "keyword": "home workout"},
        "title_ideas": {"keyword": "home workout"},
        "video_tags": {"video": "s0000000001"},
        "tag_analysis": {"query": "home workout"},
        "seo_check": {"title": "t", "description": "d", "tags_list": ["a"], "keyword": "t"},
        "trending_videos": {"region": "US"},
        "daily_ideas": {"niche": "home workout"},
        "competitors_compare": {"channel_refs": ["@smallfit", "@bigfit"]},
        "competitors_new_uploads": {"days": 7},
        "earnings_estimate": {"views": 10000},
        "comment_insights": {"video": "s0000000001"},
    }
    tools = asyncio.run(mcp_server.mcp.list_tools())
    assert {t.name for t in tools} == set(calls), "every tool has a test call"
    for name, args in calls.items():
        res = asyncio.run(mcp_server.mcp.call_tool(name, args))
        assert not getattr(res, "isError", False), f"{name} failed: {res}"


@pytest.mark.parametrize("fname,content", [
    (".env", "YOUTUBE_API_KEY=TESTKEY\n"),
    (".env.txt", "﻿# notepad file\nYOUTUBE_API_KEY = \"TESTKEY\"\n"),
    (".env", "export YOUTUBE_API_KEY='TESTKEY'\n"),
])
def test_dotenv_file(fake, monkeypatch, tmp_path, capsys, fname, content):
    monkeypatch.delenv("YOUTUBE_API_KEY")
    (tmp_path / fname).write_text(content, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    out, _ = run(capsys, "stats", "@smallfit")
    assert out["subscribers"] == 4000


def test_no_key_message(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        cli.main(["stats", "@x"])
    assert ".env" in capsys.readouterr().err
