# signalfold — open, modular YouTube research tools

![tests](https://github.com/TreasureLanders/signalfold/actions/workflows/tests.yml/badge.svg)
![license](https://img.shields.io/badge/license-MIT-blue)

Find what's working in your niche — breakout videos, rising topics, keywords
worth targeting — using only the public YouTube Data API.

> Independent open-source project. Not affiliated with or endorsed by
> YouTube or Google. "YouTube" is a trademark of Google LLC.

Creator research split into 9 independent parts. Each part is one Python file you can use
on its own, from the command line, or from Claude through the MCP server.

| # | Feature | signalfold module | Needs API key? |
|---|---|---|---|
| 1 | Channel stats & channel audit | `signalfold/channel.py` | yes |
| 2 | Outliers (videos beating their channel) | `signalfold/outliers.py` | yes |
| 3 | Keyword research & keyword score | `signalfold/keywords.py` | suggestions: no · score: yes |
| 4 | Title score & title generator | `signalfold/titles.py` | no |
| 5 | Tag extractor, tag analysis, SEO checklist | `signalfold/tags.py` | extractor: yes · SEO check: no |
| 6 | Trending & daily ideas | `signalfold/trending.py` | yes |
| 7 | Competitor tracking | `signalfold/competitors.py` | yes |
| 8 | Earnings calculator | `signalfold/earnings.py` | no |
| 9 | Comment insights | `signalfold/comments.py` | yes |

Shared pieces: `youtube_api.py` (all API calls + quota counter) and `utils.py`.

## Setup

1. Install Python 3.10+, then either
   - install straight from GitHub: `pip install "signalfold[mcp] @ git+https://github.com/TreasureLanders/signalfold"`
   - or clone and install locally: `git clone https://github.com/TreasureLanders/signalfold && cd signalfold && pip install -e ".[mcp,dev]"`

   This adds two commands: `signalfold` (same as `python -m signalfold`) and `signalfold-mcp`.
2. Get a free YouTube Data API v3 key: Google Cloud Console → new project →
   enable **YouTube Data API v3** → Credentials → Create API key.
3. Save the key in a file named `.env` in the signalfold folder (one line:
   `YOUTUBE_API_KEY=your-key`). A copy of `.env.example` works; a file Notepad
   saved as `.env.txt` is read too. `.env` is in `.gitignore`, so it is never
   uploaded. Or set it in your terminal instead: `export YOUTUBE_API_KEY=your-key`
   (Windows: `set YOUTUBE_API_KEY=your-key`).

## Command line examples

```bash
python -m signalfold stats @mkbhd
python -m signalfold audit @yourchannel
python -m signalfold outliers "home workout" --days 60 --max-subs 100000
python -m signalfold channel-outliers @yourchannel
python -m signalfold suggest "budget travel" --deep        # no key needed
python -m signalfold keyword "budget travel japan"
python -m signalfold title "7 Budget Travel Mistakes" --keyword "budget travel"
python -m signalfold title-ideas "budget travel"
python -m signalfold tags https://youtu.be/VIDEO_ID
python -m signalfold trending --region US --category gaming
python -m signalfold ideas "budget travel"
python -m signalfold comp-add @rival1 @rival2 && python -m signalfold comp-new --days 7
python -m signalfold earnings 250000 --niche tech --audience tier1
python -m signalfold comments VIDEO_ID
```

## Use it from Claude (MCP)

Add to Claude Desktop's `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "signalfold": {
      "command": "signalfold-mcp",
      "env": { "YOUTUBE_API_KEY": "your-key" }
    }
  }
}
```

Restart Claude Desktop; you'll get 17 tools (channel_audit, niche_outliers,
keyword_score, score_title, daily_ideas, competitors_compare, …).

## Quota (free tier = 10,000 units/day)

- Searches cost **100 units** each; everything else ~1 unit per 50 items.
- `keyword`, `outliers`, `rising`, `ideas`, `tag-analysis` each do one search
  (~100–150 units) → roughly 60–90 of those per day.
- `stats`, `audit`, `channel-outliers`, `comp-*`, `trending` are cheap (1–10 units).
- The CLI prints the units each run used.

## Limits

- **Search volume / keyword score** is an approximation from public signals
  (autocomplete rank, views/day and channel size of top results). YouTube does
  not publish real search volumes, so treat the score as a ranking signal.
- **Earnings** are rough ranges from typical RPMs — edit `NICHE_RPM` in
  `earnings.py` with your own numbers from YouTube Studio for better results.
- **Your own private analytics** (watch time, CTR, retention) need the YouTube
  Analytics API with OAuth sign-in — not included here.
- The keyword suggestions use Google's public autocomplete endpoint, which is
  unofficial and may change.

## Testing

**Offline (no API key, no internet):**

```bash
pip install -e ".[dev,mcp]"
pytest
```

40 tests run every CLI command and all 17 MCP tools through the real HTTP code
against a simulated YouTube API (`tests/fake_youtube.py`), including paging past
50 videos, every channel/video URL format, comments turned off and missing keys.
GitHub Actions runs them on every push.

**Live (your API key, ~700 quota units, read-only):**

```bash
export YOUTUBE_API_KEY=your-key
python scripts/live_check.py --channel @yourchannel --topic "your niche"
```

Prints PASS/FAIL for each of the 17 commands. Run it before each release.

## Project layout

```
signalfold/
├── signalfold/              # the package — one file per feature
│   ├── youtube_api.py   # shared API client + quota counter
│   ├── utils.py
│   ├── channel.py  outliers.py  keywords.py  titles.py  tags.py
│   ├── trending.py competitors.py earnings.py comments.py
│   ├── cli.py           # `signalfold` command
│   └── mcp_server.py    # `signalfold-mcp` — Claude integration
├── tests/               # offline tests (simulated YouTube API)
├── scripts/live_check.py  # live test with your API key
└── .github/workflows/   # runs the tests on every push
```

## Contributing

Each feature lives in one module with no dependencies on the others except
`youtube_api.py` and `utils.py`, so new parts are easy to add: write the module,
add a CLI subcommand in `cli.py`, an MCP tool in `mcp_server.py`, and a test.

## License

MIT — see [LICENSE](LICENSE).
