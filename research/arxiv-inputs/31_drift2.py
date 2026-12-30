"""Threshold drift, second transform: budget tracker matched to the traffic-state mix (arx.budget_tracker_state).
Uses the share of flagged steps and k that 30_drift.py found on each calibration span (drift.json), so the
comparison with the plain budget tracker is on the same calibration. Never reads December.   python 31_drift2.py"""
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
import arx
from lean import cols_nov, scratch, retry, drop

DISTS = [4, 7, 12]
HIST = 7
c26.SPANS.update({"calA": (7, 14), "mid": (14, 21), "hol": (21, 30)})
EXP = {"calA": ["mid", "hol"], "hol": ["mid", "calA"]}
N = len(stations())
evs = {sp: Ev(sp, DISTS) for sp in ("calA", "mid", "hol")}
J = json.load(open(os.path.join(HERE, "drift.json")))
# same column set as 30_drift.py (it also had the span 2-14 Nov in the union)
c26.SPANS["calA13"] = (1, 14)
cidx = np.unique(np.concatenate([e.cidx for e in evs.values()] + [Ev("calA13", DISTS).cidx]))
COLS = {sp: np.searchsorted(cidx, e.cidx) for sp, e in evs.items()}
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


def apply(X, sp, k):
    ev = evs[sp]
    i0, i1 = c26.span_idx(sp)
    x = np.ascontiguousarray(np.asarray(X[i0 - LEAD:i1])[:, COLS[sp]])
    r = retry(lambda: ev.evaluate(x, 0.0, k, detail=True))
    return {"share": r["share"], "fa_rate": r["fa_rate"], "alarms": r["alarms"], "n_coll": ev.nC}


OUT = {}
for det in ("R1", "GB17", "PF17"):
    Sc = scratch("Sc", obs.shape)
    for d in range(30):
        x = rd(f"sc_{det}", d * DAY, (d + 1) * DAY, np.float32, N)[:, cidx]
        x[~obs[d * DAY:(d + 1) * DAY]] = np.nan
        Sc[d * DAY:(d + 1) * DAY] = x
    for cal, targets in EXP.items():
        for lv in TARGETS:
            key = f"{det}|{cal}|budget_tracker|{lv}"
            if key not in J:
                continue
            share, k = J[key]["share_flagged"], J[key]["k"]
            t0 = time.process_time()
            B2, ths = retry(lambda: arx.budget_tracker_state(Sc, state, 0, share, HIST, out=scratch("B2", obs.shape)))
            cpu = time.process_time() - t0
            row = {"cal": apply(B2, cal, k), "share_flagged": share, "k": k, "us_per_station_step": 1e6 * cpu / Sc.size}
            for sp in targets:
                row[sp] = apply(B2, sp, k)
            OUT[f"{det}|{cal}|budget_tracker_state|{lv}"] = row
            drop(B2)
            del B2
            print(det, cal, lv, "cal", round(row["cal"]["fa_rate"] / TARGETS[lv], 2),
                  {sp: (round(row[sp]["fa_rate"] / TARGETS[lv], 2), round(100 * row[sp]["share"], 1)) for sp in targets}, flush=True)
    drop(Sc)
    del Sc
    with open(os.path.join(HERE, "drift2.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(OUT, f, indent=1)
print("done")
