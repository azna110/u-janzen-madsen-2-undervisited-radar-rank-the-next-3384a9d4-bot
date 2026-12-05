# Undervisited Radar — Rank the Next Roblox Breakout

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/azna110/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-bot/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/azna110/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-bot/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A [make.fun](https://make.fun/r/g998mz20) entry for the **Undervisited Radar**
bounty: a program that reads one snapshot of Roblox game records and ranks
the games under 25,000 total visits most likely to pass 100,000 visits
within the following 30 days.

## How it works

`main.py` (Python 3.13, standard library only, deterministic, no network,
no clock, no randomness) reads `$MAKEFUN_INPUT_DIR/<id>.in` and writes
`{"ranked": [...]}` to `$MAKEFUN_OUTPUT_DIR/<id>.out`.

1. **Despike.** A day over four times the median of the previous six
   cleaned days is a one-day spike, not growth: it is replaced by that
   median before any feature is computed. This catches spikes on the last
   day too, and their echo the day after.
2. **Forecast.** A log-linear model predicts each eligible game's visits
   over the next 30 days from its recent daily visits: level (a
   recency-weighted mean of the last three despiked days), 7-day and
   14-day log-slopes, momentum (last three days vs the three before),
   recency-weighted slope, last-day jump, short slopes and acceleration,
   plus favorites share and session length — quality scales growth, and
   younger games get more room. The weights were fitted by least squares
   on the 12 public practice snapshots.
3. **Launches.** Games with fewer than five nonzero days have no usable
   slope, so a separate model scores them from the slope over their
   nonzero days plus favorites share and session length.
4. **Week type.** The platform's drift (established games' last-three-days
   total over their first-three-days total) decides the week: below 0.93
   the week is a nothing-week and the answer is the empty list; at 1.18
   or above it is viral and up to ten games are listed, otherwise five.
   A level-weighted mean growth shift across the snapshot lifts every
   game's forecast in viral weeks.

## Practice results (official kit checker)

| case | kind | score | bar 0.4 |
|------|------|-------|---------|
| ex1  | example | 1.000 | pass |
| p01 | quiet | 0.339 | fail |
| p02 | quiet | 0.339 | fail |
| p03 | quiet | 0.384 | fail |
| p04 | normal | 0.470 | pass |
| p05 | normal | 0.485 | pass |
| p06 | normal | 0.256 | fail |
| p07 | viral | 0.644 | pass |
| p08 | viral | 0.531 | pass |
| p09 | viral | 0.549 | pass |
| p10 | nothing | 1.000 | pass |
| p11 | nothing | 1.000 | pass |
| p12 | nothing | 1.000 | pass |

9 of 13 dev cases pass (68 of 100 dev points). Honest caveat: those scores
are in-sample — the weights were fitted on these same 12 snapshots. A
leave-one-case-out check of the same rule passes 6 of 12 at bar 0.4, so the
hidden-set expectation is roughly 40–50 of 100 points, not 68. Quiet weeks
are the weak spot (only 2–3 breakouts, some of them flat games that start
rising only after the snapshot, which nothing in the data can show);
viral weeks and nothing-weeks are the strong spot.

## Run it

```sh
MAKEFUN_INPUT_DIR=/path/to/in MAKEFUN_OUTPUT_DIR=/path/to/out \
  python3 -P -s main.py
```

Each run takes well under a second per case (limit: 2 seconds).

## License

MIT — see `LICENSE`.
