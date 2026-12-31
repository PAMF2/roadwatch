"""H11, live day only (descriptive): live alarms against the planned lane closures of closures.json."""
import json
import os

import numpy as np
import pandas as pd

import hl

RW = "../../data"
cl = json.load(open(os.path.join(RW, "closures.json"), encoding="utf-8"))["closures"]
rows = []
for c in cl.values():
    try:
        rows.append((int(c["route"]), c["begin"][0], c["begin"][1], c["end"][0], c["end"][1], pd.Timestamp(c["start"]), pd.Timestamp(c["end_time"]),
                     str(c.get("lanes_closed")), c.get("type"), c.get("facility")))
    except Exception:
        pass
K = pd.DataFrame(rows, columns=["route", "la0", "lo0", "la1", "lo1", "t0", "t1", "lanes", "type", "facility"])
K = K[K.t0.notna() & K.t1.notna() & np.isfinite(K.la0) & np.isfinite(K.la1)].reset_index(drop=True)
A = pd.DataFrame([json.loads(x) for x in open(os.path.join(RW, "alarms.jsonl"), encoding="utf-8")])
A["t"] = pd.to_datetime(A.alarm_time)
A = A.drop_duplicates(["station", "alarm_time", "level"])
S = pd.read_csv("../2026-crash-reports/work/stations.csv")
S = S[(S.good == 1) & np.isfinite(S.lat)]


def seg_dist(la, lo, k):
    """Distance (m) of points to the straight segment begin-end of closure row k (flat approximation)."""
    kx = 111320.0 * np.cos(np.radians(k.la0))
    px, py = (lo - k.lo0) * kx, (la - k.la0) * 110540.0
    ex, ey = (k.lo1 - k.lo0) * kx, (k.la1 - k.la0) * 110540.0
    L2 = ex * ex + ey * ey
    u = np.clip((px * ex + py * ey) / L2, 0, 1) if L2 > 0 else 0.0
    return np.hypot(px - u * ex, py - u * ey)


def near(la, lo, route, t):
    """True where an active closure of the same route lies within 3 km (t: one timestamp or an array)."""
    out = np.zeros(len(la), bool)
    t = np.broadcast_to(np.asarray(t, "datetime64[ns]"), len(la))
    for k in K.itertuples():
        m = (route == k.route) & (t >= np.datetime64(k.t0)) & (t <= np.datetime64(k.t1))
        if m.any():
            out[m] |= seg_dist(la[m], lo[m], k) <= 3000.0
    return out


res = {"closures": int(len(K)), "closures_active_in_alarm_span": int(((K.t0 <= A.t.max()) & (K.t1 >= A.t.min())).sum()),
       "alarm_span": [str(A.t.min()), str(A.t.max())], "levels": {}}
hours = pd.date_range(A.t.min().floor("h"), A.t.max().ceil("h"), freq="h")
sh = {h: float(near(S.lat.values, S.lon.values, S.fwy.values, np.datetime64(h)).mean()) for h in hours}
for name, sel in (("all levels", A.level.notna()), ("weekly or stronger", ~A.level.isin(["day"]))):
    a = A[sel]
    nr = near(a.lat.values, a.lon.values, a.route.values, a.t.values)
    exp = float(np.mean([sh[t.floor("h")] for t in a.t]))
    res["levels"][name] = {"alarms": int(len(a)), "near_active_closure": int(nr.sum()), "share": float(nr.mean()),
                           "share_of_stations_near_a_closure_at_the_same_hours": exp, "ratio": float(nr.mean() / exp) if exp > 0 else None}
print(json.dumps(res, indent=1))
hl.wj(os.path.join(hl.ROOT, "live_closures.json"), res)
