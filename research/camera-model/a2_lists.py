"""Which stills get features (plan.md, 'Stills used'). Rerunnable; no model, no score.
Writes cache/incidents.parquet, cache/night_anchors.csv (once), cache/seq.parquet, cache/todo.csv."""
import json, os, sys
import numpy as np, pandas as pd
from common import *

T_DAY = DAY0 + 8 * 3600            # 08:00 Pacific: start of the twin collector, start of the dense set
D = pd.read_parquet(CACHE + "/stills.parquet")
cams = pd.read_csv(CACHE + "/cams.csv")
D = D[D.t < T_FREEZE]

# ---- incidents with route
place = {}
for l in open(CAMS + "/data2/places.jsonl", encoding="utf-8"):
    try: r = json.loads(l); place[r["incident"]] = r["place"]
    except Exception: pass
rows = []; seen = set()
for l in open(CAMS + "/data2/incidents.jsonl", encoding="utf-8"):
    try: r = json.loads(l)
    except Exception: continue
    if r["incident"] in seen or not r.get("logged"): continue
    seen.add(r["incident"])
    p = place.get(r["incident"]); m = ROUTE.search(p or "")
    rows.append({"id": r["incident"], "type": r["type"], "collision": bool(COLLISION.search(r["type"] or "")),
                 "t": pacific_unix(r["logged"]), "seen": r["first seen"], "lat": r["lat"], "lon": r["lon"],
                 "has_place": p is not None, "route": int(m.group(1)) if m else -1,
                 "dir": (m.group(2) or "").upper() if m else ""})
I = pd.DataFrame(rows); I.to_parquet(CACHE + "/incidents.parquet", index=False)
print("incidents", len(I), "collisions", int(I.collision.sum()), "with a stored place", int(I.has_place.sum()), flush=True)

# ---- collisions in view of a monitored camera: within 1 km and on the camera's route
#      (no stored place: within 500 m, the old collector's rule)
pairs = []
col = I[I.collision]
for c in cams.itertuples():
    d = metres(c.lat, c.lon, col.lat.values, col.lon.values)
    ok = ((d <= 1000) & (col.route.values == c.route)) | ((d <= 500) & ~col.has_place.values)
    for j in np.nonzero(ok)[0]:
        pairs.append({"k": c.k, "id": col.id.values[j], "t0": float(col.t.values[j]), "dist": float(d[j]),
                      "by_route": bool(col.has_place.values[j]), "inc_dir": col.dir.values[j]})
P = pd.DataFrame(pairs); P.to_csv(CACHE + "/mon_collisions.csv", index=False, lineterminator="\n")
print("camera-collision pairs on monitored cameras", len(P), "collisions", P.id.nunique(), "cameras", P.k.nunique(),
      "| logged before 08:00", int((P.t0 < T_DAY).sum()), flush=True)

# ---- calm anchors of the night before (fixed once, seeded): no incident of any type within 3 km, 90 min either side
NA = CACHE + "/night_anchors.csv"
if not os.path.exists(NA):
    rng = np.random.default_rng(20261230); cand = []
    first = D.groupby("k").t.min()
    for c in cams.itertuples():
        if c.k not in first.index: continue
        d = metres(c.lat, c.lon, I.lat.values, I.lon.values); it = I.t.values[d <= 3000]
        for t0 in np.arange(max(first[c.k] + 4200, I.seen.min() + 5400), T_DAY - 1800, 1800) + rng.integers(0, 1800):
            if len(it) == 0 or np.abs(it - t0).min() > 5400: cand.append((c.k, float(t0)))
    want = 2 * int((P.t0 < T_DAY).sum())
    pick = rng.choice(len(cand), min(want, len(cand)), replace=False)
    pd.DataFrame([cand[i] for i in sorted(pick)], columns=["k", "t0"]).to_csv(NA, index=False, lineterminator="\n")
NAd = pd.read_csv(NA)

# ---- monitor stills: slot rules
D = D.sort_values(["k", "t"]); D["slot10"] = (D.t - DAY0) // 600
first10 = ~D.duplicated(["k", "slot10"]); first5 = ~D.duplicated(["k", "step"])
has = np.isfinite(D.vmin.values)
day = (D.t >= T_DAY).values
r1 = day & first10.values
r2 = day & first5.values & has & ((D.t >= T_CUT_A).values | (D.cong != 0).values)
r3 = np.zeros(len(D), bool)
win = pd.concat([P[P.t0 < T_DAY + 4200][["k", "t0"]], NAd])
tt = D.t.values; kk = D.k.values
for k, g in win.groupby("k"):
    m = kk == k
    if not m.any(): continue
    inwin = np.zeros(m.sum(), bool)
    for t0 in g.t0.values: inwin |= (tt[m] >= t0 - 4200) & (tt[m] <= t0 + 1800)
    r3[m] = inwin
r3 &= first10.values & ~day
D["A_set"] = (r1 | r2) & has
todo = [pd.DataFrame({"key": D.path[r1 | r2 | r3], "t": D.t[r1 | r2 | r3], "resnet": D.A_set[r1 | r2 | r3].astype(int),
                      "prio": np.where((r1 | r2)[r1 | r2 | r3], 0, 1)})]

# ---- collector sequences (collisions of data2, quiet twins of data3), fair period = since the first twin
def sequences(folder, idcol, keep):
    M = pd.read_json(CAMS + "/%s/meta.jsonl" % folder, lines=True)
    M = M[M.role.isin(["now", "after", "earlier"]) & M[idcol].notna()]
    out = []
    for (ev, k), g in M.groupby([idcol, "camera"]):
        if not keep(ev): continue
        now = g[g.role == "now"]
        if len(now) == 0: continue
        t0 = float(now.fetched.values[0])
        if t0 >= T_FREEZE - 1200: continue
        e = g[g.role == "earlier"].copy()
        if len(e):
            e["age"] = e["updates ago"].astype(float) * pd.to_numeric(e["update minutes"], errors="coerce").fillna(15)
            e = e.assign(pref=np.where((e.age >= 20) & (e.age <= 70), 0, 1) * 1000 + (e.age - 40).abs()).sort_values("pref").head(2)
        for r in pd.concat([now, g[g.role == "after"], e]).itertuples():
            out.append({"seq": "%s/%s/%d" % (folder, ev, k), "kind": folder, "k": int(k), "t0": t0, "role": r.role,
                        "key": "%s/%s" % (folder, r.file), "fetched": float(r.fetched),
                        "age": float(getattr(r, "age", np.nan)) if r.role == "earlier" else np.nan})
    return pd.DataFrame(out)
import hashlib
T1 = sequences("data3", "event", lambda ev: int(hashlib.md5(str(ev).encode()).hexdigest(), 16) % 100 < 60)
t_first = T1.t0.min()
T2 = sequences("data2", "incident", lambda ev: True)
logged = I.set_index("id").t
T2["logged"] = logged.reindex(T2.seq.str.split("/").str[1]).values
SQ = pd.concat([T2[T2.t0 >= t_first], T1], ignore_index=True)
SQ.to_parquet(CACHE + "/seq.parquet", index=False)
print("collector sequences since the first twin: collisions", SQ[SQ.kind == "data2"].seq.nunique(), "twins", SQ[SQ.kind == "data3"].seq.nunique(),
      "stills", len(SQ), flush=True)
todo.append(pd.DataFrame({"key": SQ.key, "t": SQ.fetched, "resnet": 0, "prio": 1}))
T = pd.concat(todo, ignore_index=True).drop_duplicates("key").sort_values(["prio", "t"])
T.to_csv(CACHE + "/todo.csv", index=False, lineterminator="\n")
D[["path", "A_set"]].to_parquet(CACHE + "/aset.parquet", index=False)
print("stills to embed", len(T), "| stage A set", int(D.A_set.sum()), "| night windows", int(r3.sum()), "| by priority", T.prio.value_counts().to_dict())
