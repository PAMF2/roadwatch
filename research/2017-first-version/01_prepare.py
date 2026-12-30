"""Speeds -> grid array, usual profile (train span only), sensors with neighbours, slim collision table."""
import os
import re

import numpy as np
import pandas as pd

from common import DATA, WORK, T0, NT, WEEK, ROUTES, span_idx, write_json

# ---- speeds on the full wall-clock grid
s = pd.read_csv(os.path.join(DATA, "PEMS-BAY.csv"), index_col=0, parse_dates=True)
grid = pd.date_range(T0, periods=NT, freq="5min")
s = s.reindex(grid)
V = s.values.astype(np.float32)
V[V <= 0] = np.nan
np.save(os.path.join(WORK, "speed.npy"), V)

# ---- sensors, in the column order of the speed file, with up/downstream neighbours
m = pd.read_csv(os.path.join(DATA, "PEMS-BAY-META.csv"))
m = m.set_index(m.sensor_id.astype(str)).loc[[str(c) for c in s.columns]].reset_index(drop=True)
m = m[["sensor_id", "Fwy", "Dir", "Abs_PM", "Latitude", "Longitude", "Lanes", "Type"]].copy()
for k in ("dn1", "up1", "dn2", "up2"):
    m[k] = -1
for (_, d), g in m.groupby(["Fwy", "Dir"]):
    o = g.sort_values("Abs_PM").index.values
    if d in ("S", "W"):                       # travel towards smaller postmile
        o = o[::-1]
    for j, i in enumerate(o):                 # o is in order of travel: later = downstream
        if j + 1 < len(o): m.loc[i, "dn1"] = o[j + 1]
        if j + 2 < len(o): m.loc[i, "dn2"] = o[j + 2]
        if j >= 1: m.loc[i, "up1"] = o[j - 1]
        if j >= 2: m.loc[i, "up2"] = o[j - 2]
m.to_csv(os.path.join(WORK, "sensors.csv"), index=False, lineterminator="\n")

# ---- usual speed per sensor and time-of-week slot, train span only, pooled over slot +-2 steps
i0, i1 = span_idx("train")
X = V[i0:i1]
nw = int(np.ceil(X.shape[0] / WEEK))
pad = np.full((nw * WEEK, X.shape[1]), np.nan, np.float32)
pad[:X.shape[0]] = X
stack = []
for k in (-2, -1, 0, 1, 2):
    r = np.roll(pad, k, axis=0)
    if k > 0: r[:k] = np.nan
    if k < 0: r[k:] = np.nan
    stack.append(r.reshape(nw, WEEK, -1))
stack = np.concatenate(stack, 0)              # [5*nw, WEEK, N]; slot = step % WEEK, step 0 = Sun 1 Jan 00:00
q25, med, q75 = np.nanpercentile(stack, [25, 50, 75], axis=0)
np.save(os.path.join(WORK, "usual.npy"), med.astype(np.float32))
np.save(os.path.join(WORK, "spread.npy"), np.maximum((q75 - q25) / 1.349, 1.0).astype(np.float32))

# ---- collisions: only time, place, route, direction, counts. No names, plates or narrative are read.
h = pd.read_csv(os.path.join(DATA, "crashes_2017.csv"), nrows=0)
want = {"Crash Date Time": "t", "Latitude": "lat", "Longitude": "lon", "PrimaryRoad": "road", "IsFreeway": "fwy_flag",
        "NumberInjured": "injured", "NumberKilled": "killed", "Collision Type Description": "ctype"}
use = [c for c in h.columns if c.strip() in want]
d = pd.read_csv(os.path.join(DATA, "crashes_2017.csv"), usecols=use, dtype=str)
d = d.rename(columns={c: want[c.strip()] for c in use})
d["t"] = pd.to_datetime(d.t, format="%m/%d/%Y %I:%M:%S %p")
d["lat"] = pd.to_numeric(d.lat, errors="coerce")
d["lon"] = -pd.to_numeric(d.lon, errors="coerce").abs()
n_all = len(d)
d = d[(d.t >= T0) & (d.t < pd.Timestamp("2017-07-01"))]
n_h1 = len(d)
mg = 0.05                                      # about 5 km
box = (d.lat.between(m.Latitude.min() - mg, m.Latitude.max() + mg) &
       d.lon.between(m.Longitude.min() - mg * 1.26, m.Longitude.max() + mg * 1.26))
d = d[box].copy()

road = d.road.fillna("").str.upper()
rt = "|".join(str(r) for r in ROUTES)
pat = re.compile(r"(?:\bI|\bUS|\bSR|\bRT|\bRTE|\bROUTE|\bHWY|\bHIGHWAY|\bINTERSTATE|\bSTATE\s+ROUTE|\bCA)"
                 r"[\s\-\.]*0*(" + rt + r")\b(.*)")
dpat = re.compile(r"\b([NSEW])\s*[/\.]?\s*B\b|\b(NORTH|SOUTH|EAST|WEST)\s*BOUND")


def parse(x):
    mm = pat.search(x)
    if not mm:
        return (0, "")
    dm = dpat.search(mm.group(2))
    return (int(mm.group(1)), (dm.group(1) or dm.group(2)[0]) if dm else "")


pr = road.map(parse)
d["route"] = pr.map(lambda x: x[0])
d["dir"] = pr.map(lambda x: x[1])
d["tmin"] = ((d.t - T0) / pd.Timedelta(minutes=1)).round().astype(int)
d["fwy_flag"] = (d.fwy_flag == "True").astype(int)
d["injured"] = pd.to_numeric(d.injured, errors="coerce").fillna(0).astype(int)
d["killed"] = pd.to_numeric(d.killed, errors="coerce").fillna(0).astype(int)
d = d.sort_values("tmin").reset_index(drop=True)
d[["tmin", "lat", "lon", "route", "dir", "fwy_flag", "injured", "killed", "ctype"]].to_csv(
    os.path.join(WORK, "collisions.csv"), index=False, lineterminator="\n")
for f in ("buffer.npy", "labels.npy", "rl_reward.npz"):
    if os.path.exists(os.path.join(WORK, f)):
        os.remove(os.path.join(WORK, f))
info = {"rows_2017_statewide": n_all, "rows_jan_jun": n_h1, "rows_in_box_with_coordinates": len(d),
        "rows_on_sensor_routes": int((d.route > 0).sum()), "of_which_direction_known": int((d["dir"] != "").sum()),
        "freeway_flag_but_route_not_read": int(((d.route == 0) & (d.fwy_flag == 1)).sum()),
        "route_read_but_no_freeway_flag": int(((d.route > 0) & (d.fwy_flag == 0)).sum()),
        "speed_missing_share": float(np.isnan(V).mean())}
write_json(os.path.join(WORK, "prepare_info.json"), info)
print(info)
