"""Leak checks (a) and (e) on all six districts, from the saved arrays, plus raw-file spot checks.  python checks.py"""
import json, warnings
import numpy as np, pandas as pd
from aud import *
warnings.simplefilter("ignore")
S9 = stations_from_xml()
cols = np.nonzero(S9.district.isin(SIX).values)[0]
out = {}

# ---- (a) usual profile of every test day, recomputed from the three EARLIER same weekdays only
def nanq(st, qs):
    """Quantiles along axis 0 ignoring NaN (linear between order statistics), by sorting: NaN sort last."""
    x = np.sort(st, axis=0); n = np.isfinite(x).sum(0); res = []
    for q in qs:
        h = q * np.maximum(n - 1, 0); lo = np.floor(h).astype(int); hi = np.minimum(lo + 1, np.maximum(n - 1, 0))
        a = np.take_along_axis(x, lo[None], 0)[0]; b = np.take_along_axis(x, hi[None], 0)[0]
        v = a + (b - a) * (h - lo); v[n == 0] = np.nan; res.append(v)
    return res


def meas_vals(field, day):
    a, b = day * 288 - 2, (day + 1) * 288 + 2
    aa = max(a, 0)
    v = rd(field, aa, b, np.float16, cols=cols).astype(np.float32)
    v[rd("obs", aa, b, np.uint8, cols=cols) < 50] = np.nan
    if (day, field) in HIDE:                               # see the note on district 6 below
        v[-2:, HIDE[day, field]] = np.nan
    return np.concatenate([np.full((aa - a, v.shape[1]), np.nan, np.float32), v])

HIDE = {}
tot = {k: [0, 0, 0.0] for k in ("speed", "spread", "occ", "flow")}
import sys
PART_A = '--skip-a' not in sys.argv
for day in (list(range(D0, D1)) + [21, 22, 23, 24, 29] if PART_A else []):          # test days and the five threshold days
    refs = (day - 7, day - 14, day - 21)
    for field in ("speed", "occ", "flow"):
        st = np.stack([meas_vals(field, r)[k:k + 288] for r in refs for k in range(5)])
        q25, med, q75 = nanq(st, (0.25, 0.5, 0.75)); mine = {field: med}
        if field == "speed":
            mine["spread"] = np.maximum((q75 - q25) / 1.349, 1.0)
        for k, m in mine.items():
            m = m.astype(np.float16).astype(np.float32)
            th = rd("u_" + k, day * 288, (day + 1) * 288, np.float16, cols=cols).astype(np.float32)
            bad = (th != m) & ~(np.isnan(th) & np.isnan(m))
            tot[k][0] += int(bad.sum()); tot[k][1] += th.size; tot[k][2] = max(tot[k][2], float(np.nanmax(np.abs(th - m))))
    print("profile day", day, {k: v[0] for k, v in tot.items()}, flush=True)
out["profile_cells_differing"] = {k: {"differing": v[0], "cells": v[1], "max_abs_diff": v[2]} for k, v in tot.items()}
print("(a) usual profile, 14 test days + 5 threshold days, six districts: cells differing from my 'earlier days only' rebuild:", out["profile_cells_differing"])

# day 43 (14 Dec), district 6, steps 286-287: the saved profile is what one gets when the first two steps of
# 8 Dec (day 37) were not yet loaded for district 6 (the profile ran while that district was still arriving)
d6 = np.nonzero(S9.district.values[cols] == 6)[0]
HIDE = {(36, f): d6 for f in ("speed", "occ", "flow")}
n6 = 0
for field in ("speed", "occ", "flow"):
    st = np.stack([meas_vals(field, r)[k:k + 288] for r in (36, 29, 22) for k in range(5)])
    m = nanq(st, (0.5,))[0].astype(np.float16).astype(np.float32)
    th = rd("u_" + field, 43 * 288, 44 * 288, np.float16, cols=cols).astype(np.float32)
    n6 += int(((th != m) & ~(np.isnan(th) & np.isnan(m))).sum())
HIDE = {}
print("day 43 with the first two steps of 8 Dec hidden for district 6: cells differing (speed, occ, flow):", n6)
out["day43_district6_explained_cells_left"] = n6

# ---- train-day profiles: which days do they depend on? (plan: the 3 other weeks among 1-28 Nov)
day = 10
for name, refs in (("other weeks among 1-28 Nov (3, 17, 24 Nov)", (3, 17, 24)), ("earlier weeks only", (3,))):
    st = np.stack([meas_vals("speed", r)[k:k + 288] for r in refs for k in range(5)])
    m = nanq(st, (0.5,))[0].astype(np.float16).astype(np.float32)
    th = rd("u_speed", day * 288, (day + 1) * 288, np.float16, cols=cols).astype(np.float32)
    print("train day 10 (11 Nov) usual speed =", name, ":", int(((th != m) & ~(np.isnan(th) & np.isnan(m))).sum()), "cells differ of", th.size)

# ---- raw files against the saved arrays: a sample of days in every one of the six districts
bad = {}; unk = set()
for d in SIX:
    own = np.nonzero(S9.district.values == d)[0]
    pos = pd.Series(np.arange(len(own)), index=S9.id.values[own])
    for day in (16, 23, 30, 36, 43):
        ds = (T0 + pd.Timedelta(days=day)).strftime("%Y_%m_%d")
        df = pd.read_csv(f"{ARCH}/data/d{d:02d}_text_station_5min_{ds}.txt.gz", header=None, usecols=[0, 1, 5, 8, 9, 10, 11],
                         names=["t", "id", "typ", "obs", "flow", "occ", "speed"], dtype={"t": str, "typ": str})
        df = df[df.typ == "ML"]
        step = df.t.str.slice(11, 13).astype(int).values * 12 + df.t.str.slice(14, 16).astype(int).values // 5
        j = pos.reindex(df.id.values).values
        okr = ~np.isnan(j)
        unk.update(set(df.id.values[~okr].tolist()))
        df, step, j = df[okr], step[okr], j[okr].astype(int)
        for k, dt in (("speed", np.float16), ("flow", np.float16), ("occ", np.float16), ("obs", np.uint8)):
            a = np.full((288, len(own)), np.nan if k != "obs" else 0, dt)
            a[step, j] = np.nan_to_num(df[k].values, nan=0).astype(dt) if k == "obs" else df[k].values.astype(dt)
            th = rd(k, day * 288, (day + 1) * 288, dt, cols=own)
            nb = int(((th != a) & ~((th != th) & (a != a))).sum()) if k != "obs" else int((th != a).sum())
            bad[k] = bad.get(k, 0) + nb
    print("raw vs saved arrays, district", d, bad, flush=True)
out["raw_vs_saved_cells_differing_30_district_days"] = bad
print("mainline ids in the raw files that are not in the station table:", sorted(unk))

# ---- (e) are the non-measuring values copies, and do measuring steps hold copies too?
res = {}
for day in (32, 37, 41):
    ob = rd("obs", day * 288, (day + 1) * 288, np.uint8, cols=cols)
    eq_all = np.ones(ob.shape, bool)
    for k in ("speed", "flow", "occ"):
        a = rd(k, day * 288, (day + 1) * 288, np.float16, cols=cols); b = rd(k, (day - 7) * 288, (day - 6) * 288, np.float16, cols=cols)
        eq_all &= (a == b)
    ob7 = rd("obs", (day - 7) * 288, (day - 6) * 288, np.uint8, cols=cols)
    fl = rd("flow", day * 288, (day + 1) * 288, np.float16, cols=cols)
    busy = fl >= 20                                            # leave out empty night steps (0 flow repeats by itself)
    for name, m in (("not measuring (obs < 50)", ob < 50), ("measuring (obs >= 50)", ob >= 50), ("obs 50-99", (ob >= 50) & (ob < 100)), ("obs = 100", ob == 100)):
        mm = m & busy & np.isfinite(fl.astype(np.float32))
        res.setdefault(name, [0, 0]); res[name][0] += int((eq_all & mm).sum()); res[name][1] += int(mm.sum())
for k, v in res.items():
    print(f"(e) steps with flow >= 20 whose speed, flow and occupancy all equal the same step 7 days earlier: {k}: {v[0]} of {v[1]} = {100 * v[0] / max(v[1], 1):.2f}%")
out["exact_copy_of_7_days_earlier"] = res
ob = rd("obs", I0, I1, np.uint8, cols=cols)
u, c = np.unique(ob, return_counts=True)
print("(e) % observed over the test span, six districts:", {int(a): round(100 * b / ob.size, 2) for a, b in zip(u, c) if b / ob.size > 0.002})
out["obs_hist"] = {int(a): int(b) for a, b in zip(u, c)}
wtext(W + ("/checks.json" if PART_A else "/checks_b.json"), json.dumps(out, indent=1))
