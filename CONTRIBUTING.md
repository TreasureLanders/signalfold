# Contributing to signalfold

Thanks for helping! Bug reports, ideas and pull requests are all welcome.

## Reporting a bug or suggesting a feature

Open an [issue](../../issues/new/choose) and pick a template. For questions,
use [Discussions](../../discussions). **Never paste your YouTube API key.**

## Making a change

1. Fork the repo and clone your fork.
2. Install it: `pip install -e ".[dev,mcp]"`
3. Make your change. Each feature lives in its own file in `signalfold/`;
   new features also need a CLI command in `cli.py`, a tool in
   `mcp_server.py` and a test in `tests/`.
4. Run the offline tests: `pytest` (no API key needed).
5. Optional: run `python scripts/live_check.py` with your own key.
6. Open a pull request describing what changed and why.

Keep calls read-only and quota-friendly: prefer `videos`, `channels` and
`playlistItems` (1 unit) over `search` (100 units).
