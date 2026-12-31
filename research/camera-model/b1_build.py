"""Stage B, step 1: the sequences (plan.md, 'Stage B'). No model, no score. Rerunnable; writes cache/bseq.parquet.

One row per sequence: seq, cons (B1 collector / B2 monitor), label (collision / twin / hard), k, t0, after and
before (lists of still keys), test_cam, span (train / test by the 14:00 cut), sun."""
import hashlib, json
import numpy as np, pandas as pd
from common import *

I = pd.read_parquet(CACHE + "/incidents.parquet")
C = cameras(); clat = np.array([c["lat"] for c in C]); clon = np.array([c["lon"] for c in C])
T_SEEN0 = I.seen.min()                      # start of the incident log
rows = []

# ---- B1: collector sequences
SQ = pd.read_parquet(CACHE + "/seq.parquet")
for seq, g in SQ.groupby("seq"):
    k = int(g.k.values[0]); t0 = float(g.t0.values[0]); kind = g.kind.values[0]
    d = metres(clat[k], clon[k], I.lat.values, I.lon.values)
    if kind == "data3":
        near = (d <= 2000) & (I.t.values >= t0 - 3600) & (I.t.values <= t0 + 1800)
        if near.any() or t0 > I.seen.max() - 1800: continue      # also: the log must run 30 minutes past the twin
    g = g.sort_values("fetched")
    rows.append({"seq": seq, "cons": "B1", "label": "collision" if kind == "data2" else "twin", "k": k, "t0": t0,
                 "after": g.key[g.role != "earlier"].tolist(), "before": g.key[g.role == "earlier"].tolist()})

# ---- B2: monitor sequences, from the stills that get features
cams = pd.read_csv(CACHE + "/cams.csv")
T = pd.read_csv(CACHE + "/todo.csv"); T = T[T.key.str.startswith("mon")]
T["k"] = T.key.str.split("/").str[1].astype(int)
D = pd.read_parquet(CACHE + "/stills.parquet", columns=["path", "k", "t", "cong"]).set_index("path")
T["cong"] = D.cong.reindex(T.key).values
by = {k: g.sort_values("t") for k, g in T.groupby("k")}


def window(k, t0):
    g = by.get(k)
    if g is None: return [], []
    t = g.t.values
    return g.key[(t >= t0) & (t <= t0 + 1500)].tolist(), g.key[(t >= t0 - 3600) & (t <= t0 - 900)].tolist()


P = pd.read_csv(CACHE + "/mon_collisions.csv")
for r in P.itertuples():
    a, b = window(r.k, r.t0)
    if a and b and r.t0 < T_FREEZE - 1200:
        rows.append({"seq": "B2/%s/%d" % (r.id, r.k), "cons": "B2", "label": "collision", "k": r.k, "t0": r.t0, "after": a, "before": b})
rng = np.random.default_rng(20261231)
night = pd.read_csv(CACHE + "/night_anchors.csv")
cand = [(int(k), float(t0)) for k, t0 in zip(night.k, night.t0)]
for c in cams.itertuples():                 # day: every 30 minutes, seeded offset per camera
    off = rng.integers(0, 1800)
    cand += [(c.k, float(t0)) for t0 in np.arange(DAY0 + 9 * 3600 + off, T_FREEZE - 1200, 1800)]
    g = by.get(c.k)                          # and every congested still, at most one per 30 minutes
    if g is not None:
        last = -1e18
        for t0 in g.t.values[(g.cong.values == 1)]:
            if t0 - last >= 1800 and t0 < T_FREEZE - 1200: cand.append((c.k, float(t0))); last = t0
seen = set()
for k, t0 in cand:
    c = C[k]; d = metres(c["lat"], c["lon"], I.lat.values, I.lon.values)
    if ((d <= 3000) & (np.abs(I.t.values - t0) <= 5400)).any() or t0 < T_SEEN0 + 5400: continue
    a, b = window(k, t0)
    if not a or not b: continue
    g = by[k]; hard = bool((g.cong.values[(g.t.values >= t0) & (g.t.values <= t0 + 900)] == 1).any())
    key = (k, int(t0 // 1800), hard)
    if key in seen: continue
    seen.add(key)
    rows.append({"seq": "B2/%s/%d/%d" % ("hard" if hard else "calm", k, int(t0)), "cons": "B2", "label": "hard" if hard else "twin",
                 "k": k, "t0": t0, "after": a, "before": b})
B = pd.DataFrame(rows)
B["test_cam"] = [int(is_test_cam(k)) for k in B.k]
B["span"] = np.where(B.t0 < T_CUT_B, "train", "test")
B["sun"] = sun_elevation(B.t0.values, clat[B.k.values], clon[B.k.values]).astype(np.float32)
B.to_parquet(CACHE + "/bseq.parquet", index=False)
print(B.groupby(["cons", "label", "span", "test_cam"]).size().unstack(["span", "test_cam"]).fillna(0).astype(int).to_string())
print("day (sun up) by label:", B.assign(day=B.sun > 0).groupby(["cons", "label", "day"]).size().to_dict())
