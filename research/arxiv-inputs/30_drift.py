"""Threshold drift test (plan.md, T). Thresholds chosen on a calibration span by the base's rule (Ev.curve /
Ev.choose), applied unchanged to other spans of November; false-alarm rate obtained / target and share detected.
Detectors: R1, GB17, PF17 (not fitted on November). Transforms (label-free, causal): none, state-conditional rank
(arx.state_rank), budget tracker (arx.budget_tracker). Never reads December.   python 30_drift.py"""
import json, os, sys, time
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(k, "2")
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "../2026-crash-reports")
import numpy as np
import c26
from c26 import LEAD, TARGETS, DAY, OBS_MIN, rd, stations
from ev26 import Ev
from m17 import load_scores
import arx
from lean import cols_nov, scratch, retry, drop

DISTS = [4, 7, 12]
NOV = 30 * DAY
HIST = 7
# spans in days from 1 Nov, end exclusive. The transforms need 7 earlier days, so calibration A starts on 8 Nov.
c26.SPANS.update({"calA": (7, 14), "calA13": (1, 14), "mid": (14, 21), "hol": (21, 30)})
EXPERIMENTS = [("A: thresholds from 8-14 Nov", "calA", ["mid", "hol"]),
               ("A13: thresholds from 2-14 Nov (untransformed scores only)", "calA13", ["mid", "hol"]),
               ("B: thresholds from 22-30 Nov (Thanksgiving week), applied backwards", "hol", ["mid", "calA"])]
S = stations()
N = len(S)
evs = {sp: Ev(sp, DISTS) for sp in ("calA", "calA13", "mid", "hol")}
# the base's Ev keeps the stations that measure at least once in its span; work on the union of the four spans
cidx = np.unique(np.concatenate([e.cidx for e in evs.values()]))
COLS = {sp: np.searchsorted(cidx, e.cidx) for sp, e in evs.items()}
print({sp: e.nC for sp, e in evs.items()}, flush=True)

# traffic state from occupancy; critical occupancy from 1-7 Nov traffic only (before every scored day)
obs = cols_nov("obs", cidx, np.uint8, N) >= OBS_MIN
occ = cols_nov("occ", cidx, np.float16, N)
occ[~obs] = np.nan
flow = cols_nov("flow", cidx, np.float16, N, 0, 7).astype(np.float32)
flow[~obs[:7 * DAY]] = np.nan
oc = arx.critical_occupancy(occ[:7 * DAY].astype(np.float32), flow)
del flow
state = np.empty(occ.shape, np.int8)
for d in range(30):
    state[d * DAY:(d + 1) * DAY] = arx.traffic_state(occ[d * DAY:(d + 1) * DAY].astype(np.float32), oc)
del occ
print("state shares free/dense/congested", [round(float((state == s).mean() / max((state >= 0).mean(), 1e-9)), 3) for s in (0, 1, 2)], flush=True)


def cut(Sc, sp):
    i0, i1 = c26.span_idx(sp)
    return np.ascontiguousarray(np.asarray(Sc[i0 - LEAD:i1])[:, COLS[sp]])


def apply(Sc, sp, th, k):
    ev = evs[sp]
    r = retry(lambda: ev.evaluate(cut(Sc, sp), th, k, detail=True))
    return {"share": r["share"], "fa_rate": r["fa_rate"], "alarms": r["alarms"], "n_coll": ev.nC}


OUT = {}
for det in ("R1", "GB17", "PF17"):
    Sc = scratch("Sc", obs.shape)
    for d in range(30):
        x = rd(f"sc_{det}", d * DAY, (d + 1) * DAY, np.float32, N)[:, cidx]
        x[~obs[d * DAY:(d + 1) * DAY]] = np.nan
        Sc[d * DAY:(d + 1) * DAY] = x
    t0 = time.process_time()
    SR = retry(lambda: arx.state_rank(Sc, state, 0, HIST, out=scratch("SR", obs.shape)))
    t_sr = time.process_time() - t0
    for title, cal, targets in EXPERIMENTS:
        variants = {"none": Sc} if cal == "calA13" else {"none": Sc, "state_rank": SR}
        for vn, X in variants.items():
            ch = retry(lambda: Ev.choose(evs[cal].curve(cut(X, cal))))
            for lv, c in ch.items():
                if c is None:
                    continue
                row = {"cal": apply(X, cal, c["th"], c["k"]), "th": c["th"], "k": c["k"]}
                for sp in targets:
                    row[sp] = apply(X, sp, c["th"], c["k"])
                OUT[f"{det}|{cal}|{vn}|{lv}"] = row
                if vn == "none" and cal != "calA13":
                    # budget tracker: the share of flagged steps at this threshold on the calibration span
                    i0, i1 = c26.span_idx(cal)
                    x = Sc[i0:i1]
                    share = float((x[np.isfinite(x)] >= c["th"]).mean())
                    t0 = time.process_time()
                    BT, ths = retry(lambda: arx.budget_tracker(Sc, 0, share, HIST, out=scratch("BT", obs.shape)))
                    t_bt = time.process_time() - t0
                    row = {"cal": apply(BT, cal, 0.0, c["k"]), "share_flagged": share, "k": c["k"],
                           "day_thresholds": [None if not np.isfinite(v) else float(v) for v in ths]}
                    for sp in targets:
                        row[sp] = apply(BT, sp, 0.0, c["k"])
                    OUT[f"{det}|{cal}|budget_tracker|{lv}"] = row
                    drop(BT)
                    del BT
            print(det, cal, vn, {lv: {sp: (round(OUT[f"{det}|{cal}|{vn}|{lv}"][sp]["fa_rate"] / TARGETS[lv], 2)) for sp in targets} for lv in ch if ch[lv]}, flush=True)
        if cal != "calA13":
            print(det, cal, "budget_tracker", {lv: {sp: round(OUT[f"{det}|{cal}|budget_tracker|{lv}"][sp]["fa_rate"] / TARGETS[lv], 2) for sp in targets} for lv in TARGETS if f"{det}|{cal}|budget_tracker|{lv}" in OUT}, flush=True)
    OUT[f"{det}|cpu"] = {"state_rank_us_per_station_step": 1e6 * t_sr / Sc.size, "budget_tracker_us_per_station_step": 1e6 * t_bt / Sc.size}
    del variants, X
    drop(Sc)
    drop(SR)
    del Sc, SR
    with open(os.path.join(HERE, "drift.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(OUT, f, indent=1)
print("done")
