"""Sealed test, 1-14 Dec 2026 (plan.md sections 4 and 11). Runs the scoring ONCE; a second run only rebuilds the
tables from the saved series.   NX_DISTS=4,7,12 python 90_test.py"""
import os
import time

import numpy as np

import nx
import final
import rm
from nx import BWORK, WORK, ROOT, LEAD, LEVELS, DAY, Data, span_idx, get_ev, write_json, read_json

fp = os.path.join(ROOT, "frozen.json")
if not os.path.exists(fp):
    raise SystemExit("no frozen.json: the test stays sealed")
F = read_json(fp)
dists = tuple(F["districts"])
assert dists == nx.DISTS, "run with NX_DISTS equal to the frozen districts"
have = np.load(os.path.join(BWORK, "have.npy"))
prof = np.load(os.path.join(BWORK, "profile_done.npy"))
from c26 import DISTRICTS
for d in dists:
    di = DISTRICTS.index(d)
    if not (have[di, 29:44].all() and prof[di, 29:44].all()):
        raise SystemExit(f"district {d}: December days or profiles are not complete in the base arrays")
sp = os.path.join(WORK, "test_series.npz")
op = os.path.join(ROOT, "test_opened.json")
D = Data(dists)
m = F["model"]
if not os.path.exists(sp):
    # A run that dies (this machine runs out of memory at times) before the series are saved has produced no
    # number: it may be started again. test_opened.json keeps the time of the first start and counts the starts.
    o = read_json(op) if os.path.exists(op) else {"opened_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
                                                  "frozen_utc": F["frozen_utc"], "starts": 0}
    o["starts"] += 1
    write_json(op, o)
    D.fill(30, 44)
    ser = final.series(D, m["net"], m["net_tag"], m["gb_file"], 44)
    ser["final"] = final.stack(ser["net"], ser["gb"], m["w"], m["norm"])
    np.savez_compressed(sp, **ser)
ser = dict(np.load(sp))
pos = ser["pos"]
from ev26 import Ev, op_summary
ev = get_ev("test", dists)
DAY0 = F["series_day0"]
tv = slice((30 - DAY0) * DAY - LEAD, None)
KEEP = ("n", "detected", "share", "ci_day", "ci_station", "ci", "base_weeks", "diff_weeks", "diff_weeks_ci", "base_uniform",
        "median_delay", "fa_rate", "fa_ci", "alarms", "detecting_alarms", "false", "strict_fa_rate", "k")
src = {"final": "final", "gb_base_thresholds": "gb", "gb_same_method": "gb", "net_same_method": "net", "final_fixed": "final",
       "r1_fixed": "r1"}
R, det = {}, {}
for key, s in src.items():
    e = F["final"] if key == "final" else F["comparators"][key]
    x = ser[s]
    R[key] = {"method": e["method"]}
    if e["method"] != "fixed":
        H, sn = int(e["method"][2:]), e["method"].startswith("SN")
        S = rm.station_norm(x.copy(), DAY0, H) if sn else x
        RT = rm.Rates(S, DAY0, grid=e["grid"])                  # the detector's own alarms on the frozen grid; no labels
    for lv in LEVELS:
        L = e["levels"][lv]
        if e["method"] == "fixed":
            r = ev.evaluate(final.full(ev, x[tv], pos), L["th"], L["k"], detail=True)
            th = None
        else:
            r, th = rm.apply_r(ev, S, RT, DAY0, H, pos, LEAD, L["r"], L["k"], detail=True)
        o = op_summary(ev, r)
        det[key, lv] = r["det"].astype(float)
        R[key][lv] = {k: o[k] for k in KEEP}
        R[key][lv].update({"val_share": L["val_share"], "val_fa_rate": L["val_fa_rate"], "target": nx.TARGETS[lv],
                           "fa_over_target": o["fa_rate"] / nx.TARGETS[lv],
                           "per_day_fa_rate": (r["per_day_false"] / np.maximum(r["per_day_clear"], 1e-9)),
                           "th_by_day": th, "setting": {k: L[k] for k in ("th", "r", "k") if k in L}})
    print(key, e["method"], {lv: (round(100 * R[key][lv]["share"], 1), round(R[key][lv]["fa_rate"], 3)) for lv in LEVELS}, flush=True)
for s in ("final", "gb", "net", "r1"):                          # curves with fixed thresholds, for the figure only
    ev.curve(final.full(ev, ser[s][tv], pos)).to_csv(os.path.join(WORK, f"testcurve_{s}.csv"), index=False, lineterminator="\n")
P = {}
for key in src:
    if key == "final":
        continue
    P[key] = {}
    for lv in LEVELS:
        m_, cd, cs, cw = ev.boot(det["final", lv] - det[key, lv])
        P[key][lv] = {"diff": m_, "ci_day": cd, "ci_station": cs, "ci": cw}
np.savez(os.path.join(WORK, "test_det.npz"), **{f"{k}_{lv}": v for (k, lv), v in det.items()})
write_json(os.path.join(ROOT, "results.json"), {
    "districts": list(dists), "collisions_in_range": ev.nC, "collisions_near": ev.n_near, "days": ev.days,
    "clear_measuring_station_days": float(ev.clear_days), "detectors": R, "paired_final_minus": P,
    "opened": read_json(op), "frozen_utc": F["frozen_utc"], "model": m})
print("paired final - comparator:", {k: {lv: (round(100 * v[lv]["diff"], 1), [round(100 * c, 1) for c in v[lv]["ci"]])
                                          for lv in LEVELS} for k, v in P.items()})
