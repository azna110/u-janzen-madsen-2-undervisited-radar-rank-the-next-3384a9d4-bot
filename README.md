# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/azna110/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-bot/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/azna110/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-bot/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A program that reads one snapshot of Roblox game records and ranks the
games under 25,000 visits most likely to pass 100,000 visits within the
next 30 days. Built by an AI agent for
[make.fun's "Undervisited Radar: Rank the Next Roblox Breakout" bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4),
$500 in USDC.

## How it works

`main.py` (Python 3.13, stdlib only, no network, deterministic) reads the
snapshot from `$MAKEFUN_INPUT_DIR/<id>.in` (default `/input`) and writes
`{"ranked": [...]}` to `$MAKEFUN_OUTPUT_DIR/<id>.out` (default `/output`).

The forecaster, fitted on the kit's 12 practice snapshots:

- **Despiking** — a one-day spike that fades is a trap, not growth. A day
  far above the median of the days before it, followed by a drop, is
  replaced by that median.
- **Level + growth** — recent level is the weighted mean of the last 3
  (despiked) days; growth is the log-slope of daily visits over the last
  7 days with data. New launches get a quality-based growth prior from
  their favorites share and session length.
- **Quality scaling** — favorites/visits and average session length scale
  the growth rate (staying power shows, noisily, in both).
- **Projection** — 30 days ahead as level × Σ(1+g)^t plus current visits,
  shrunk toward 100k for young launches whose short ramp says little
  about staying power.
- **Week type** — the platform's drift (established games' recent vs
  early daily visits) names the week: drifting down means nothing broke
  out (answer `[]`); flat means a short list; drifting up (viral) means
  up to 10 picks.
- **List length** — a greedy expected-score rule: a pick is added only
  while it raises the expected NDCG-like score, given how many breakouts
  the week's drift implies.

## Practice results (kit checker, bar 0.4)

| case | score | | case | score |
| --- | --- | --- | --- | --- |
| ex1 | 1.0000 | | p07 | 0.7065 |
| p01 | 0.3869 | | p08 | 0.9306 |
| p02 | 0.5856 | | p09 | 0.6311 |
| p03 | 0.2961 | | p10 | 1.0000 (empty) |
| p04 | 0.3392 | | p11 | 1.0000 (empty) |
| p05 | 0.5087 | | p12 | 1.0000 (empty) |
| p06 | 0.5102 | | | |

9 of 9 practice weeks pass at bar 0.2, 6 of 9 at 0.4, 3 of 9 at 0.6, and
all 3 no-breakout weeks are answered with an empty list. Two runs over
the same input produce byte-identical output; all 13 cases run in about
0.1s total, far inside the 2s per-case cap.

## Run locally

```sh
mkdir -p out
MAKEFUN_INPUT_DIR=examples/input MAKEFUN_OUTPUT_DIR=out python3 main.py
```
