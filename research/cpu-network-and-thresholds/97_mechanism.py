"""Why did the rolling thresholds (RM-7) not hold in December? Measured, label-free: the alarm rate the frozen rule
actually produced on the days it was applied to, against the rate r it aims at (which is the rate on the 7 days
before). Uses only the saved score series of the frozen model.   NX_DISTS=4,7,12 python 97_mechanism.py"""
import os

import numpy as np

import nx
import rm
from nx import ROOT, WORK, DAY, LEVELS, read_json, write_json
from c26 import QUIET
from ev26 import onsets_nb

F = read_json(os.path.join(ROOT, "frozen.json"))
DAY0 = F["series_day0"]
out = {}
for key, src in (("final", "final"), ("gb_same_method", "gb")):
    e = F["final"] if key == "final" else F["comparators"][key]
    H = int(e["method"][2:])
    out[key] = {}
    for span, fn, (a, b) in (("validation 22-30 Nov", "frozen_val_series.npz", (21, 30)), ("test 1-14 Dec", "test_series.npz", (30, 44))):
        x = np.load(os.path.join(WORK, fn))[src]
        RT = rm.Rates(x, DAY0, grid=e["grid"])
        sd = RT.sd[a - DAY0:b - DAY0].sum()
        out[key][span] = {}
        for lv in LEVELS:
            r, k = e["levels"][lv]["r"], e["levels"][lv]["k"]
            th = RT.thresholds(r, k, H, a - 1, b)                       # one lead-in day so that runs carry over
            S = rm.shifted(x, DAY0, th, a - 1, (a - 1) * DAY, b * DAY)
            on = onsets_nb(rm.flags(S, 0.0, k), QUIET)[DAY:]
            out[key][span][lv] = {"r_aimed": r, "alarms": int(on.sum()), "scored_station_days": float(sd),
                                  "rate_obtained": float(on.sum() / sd), "obtained_over_aimed": float(on.sum() / sd / r),
                                  "threshold_first_day": float(th[1]), "threshold_last_day": float(th[-1])}
        del x, RT
    print(key, {s: {lv: round(v[lv]["obtained_over_aimed"], 2) for lv in LEVELS} for s, v in out[key].items()}, flush=True)
write_json(os.path.join(WORK, "mechanism.json"), out)
