"""T5c extended (plan.md section 11): do thresholds hold their false-alarm rate in another period of November?
  NX_DISTS=4,7,12 python 47_transfer.py R1 PF17
Detectors: the base's saved scores of detectors NOT fitted on 2026 (rows of November only are read).
Periods: 8-14 Nov, 15-21 Nov, 22-30 Nov. Thresholds (or the rate r) are set on one and applied to another."""
import os
import sys
import time

import numpy as np

import nx
import rm
from nx import BWORK, WORK, NT, DAY, LEAD, LEVELS, TARGETS, write_json
import c26

PERIODS = {"p2": (7, 14), "p3": (14, 21), "p4": (21, 30)}
c26.SPANS.update(PERIODS)
from ev26 import Ev

dists = nx.DISTS
S0 = c26.stations()
N = len(S0)
own = np.nonzero(S0.district.isin(dists).values)[0]
evs = {p: Ev(p, list(dists)) for p in PERIODS}
print({p: e.nC for p, e in evs.items()}, flush=True)
MODES = ("fixed", "RM7", "RM3", "SN7")
ncol = len(own)
PART = os.path.join(WORK, f"transfer_partial{nx.SUF}.json")     # finished (detector, mode) blocks; a rerun resumes
out = nx.read_json(PART) if os.path.exists(PART) else []
done = {(o["detector"], o["mode"]) for o in out}
for det in sys.argv[1:]:
    t0 = time.time()
    F_ = nx.RowFile(os.path.join(BWORK, f"sc_{det}.dat"), np.float32, (N,), NT)
    act = np.zeros(ncol, bool)
    parts = []
    for d in range(0, 30, 3):                                    # November rows only
        x = F_[d * DAY:(d + 3) * DAY, own]
        act |= np.isfinite(x).any(0)
        parts.append(x)
    pos = np.nonzero(act)[0]                                     # stations scored at least once in November
    S = np.concatenate([x[:, pos] for x in parts], 0)
    del parts, x
    print(det, "stations with a score", len(pos), "of", ncol, flush=True)
    RT = None
    for mode in MODES:
        H = 3 if mode == "RM3" else 7
        if (det, mode) in done and mode != "SN7":
            continue
        if mode == "SN7":
            if (det, mode) in done:
                continue
            rm.station_norm(S, 0, 7)                             # in place; the raw modes are done
            RT = rm.Rates(S, 0)
        elif mode != "fixed" and RT is None:
            RT = rm.Rates(S, 0)
        full = lambda ev: rm._sc(ev, S, 0, np.zeros(ev.i1 // DAY - (ev.i0 - LEAD) // DAY), (ev.i0 - LEAD) // DAY, LEAD, pos)
        chosen = {}
        for a in PERIODS:
            ev = evs[a]
            chosen[a] = Ev.choose(ev.curve(full(ev))) if mode == "fixed" else rm.choose_r(ev, S, RT, 0, H, pos, LEAD)
        for a in PERIODS:
            for b in PERIODS:
                if a == b:
                    continue
                ev = evs[b]
                for lv in LEVELS:
                    c = chosen[a][lv]
                    if c is None:
                        continue
                    if mode == "fixed":
                        e = ev.evaluate(full(ev), c["th"], c["k"])
                    else:
                        e, _ = rm.apply_r(ev, S, RT, 0, H, pos, LEAD, c["r"], c["k"])
                    out.append({"detector": det, "mode": mode, "set_on": a, "applied_to": b, "level": lv,
                                "ratio": e["fa_rate"] / TARGETS[lv], "share": e["share"], "set_share": c["val_share"],
                                "set_fa": c["val_fa_rate"]})
        write_json(PART, out)
        rr = np.array([o["ratio"] for o in out if o["detector"] == det and o["mode"] == mode])
        print(det, mode, "ratio obtained/target: mean |ln|", round(float(np.abs(np.log(rr)).mean()), 3), "min", round(float(rr.min()), 2),
              "max", round(float(rr.max()), 2), "within 1.5x", f"{int(((rr <= 1.5) & (rr >= 1 / 1.5)).sum())}/{len(rr)}",
              "s", round(time.time() - t0), flush=True)
    del S, RT
summ = {}
for mode in MODES:
    rr = np.array([o["ratio"] for o in out if o["mode"] == mode])
    sh = np.array([o["share"] for o in out if o["mode"] == mode])
    dec = np.array([o["ratio"] for o in out if o["mode"] == mode and o["set_on"] == "p4"])
    summ[mode] = {"cases": len(rr), "mean_abs_ln_ratio": float(np.abs(np.log(rr)).mean()), "min_ratio": float(rr.min()),
                  "max_ratio": float(rr.max()), "within_1.5x": int(((rr <= 1.5) & (rr >= 1 / 1.5)).sum()),
                  "over_1.5x": int((rr > 1.5).sum()), "under_0.67x": int((rr < 1 / 1.5).sum()), "mean_share": float(sh.mean())}
    by_lv = {lv: float(np.abs(np.log([o["ratio"] for o in out if o["mode"] == mode and o["level"] == lv])).mean()) for lv in LEVELS}
    summ[mode]["mean_abs_ln_ratio_by_level"] = by_lv
write_json(os.path.join(WORK, f"transfer{nx.SUF}.json"), {"districts": list(dists), "periods": PERIODS,
           "collisions": {p: e.nC for p, e in evs.items()}, "detectors": sys.argv[1:], "summary": summ, "cases": out})
for mode in MODES:
    print(mode, summ[mode])
