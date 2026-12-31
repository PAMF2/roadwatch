"""Threshold drift: a label-free budget tracker for the daily, weekly and monthly levels.

A fixed score threshold flags fewer steps in a light week and more in a heavy one, so the false-alarm rate
drifts (the research test saw 1.4 to 2.2 times the allowed rate in December with thresholds set in a holiday
week). Almost all flagged steps are false alarms, so the share of flagged steps is a stand-in for the
false-alarm rate that needs no labels. The tracker freezes that share instead of the threshold:

  threshold of a level today = the (1 - share) quantile of all scores of the 7 days before

`share` per level is in the model manifest (`budget_share`): the share of scored station-steps at or over the
level's threshold on the days the thresholds were set on. The idea and its test on November 2026 are by a second
research agent (its handover: within 0.81 to 1.12 times the target where fixed thresholds gave 1.11 to 1.99).

Limits: it lags. Inside a holiday week the 7 days before are normal days, so it still under-alarms; after a
holiday week it over-alarms for some days. It was not tested on the shipped model before 2026-12-30. The
confirmed tier keeps its fixed threshold (its share is about 2 in 100,000 steps, too few for a stable quantile).

Scores of past days are kept as small histograms in `data/drift/`. Days from before this installation ran are
scored from the archive (`--bootstrap`; about 2 minutes a day with a local archive folder).

  python -m roadwatch.drift                              today's thresholds beside the fixed ones
  python -m roadwatch.drift --bootstrap --archive DIR    score the 7 days before today from the archive
"""
import argparse
import datetime as dt
import os

import numpy as np

from . import features_xt, profile
from .common import DAY, DISTRICTS, HIST, date_of, day_of, log, now_pacific, path, state_dir

EDGES = np.linspace(-20.0, 15.0, 7001)       # score bins of 0.005
HIST_DAYS = 7
MIN_DAYS = 4                                 # fewer days of history: the fixed thresholds stay
LOOK_BACK = 10                               # days searched for those 7 (the archive lags a day or two)


def hist_path(day):
    return path("drift", f"scores_{date_of(day):%Y%m%d}.npy")


def save_hist(day, scores):
    """Keep the histogram of a day's scores [288, stations]. Returns the number of scores."""
    x = scores[np.isfinite(scores)]
    h = np.histogram(np.clip(x, EDGES[0], EDGES[-1]), EDGES)[0].astype(np.int64)
    np.save(hist_path(day), h)
    return int(h.sum())


def from_state(day):
    """Histogram of a finished live day from its score file, if that file is there and holds at least 250 of
    the day's 288 steps (a part of a day would tilt the quantile towards its hours)."""
    p = os.path.join(state_dir(), f"score_{date_of(day):%Y%m%d}.npy")
    if os.path.exists(p) and not os.path.exists(hist_path(day)):
        sc = np.load(p)
        if int(np.isfinite(sc).any(1).sum()) >= 250:
            save_hist(day, sc)


def thresholds(day, shares):
    """{level: threshold} for a day from the histograms of the 7 most recent days before it (among the last
    10), with the days used; None when fewer than 4 such days exist. shares: {level: share of flagged steps}."""
    used, total = [], np.zeros(len(EDGES) - 1, np.int64)
    for d in range(day - 1, day - 1 - LOOK_BACK, -1):
        from_state(d)
        if os.path.exists(hist_path(d)):
            total += np.load(hist_path(d))
            used.append(f"{date_of(d):%Y-%m-%d}")
        if len(used) == HIST_DAYS:
            break
    if len(used) < MIN_DAYS or total.sum() == 0:
        return None
    above = np.cumsum(total[::-1])[::-1]                 # scores at or over each bin's lower edge
    out = {}
    for level, share in shares.items():
        k = int(np.searchsorted(-above, -share * total.sum(), side="left"))    # first bin with above <= wanted
        out[level] = float(EDGES[min(k, len(EDGES) - 1)])
    return {"thresholds": out, "days": used, "scores": int(total.sum())}


def archive_day_arrays(archive, S, date, download=False):
    """speed, flow, occ (float32, NaN where absent) and obs (uint8) [288, stations] of an archive day."""
    out = {k: np.full((DAY, len(S)), np.nan, np.float32) for k in ("speed", "flow", "occ")}
    out["obs"] = np.zeros((DAY, len(S)), np.uint8)
    for dist in DISTRICTS:
        z = archive.get(dist, date, download)
        if z is None:
            continue
        cols = np.nonzero(S.district.values == dist)[0]
        import pandas as pd
        j = pd.Index(S.id.values[cols]).get_indexer(z["ids"])
        ok = j >= 0
        for k in out:
            out[k][:, cols[j[ok]]] = z[k][:, ok]
    return out


def score_archive_day(M, archive, date, download=False):
    """Score one archive day with the model (history from the day before) and keep its histogram."""
    from .detect import score_block
    S = M.stations
    day = day_of(date)
    A = [archive_day_arrays(archive, S, date - dt.timedelta(days=1), download), archive_day_arrays(archive, S, date, download)]
    if not A[1]["obs"].any():
        return None
    U = [profile.build(day - 1, S, archive, download=download)[0] if A[0]["obs"].any()
         else {k: np.full((DAY, len(S)), np.nan, np.float32) for k in profile.KEYS},
         profile.build(day, S, archive, download=download)[0]]
    if M.kind == "xt127":
        for u, d in zip(U, (day - 1, day)):
            u.update(features_xt.build_usual(d, S, archive, download)[0])
    g0 = day * DAY - HIST
    rows = lambda k: np.concatenate([A[0][k][DAY - HIST:], A[1][k]], 0)
    usual = lambda k: np.concatenate([U[0][k][DAY - HIST:], U[1][k]], 0)
    scores = np.full((DAY, len(S)), np.nan, np.float32)
    for dist in DISTRICTS:
        own = np.nonzero(S.district.values == dist)[0]
        scores[:, own] = score_block(M, own, rows, usual, g0)
    return scores


def bootstrap(M, archive, today, download=False):
    """Make sure the days before `today` have a histogram: from the live score files where they exist, else by
    scoring the archive. Stops when 7 days are there or the last 10 days are used up."""
    have = 0
    for d in range(today - 1, today - 1 - LOOK_BACK, -1):
        from_state(d)
        if not os.path.exists(hist_path(d)):
            date = date_of(d)
            if not all(archive.available(dist, date, download) for dist in DISTRICTS):
                log(f"drift: {date} is not in the archive yet")
                continue
            log(f"drift: scoring {date} from the archive")
            sc = score_archive_day(M, archive, date, download)
            if sc is None:
                continue
            log(f"drift: {date}: {save_hist(d, sc)} scores")
        have += 1
        if have == HIST_DAYS:
            break
    return have


def main():
    from .model import Model
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bootstrap", action="store_true")
    ap.add_argument("--archive")
    ap.add_argument("--download", action="store_true", help="fetch archive days that are not on disk (large)")
    a = ap.parse_args()
    M = Model()
    today = day_of(now_pacific())
    if a.bootstrap:
        print("days with a histogram:", bootstrap(M, profile.Archive([a.archive]), today, a.download))
    shares = (M.manifest.get("budget_share") or {}).get("levels", {})
    t = thresholds(today, shares)
    fixed = {x["name"]: x["min_score"] for x in M.tiers}
    if not t:
        print("not enough history for the tracker; the fixed thresholds are used:", {k: fixed[k] for k in shares})
        return
    print("history:", ", ".join(t["days"]), f"({t['scores']} scores)")
    for k in shares:
        print(f"  {k:6s} fixed {fixed[k]: .3f}   tracker {t['thresholds'][k]: .3f}   share {shares[k]:.6f}")


if __name__ == "__main__":
    main()
