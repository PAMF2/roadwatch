"""Reverse use (plan.md): where a station only estimates (% observed under 50), is the camera's 'congested' closer
to the truth than the station's own estimated value? Truth = the measuring stations within 1 km on the same route.
Run after a6_test.py (reads results/pred_A.parquet). Writes results/test_reverse.json."""
import json
import numpy as np, pandas as pd, torch
from common import *
from lib import *

import sys
PP = "dry_" if "--dry" in sys.argv else ""
P = pd.read_parquet(HERE + "/results/%spred_A.parquet" % PP)
z = np.load(CACHE + "/sensor_30.npz"); speed = z["speed"].astype(np.float32); obs = z["obs"]; usual = z["usual"].astype(np.float32)
S = pd.read_csv(RW + "/model/stations.csv"); cams = pd.read_csv(CACHE + "/cams.csv").set_index("k")
B = torch.load(HERE + "/model/stageA_A.pt", weights_only=False)
est_v = np.full(len(P), np.nan, np.float32); est_r = est_v.copy(); n_est = np.zeros(len(P), int)
for k, idx in P.groupby("k").indices.items():
    c = cams.loc[k]; d = metres(c.lat, c.lon, S.lat.values, S.lon.values); st = np.nonzero((d <= 1000) & (S.fwy.values == c.route))[0]
    if len(st) == 0: continue
    s = P.step.values[idx].astype(int)
    e = (obs[s][:, st] < 50) & np.isfinite(speed[s][:, st])                 # estimated value present
    v = np.where(e, speed[s][:, st], np.nan); r = v / np.maximum(usual[s][:, st], 1.0)
    import warnings; warnings.simplefilter("ignore", RuntimeWarning)
    est_v[idx] = np.nanmin(v, 1); est_r[idx] = np.nanmin(r, 1); n_est[idx] = e.sum(1)
P["est_v"], P["est_r"], P["n_est"] = est_v, est_r, n_est
P["est_cong"] = ((P.est_v < 35) | (P.est_r < 0.6)).astype(float)
res = {"cameras_with_only_estimated_stations_within_1km": int(((cams.n_meas1 == 0) & (cams.n_est1 > 0)).sum()),
       "cameras_with_no_station_within_1km": int((cams.n_st1 == 0).sum()), "rows": []}
y = P.cong.values
for name, m in (("held-out cameras, test span", (P.test_cam == 1) & ~P.train_span), ("training cameras, test span", (P.test_cam == 0) & ~P.train_span),
                ("held-out cameras, training span", (P.test_cam == 1) & P.train_span)):
    mm = m.values & np.isfinite(y) & np.isfinite(P.est_v.values) & np.isfinite(P.logit.values)
    if mm.sum() < 20: continue
    yy = y[mm] == 1; kk = P.k.values[mm]
    ca = boot_auc(yy, P.logit.values[mm], kk, 1000); ea = boot_auc(yy, -P.est_v.values[mm], kk, 1000)
    ug, gi = np.unique(kk, return_inverse=True); idx = [np.nonzero(gi == j)[0] for j in range(len(ug))]; rng = np.random.default_rng(0); dd = []
    for _ in range(1000):
        pick = np.concatenate([idx[j] for j in rng.integers(0, len(ug), len(ug))])
        v = auc(yy[pick], P.logit.values[mm][pick]) - auc(yy[pick], -P.est_v.values[mm][pick])
        if v == v: dd.append(v)
    r = {"cell": name, "stills": int(mm.sum()), "congested_by_measuring_stations": int(yy.sum()), "cameras": int(len(ug)),
         "auc_camera": ca, "auc_estimated_station": ea, "camera_minus_estimate_95": [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))] if len(dd) > 500 else None}
    for nm, fl in (("camera_strict", P.logit.values[mm] >= B["thr"]["recall50"]), ("camera_loose", P.logit.values[mm] >= B["thr"]["recall80"]), ("estimated_station_rule", P.est_cong.values[mm] == 1)):
        r[nm] = {"flagged": int(fl.sum()), "precision": float(yy[fl].mean()) if fl.any() else None, "recall": float(fl[yy].mean()) if yy.any() else None,
                 "agreement": float((fl == yy).mean())}
    res["rows"].append(r)
json.dump(res, open(HERE + "/results/%s_reverse.json" % ("dry" if PP else "test"), "w", newline="\n"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
