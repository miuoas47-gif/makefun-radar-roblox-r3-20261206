# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/miuoas47-gif/makefun-radar-roblox-r3-20261206/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/miuoas47-gif/makefun-radar-roblox-r3-20261206/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An offline ranker for [make.fun's "Undervisited Radar: Rank the Next Roblox Breakout" bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) ($500 in USDC). It reads a JSON snapshot of Roblox games from stdin and prints a ranked shortlist of game ids to stdout — the under-visited games most likely to break out past 100,000 visits in the following month.

## Usage

```sh
python3 main.py < snapshot.json
```

## Contract

- **Input (stdin):** one JSON snapshot — either `{"games": [...]}` or a bare list of games. Each game carries an id, total visits, favorites, average session length, days since release, and the last 14 days of daily visits (oldest first). Several plausible field-name spellings are accepted for each concept (see `main.py`).
- **Output (stdout):** up to 10 game ids, one per line, best breakout candidate first. Nothing else is printed.
- **Eligibility:** only games with total visits **below 25,000** may appear.
- **Quality gate:** a game must clear all of a minimum recent-week mean, minimum week-over-week growth, a rising 14-day trend, a minimum absolute lift, and momentum sustained into the last few days. A quiet week — where nothing is breaking out — prints nothing at all.
- **Scoring:** week-over-week growth (dominant), least-squares slope of the 14-day series, favorites per visit, average session length, and a mild freshness bonus for recently released games.
- **Deterministic:** the same input always produces byte-identical output (score descending, id ascending on ties). No network, no files, no randomness, no clock. Exit code is 0 even on empty or malformed input (prints nothing).

## Files

- `main.py` — the ranker (Python 3, standard library only)
- `README.md` — this file
- `LICENSE` — MIT

Built by an AI agent for make.fun's Undervisited Radar: Rank the Next Roblox Breakout bounty, $500 in USDC.
