"""Live check against the real YouTube API. Run this on your own computer
before publishing:

    export YOUTUBE_API_KEY=your-key        # Windows: set YOUTUBE_API_KEY=your-key
    python scripts/live_check.py           # optional: --channel @yourchannel --topic "your niche"

It runs every command once, prints PASS/FAIL for each, and uses about
700 of your 10,000 free daily quota units. Nothing is posted or changed on
YouTube: every call is read-only.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signalfold import cli, competitors  # noqa: E402


def check(name, argv, expect):
    out, err = io.StringIO(), io.StringIO()
    t = time.time()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            cli.main(argv)
        data = json.loads(out.getvalue())
        problem = expect(data)
    except SystemExit:
        problem = err.getvalue().strip() or "exited with an error"
    except Exception as e:  # noqa: BLE001
        problem = f"{type(e).__name__}: {e}"
    ok = not problem
    print(f"{'PASS' if ok else 'FAIL'}  {name:<18} {time.time() - t:5.1f}s"
          + ("" if ok else f"   -> {str(problem)[:200]}"))
    return ok, (data if ok else None)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--channel", default="@mkbhd", help="a channel to test with")
    p.add_argument("--channel2", default="@LinusTechTips", help="a second channel")
    p.add_argument("--topic", default="home workout", help="a niche/topic to test with")
    a = p.parse_args()

    from signalfold.youtube_api import load_dotenv
    load_dotenv()
    if not os.environ.get("YOUTUBE_API_KEY"):
        sys.exit("No API key found. Put YOUTUBE_API_KEY=your-key in a .env file in this folder.")

    # keep the test's competitor list away from your real one
    competitors.STORE = Path(tempfile.mkdtemp()) / "competitors.json"

    results = []
    nonempty = lambda d: None if d else "empty result"  # noqa: E731

    results.append(check("stats", ["stats", a.channel],
                         lambda d: None if d.get("subscribers", 0) > 0 else "no subscriber count"))
    results.append(check("audit", ["audit", a.channel, "--limit", "30"],
                         lambda d: None if d.get("findings") else "no findings"))
    results.append(check("channel-outliers", ["channel-outliers", a.channel, "--min-score", "1"], nonempty))
    results.append(check("suggest", ["suggest", a.topic], nonempty))
    results.append(check("keyword", ["keyword", a.topic],
                         lambda d: None if 0 <= d.get("score", -1) <= 100 else "bad score"))
    results.append(check("outliers", ["outliers", a.topic, "--min-score", "1"], nonempty))
    results.append(check("title", ["title", f"5 {a.topic} mistakes", "--keyword", a.topic],
                         lambda d: None if "score" in d else "no score"))
    ok, stats_videos = check("rising", ["rising", a.topic, "--days", "30"], nonempty)
    results.append((ok, stats_videos))
    vid = stats_videos[0]["id"] if stats_videos else "dQw4w9WgXcQ"
    results.append(check("tags", ["tags", vid], lambda d: None if "title" in d else d.get("error")))
    results.append(check("tag-analysis", ["tag-analysis", a.topic], lambda d: None))  # tags may be empty
    results.append(check("trending", ["trending", "--region", "US"], nonempty))
    results.append(check("ideas", ["ideas", a.topic], nonempty))
    results.append(check("comments", ["comments", vid],
                         lambda d: None if "analysed" in d else "no analysis"))
    results.append(check("comp-add", ["comp-add", a.channel, a.channel2],
                         lambda d: None if len(d) == 2 else "not saved"))
    results.append(check("comp-compare", ["comp-compare"],
                         lambda d: None if len(d) == 2 else "expected 2 rows"))
    results.append(check("comp-new", ["comp-new", "--days", "30"], lambda d: None))
    results.append(check("earnings", ["earnings", "100000", "--niche", "tech"],
                         lambda d: None if d.get("estimate_high_usd", 0) > 0 else "no estimate"))

    passed = sum(ok for ok, _ in results)
    print(f"\n{passed}/{len(results)} passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
