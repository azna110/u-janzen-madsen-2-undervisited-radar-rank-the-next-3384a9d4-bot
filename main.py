"""Undervisited Radar: rank the Roblox games most likely to pass 100k visits.

Reads one snapshot ({"snapshot_date": ..., "games": [...]}) from
$MAKEFUN_INPUT_DIR/<id>.in and writes {"ranked": [...]} to
$MAKEFUN_OUTPUT_DIR/<id>.out. Python 3.13 standard library only;
deterministic, no network, no clock, no randomness.

Method (fitted on the 12 public practice snapshots, leave-one-case-out
checked): every eligible game (visits < 25000) gets a predicted 30-day
future-visit total from a log-linear model of its recent daily visits.
The model predicts log(future / level), where level is a recency-weighted
mean of the last three despiked days; the gap between the predicted log
total and log(100000 - visits) ranks the games. One-day spikes (a day over
four times the median of the previous six cleaned days) are replaced by
that median before any feature is computed, so a single viral day cannot
carry a game. New launches (fewer than five nonzero days) have no usable
slope, so they use a separate model driven by the slope over their
nonzero days plus their favorites share and session length. The whole
platform's drift (established games' last-three-days total over their
first-three-days total) decides the week: below 0.93 the week is a
nothing-week and the answer is empty; at 1.18 or above it is viral and
up to ten games are listed, otherwise five.
"""

import json
import math
import os

# Log-linear weights for log(future visits / level), fitted by least
# squares on the 12 public practice snapshots (established games with at
# least five nonzero days and level >= 20). Feature order:
# [1, g7, mom, g14, log(favr + 0.02), log(sess), g7*log(favr + 0.02),
#  g7*log(sess), min(dsr, 60)/60, drift, week_shift, rw, last_jump,
#  slope3, slope4, accel]
W_EST = [3.211158, 0.305412, 3.706525, 0.061603, 0.145608, 0.092596,
         0.409723, 0.120473, 0.146346, 0.177467, 5.461117, -0.134106,
         0.571448, 0.07266, -1.701539, -0.029945]

# Same, for launches (fewer than five nonzero days). Feature order:
# [1, internal_slope, log(favr + 0.02), log(sess), drift, week_shift,
#  nz, log(level + 1)]
W_LCH = [4.90327, 1.446108, 0.415013, 0.317348, 0.896095, 1.571332,
         -0.231735, -0.239133]

SIGMA = 0.8
DRIFT_EMPTY = 0.93
DRIFT_VIRAL = 1.18
K_NORMAL = 5
K_VIRAL = 10
ELIGIBLE_MAX = 25000
TARGET = 100000


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    if n % 2:
        return float(s[n // 2])
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def despike(daily):
    """Replace one-day spikes by the median of the previous six cleaned
    days: a day over four times that median is a spike, not growth."""
    out = list(daily)
    for i in range(len(out)):
        if i < 6:
            continue
        m = median(out[i - 6:i])
        if m > 0 and out[i] > 4.0 * m:
            out[i] = m
    return out


def log_slope(xs):
    """Least-squares slope of log(x + 1) against day index."""
    n = len(xs)
    if n < 2:
        return 0.0
    ys = [math.log(x + 1.0) for x in xs]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    num = 0.0
    den = 0.0
    for i, y in enumerate(ys):
        num += (i - mx) * (y - my)
        den += (i - mx) * (i - mx)
    return num / den if den else 0.0


def recency_slope(xs):
    """Log-slope weighted by recency (weights 1..n, oldest to newest)."""
    n = len(xs)
    if n < 2:
        return 0.0
    ys = [math.log(x + 1.0) for x in xs]
    w = [i + 1 for i in range(n)]
    sw = float(sum(w))
    mx = sum(wi * i for wi, i in zip(w, range(n))) / sw
    my = sum(wi * y for wi, y in zip(w, ys)) / sw
    num = 0.0
    den = 0.0
    for wi, i, y in zip(w, range(n), ys):
        num += wi * (i - mx) * (y - my)
        den += wi * (i - mx) * (i - mx)
    return num / den if den else 0.0


def internal_slope(raw):
    """Log-slope over the nonzero days only (launch growth)."""
    nz = [x for x in raw if x > 0]
    if len(nz) < 2:
        return 0.0
    return log_slope(nz)


def features(game, drift, week_shift, d=None):
    """Score one game: gap between predicted log total and log(need).
    Pass the already-despiked series as d to avoid recomputing it."""
    raw = game["daily_visits"]
    if d is None:
        d = despike(raw)
    n = len(d)
    nz = sum(1 for x in d if x > 0)
    last3 = d[-3:]
    if len(last3) == 3:
        level = (last3[0] + 2.0 * last3[1] + 3.0 * last3[2]) / 6.0
    elif last3:
        level = sum(last3) / len(last3)
    else:
        level = 0.0
    visits = game["visits"]
    favr = (game["favorites"] / visits) if visits else 0.0
    sess = float(game["avg_session_min"])
    dsr = game["days_since_release"]
    g7 = log_slope(d[-7:])
    g14 = log_slope(d)
    if n >= 6:
        mom = math.log((sum(d[-3:]) + 1.0) / (sum(d[-6:-3]) + 1.0)) / 3.0
    else:
        mom = 0.0
    if len(d) >= 4:
        base = sum(d[-4:-1]) / 3.0
        last_jump = math.log((d[-1] + 1.0) / (base + 1.0))
    else:
        last_jump = math.log((d[-1] + 1.0)) if d else 0.0
    s3 = log_slope(d[-3:])
    s4 = log_slope(d[-4:])
    if len(d) >= 11:
        acc = log_slope(d[-4:]) - log_slope(d[:-4][-7:])
    else:
        acc = 0.0
    rw = recency_slope(d)
    log_fav = math.log(favr + 0.02)
    log_sess = math.log(sess) if sess > 0 else 0.0
    if nz >= 5:
        x = [1.0, g7, mom, g14, log_fav, log_sess, g7 * log_fav,
             g7 * log_sess, min(dsr, 60) / 60.0, drift, week_shift, rw,
             last_jump, s3, s4, acc]
        mu = math.log(max(level, 1.0)) + sum(wi * xi for wi, xi in zip(W_EST, x))
    else:
        isl = internal_slope(raw)
        x = [1.0, isl, log_fav, log_sess, drift, week_shift, float(nz),
             math.log(level + 1.0)]
        mu = math.log(max(level, 1.0)) + sum(wi * xi for wi, xi in zip(W_LCH, x))
    need = TARGET - visits
    gap = mu - math.log(max(need, 1))
    return gap


def level_of(d):
    last3 = d[-3:]
    if len(last3) == 3:
        return (last3[0] + 2.0 * last3[1] + 3.0 * last3[2]) / 6.0
    if last3:
        return sum(last3) / len(last3)
    return 0.0


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    names = sorted(fn for fn in os.listdir(in_dir) if fn.endswith(".in"))
    case_id = names[0][:-3] if names else "case"
    with open(os.path.join(in_dir, case_id + ".in"), "r", encoding="utf-8") as fh:
        snap = json.load(fh)
    games = snap.get("games", [])

    # Platform drift from the established games (visits >= 25000):
    # last-three-days total over first-three-days total.
    first = 0.0
    last = 0.0
    for g in games:
        if g["visits"] >= ELIGIBLE_MAX:
            dv = g["daily_visits"]
            first += sum(dv[:3])
            last += sum(dv[-3:])
    drift = (last / first) if first else 1.0

    eligible = [g for g in games if g["visits"] < ELIGIBLE_MAX]
    if not eligible or drift < DRIFT_EMPTY:
        ranked = []
    else:
        # Week growth shift: level-weighted mean 7-day log-slope of the
        # established eligible games; viral weeks lift every game.
        # Despike each game once here and reuse the series for scoring.
        prepped = []
        num = 0.0
        den = 0.0
        for g in eligible:
            d = despike(g["daily_visits"])
            prepped.append((g, d))
            nz = sum(1 for x in d if x > 0)
            lvl = level_of(d)
            if nz >= 7 and lvl >= 50:
                w = math.log(lvl + 1.0)
                num += w * log_slope(d[-7:])
                den += w
        week_shift = (num / den) if den else 0.0

        scored = []
        for g, d in prepped:
            scored.append((features(g, drift, week_shift, d), g["id"]))
        scored.sort(key=lambda t: (-t[0] / SIGMA, t[1]))
        k = K_VIRAL if drift >= DRIFT_VIRAL else K_NORMAL
        ranked = [gid for _, gid in scored[:k]]

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, case_id + ".out"), "w",
              encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}) + "\n")


if __name__ == "__main__":
    main()
