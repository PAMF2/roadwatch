"""Stage A, step 1: pair every monitor still with the measuring mainline stations within 1 km on the camera's route.
Rerunnable: reads whatever live sensor files and stills exist now. Writes cache/cams.csv, cache/sensor_30.npz,
cache/stills.parquet. No model, no score."""
import datetime as dt, glob, gzip, io, json, os, sys
import numpy as np, pandas as pd
from common import *

os.makedirs(CACHE, exist_ok=True)
S = pd.read_csv(RW + "/model/stations.csv")
N = len(S); col = {int(s): i for i, s in enumerate(S.id.values)}

# ---- live sensor files of 30 December -> [288, N]
speed = np.full((288, N), np.nan, np.float32); occ = speed.copy(); flow = speed.copy(); obs = np.zeros((288, N), np.uint8)
have = np.zeros(288, bool)
for p in sorted(glob.glob(LIVE + "/D*_20261230*.gz")):
    try: txt = gzip.open(p, "rt", encoding="utf-8", errors="replace").read()
    except Exception: continue
    head, _, body = txt.partition("\n")
    try: ts = dt.datetime.strptime(head.strip(), "%m/%d/%Y %H:%M:%S")
    except ValueError: continue
    if ts.date() != dt.date(2026, 12, 30): continue
    s = (ts.hour * 60 + ts.minute) // 5
    d = pd.read_csv(io.StringIO(body), header=None, usecols=[0, 1, 2, 3, 10], names=["id", "flow", "occ", "speed", "obs"])
    j = np.array([col.get(int(i), -1) for i in d.id.values]); ok = j >= 0
    speed[s, j[ok]] = d.speed.values[ok]; occ[s, j[ok]] = d.occ.values[ok]; flow[s, j[ok]] = d.flow.values[ok]
    obs[s, j[ok]] = np.clip(np.nan_to_num(d.obs.values[ok]), 0, 100).astype(np.uint8); have[s] = True
usual = np.load(RW + "/data/profile/usual_20261230.npz")["speed"].astype(np.float32)
steps = np.nonzero(have)[0]
print("sensor steps", len(steps), "first", steps.min(), "last", steps.max(), flush=True)
meas = (obs >= 50) & np.isfinite(speed)
share = meas[have].mean(0)                       # share of today's steps on which the station measured
np.savez_compressed(CACHE + "/sensor_30.npz", speed=speed.astype(np.float16), occ=occ.astype(np.float16),
                    flow=flow.astype(np.float16), obs=obs, usual=usual.astype(np.float16), have=have)
print("stations", N, "measuring at least half of today's steps", int((share >= 0.5).sum()), "never", int((share == 0).sum()))

# ---- cameras
C = cameras()
mon = {int(k): "mon" for k in json.load(open(CAMS + "/mon/cameras.json"))}
mon.update({int(k): "mon2" for k in json.load(open(CAMS + "/mon2/cameras.json"))})
rows = []; near = {}
for k, src in sorted(mon.items()):
    c = C[k]
    d = metres(c["lat"], c["lon"], S.lat.values, S.lon.values)
    for radius, name in ((1000, "st1"), (3000, "st3")):
        near[(k, name)] = np.nonzero((d <= radius) & (S.fwy.values == c["route"]))[0]
    i1 = near[(k, "st1")]
    rows.append({**{x: c[x] for x in ("k", "district", "route", "dir", "lat", "lon", "name", "upd")}, "src": src,
                 "test_cam": int(is_test_cam(k)), "n_st1": len(i1), "n_meas1": int((share[i1] >= 0.5).sum()),
                 "n_est1": int((share[i1] < 0.5).sum()), "n_meas3": int((share[near[(k, "st3")]] >= 0.5).sum()),
                 "dirs1": "".join(sorted(set(S.dir.values[i1][share[i1] >= 0.5])))})
cams = pd.DataFrame(rows); cams.to_csv(CACHE + "/cams.csv", index=False, lineterminator="\n")
print("monitored cameras", len(cams), "| with a measuring station within 1 km on the route", int((cams.n_meas1 > 0).sum()),
      "| held-out cameras", int(cams.test_cam.sum()), "of which with a measuring station", int(((cams.n_meas1 > 0) & (cams.test_cam == 1)).sum()))

# ---- per camera and step: sensor summary over measuring stations within 1 km on the route
def summary(idx):
    """[288] arrays over the stations idx: lowest speed, lowest speed/usual, highest occupancy, count measuring;
    and the same lowest speed per direction."""
    if len(idx) == 0:
        z = np.full(288, np.nan, np.float32); return z, z, z, np.zeros(288, np.int16), {}
    m = meas[:, idx]; v = np.where(m, speed[:, idx], np.nan); r = v / np.maximum(usual[:, idx], 1.0)
    o = np.where(m, occ[:, idx], np.nan)
    import warnings; warnings.simplefilter("ignore", RuntimeWarning)
    per = {}
    for dd in sorted(set(S.dir.values[idx])):
        per[dd] = np.nanmin(v[:, S.dir.values[idx] == dd], 1)
    return np.nanmin(v, 1), np.nanmin(r, 1), np.nanmax(o, 1), m.sum(1).astype(np.int16), per

stills = []
for k, src in sorted(mon.items()):
    folder = "%s/%s/%d" % (CAMS, src, k)
    if not os.path.isdir(folder): continue
    ts = np.array(sorted(int(f[:-4]) for f in os.listdir(folder) if f.endswith(".jpg")), np.int64)
    if len(ts) == 0: continue
    vmin, rel, omax, nm, per = summary(near[(k, "st1")])
    st = ((ts - DAY0) // 300).astype(np.int64)
    inday = (st >= 0) & (st < 288); sc = np.clip(st, 0, 287)
    okk = inday & have[sc]
    g = lambda a: np.where(okk, a[sc], np.nan).astype(np.float32)
    dirs = sorted(per)
    d = {"k": k, "t": ts, "step": st, "vmin": g(vmin), "rel": g(rel), "occmax": g(omax), "nmeas": np.where(okk, nm[sc], 0),
         "vA": g(per[dirs[0]]) if len(dirs) > 0 else np.nan, "vB": g(per[dirs[1]]) if len(dirs) > 1 else np.nan,
         "dirA": dirs[0] if len(dirs) > 0 else "", "dirB": dirs[1] if len(dirs) > 1 else ""}
    stills.append(pd.DataFrame(d))
D = pd.concat(stills, ignore_index=True)
info = cams.set_index("k")
D["src"] = info.src.reindex(D.k).values; D["test_cam"] = info.test_cam.reindex(D.k).values
D["sun"] = sun_elevation(D.t.values, info.lat.reindex(D.k).values, info.lon.reindex(D.k).values).astype(np.float32)
D["path"] = D.src + "/" + D.k.astype(str) + "/" + D.t.astype(str) + ".jpg"
# labels (plan.md): congested, free, in between = unclear (NaN)
lab = np.full(len(D), np.nan, np.float32)
lab[((D.vmin < 35) | (D.rel < 0.6)).values] = 1
lab[((D.vmin >= 50) & (D.rel >= 0.8)).values] = 0
lab[~np.isfinite(D.vmin.values)] = np.nan
D["cong"] = lab
D["span"] = np.where(D.t < T_LIVE, "before", np.where(D.t < T_CUT_A, "train", np.where(D.t < T_FREEZE, "test", "after")))
D.to_parquet(CACHE + "/stills.parquet", index=False)
L = D[np.isfinite(D.vmin)]
print("stills", len(D), "| with a sensor value", len(L), "on", L.k.nunique(), "cameras | congested", int((L.cong == 1).sum()),
      "free", int((L.cong == 0).sum()), "unclear", int(L.cong.isna().sum()))
L = L.assign(hour=(L.t - DAY0) // 3600)
print(L.groupby(["span", "hour"]).agg(stills=("t", "size"), cams=("k", "nunique"), congested=("cong", lambda x: int((x == 1).sum())),
                                      cams_congested=("k", lambda x: L.loc[x.index][L.loc[x.index].cong == 1].k.nunique())).to_string())
