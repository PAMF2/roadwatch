"""Builds colab/dataset.zip for the GPU notebook: the stills of stages A and B as they are, index.parquet (one row
per still), sequences.parquet (stage B units), cameras.csv, README.txt. Rerunnable (overwrites).

  python colab/make_zip.py            everything up to now
  python colab/make_zip.py --tiny     a small subset (colab/tiny.zip) to test the notebook on CPU

THE ZIP HOLDS PRIVATE STILLS. It leaves this machine only if the owner uploads it."""
import io, os, sys, zipfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *

tiny = "--tiny" in sys.argv
D = pd.read_parquet(CACHE + "/stills.parquet")
T = pd.read_csv(CACHE + "/todo.csv")
A = pd.read_parquet(CACHE + "/aset.parquet")
B = pd.read_parquet(CACHE + "/bseq.parquet")
I = pd.read_parquet(CACHE + "/incidents.parquet")
cams = pd.read_csv(CACHE + "/cams.csv")
C = cameras()

# ---- monitor stills: the CPU set, plus every first still of a 5-minute step with a sensor value in the training
#      span (ordinary free-flow stills the CPU run had no time to embed), flagged extra = 1
D = D[D.t < T_FREEZE].sort_values(["k", "t"]).merge(A, on="path", how="left")
D["A_set"] = D.A_set.fillna(False).astype(bool)
cpu = D.path.isin(set(T.key)).values
extra = (~cpu) & (~D.duplicated(["k", "step"]).values) & np.isfinite(D.vmin.values) & (D.t < T_CUT_A).values
M = D[cpu | extra].copy(); M["extra"] = extra[cpu | extra].astype(int)
M["key"] = M.path; M["source"] = M.src
# incident labels per still: minutes since the nearest collision in view (-70..+30, else NaN); any incident within 3 km, 90 min
P = pd.read_csv(CACHE + "/mon_collisions.csv")
since = np.full(len(M), np.nan, np.float32); anyinc = np.zeros(len(M), bool)
mk, mt = M.k.values, M.t.values
for k in np.unique(mk):
    m = mk == k; c = C[int(k)]
    t0 = P.t0.values[P.k.values == k]
    if len(t0):
        dt_ = (mt[m][:, None] - t0[None, :]) / 60.0; j = np.abs(dt_).argmin(1); v = dt_[np.arange(m.sum()), j]
        since[m] = np.where((v >= -70) & (v <= 30), v, np.nan)
    d = metres(c["lat"], c["lon"], I.lat.values, I.lon.values); it = I.t.values[d <= 3000]
    if len(it): anyinc[m] = (np.abs(mt[m][:, None] - it[None, :]) <= 5400).any(1)
M["min_since_collision"] = since; M["incident_3km_90min"] = anyinc
cols = ["key", "k", "t", "source", "test_cam", "span_A", "span_B", "A_set", "extra", "vmin", "rel", "occmax", "nmeas", "cong", "sun",
        "min_since_collision", "incident_3km_90min"]
def spans(t):
    a = np.where(t < T_LIVE, "none", np.where(t < T_CUT_A, "train", "test"))
    b = np.where(t < T_CUT_B, "train", "test")
    return a, b
M["span_A"], M["span_B"] = spans(M.t.values)

# ---- collector stills
S = pd.read_parquet(CACHE + "/seq.parquet").drop_duplicates("key")
S2 = pd.DataFrame({"key": S.key, "k": S.k, "t": S.fetched.astype(np.int64), "source": S.kind, "test_cam": [int(is_test_cam(k)) for k in S.k],
                   "A_set": False, "extra": 0, "vmin": np.nan, "rel": np.nan, "occmax": np.nan, "nmeas": 0, "cong": np.nan,
                   "sun": sun_elevation(S.fetched.values, [C[k]["lat"] for k in S.k], [C[k]["lon"] for k in S.k]),
                   "min_since_collision": np.nan, "incident_3km_90min": False})
S2["span_A"] = "none"; S2["span_B"] = spans(S.t0.values)[1]
# ---- clips for the video encoder: up to 8 stills per sequence, oldest first. B1: all stored earlier stills of
#      the camera (Caltrans keeps 12), then now and the later ones; B2: the camera's last 8 stills up to 25 min after the anchor
E = []
for folder, idcol in (("data2", "incident"), ("data3", "event")):
    m = pd.read_json(CAMS + "/%s/meta.jsonl" % folder, lines=True)
    m = m[(m.role == "earlier") & m[idcol].notna()]
    E.append(pd.DataFrame({"seq": folder + "/" + m[idcol].astype(str) + "/" + m.camera.astype(int).astype(str), "key": folder + "/" + m.file,
                           "ago": m["updates ago"].astype(float), "k": m.camera.astype(int), "t": m.fetched.astype(np.int64), "source": folder}))
E = pd.concat(E); E = E[E.seq.isin(set(B.seq))].sort_values(["seq", "ago"], ascending=[True, False])
earlier = E.groupby("seq").key.apply(list).to_dict()
mon_by = {k: (g.t.values, g.key.values) for k, g in M.sort_values("t").groupby("k")}
clip = []
for r in B.itertuples():
    if r.cons == "B1": c = (earlier.get(r.seq, []) + list(r.after))[-8:]
    else:
        t, ks = mon_by.get(r.k, (np.zeros(0), np.zeros(0, object))); c = ks[t <= r.t0 + 1500][-8:].tolist()
    clip.append(c)
B = B.copy(); B["clip"] = clip
need_e = set(k for c, cons in zip(clip, B.cons) if cons == "B1" for k in c) - set(S2.key)
E = E[E.key.isin(need_e)].drop_duplicates("key")
S3 = pd.DataFrame({"key": E.key.values, "k": E.k.values, "t": E.t.values, "source": E.source.values, "test_cam": [int(is_test_cam(k)) for k in E.k],
                   "A_set": False, "extra": 0, "vmin": np.nan, "rel": np.nan, "occmax": np.nan, "nmeas": 0, "cong": np.nan, "sun": np.nan,
                   "min_since_collision": np.nan, "incident_3km_90min": False, "span_A": "none", "span_B": "none"})
X = pd.concat([M[cols], S2[cols], S3[cols]], ignore_index=True)
X["heldout_camera"] = X.pop("test_cam").astype(int)
X["path"] = "stills/" + X.key

if tiny:
    rng = np.random.default_rng(0)
    kc = set(rng.choice(X.k[X.cong == 1].unique(), 8, replace=False)) | set(rng.choice(X.k[X.A_set].unique(), 6, replace=False))
    B = pd.concat([B[(B.cons == c) & (B.label == l)].head(8) for c in ("B1", "B2") for l in ("collision", "twin", "hard")])
    need = set(k for r in B.itertuples() for k in list(r.after)[:2] + list(r.before)[:1] + list(r.clip)[-4:])
    Xa = X[X.k.isin(kc) & X.A_set].sort_values("cong", ascending=False); Xa = Xa.groupby("k").head(14)
    X = X[X.key.isin(need) | X.key.isin(set(Xa.key))]
    # a tiny set must still have every cell: mark some cameras held out and the last third of time as test
    lab = X[X.A_set]; cut = np.quantile(lab.t, 0.67); X = X.copy()
    X.loc[X.A_set, "span_A"] = np.where(X.t[X.A_set] < cut, "train", "test")
    hk = set(list(sorted(kc))[::3]); X["heldout_camera"] = X.k.isin(hk).astype(int)
    B = B.copy(); B["test_cam"] = B.k.isin(hk).astype(int) | (np.arange(len(B)) % 3 == 0).astype(int)
    B["span"] = np.where(np.arange(len(B)) % 2 == 0, "train", "test")

B = B.rename(columns={"test_cam": "heldout_camera"})
out = HERE + "/colab/" + ("tiny.zip" if tiny else "dataset.zip")
n = 0; size = 0
with zipfile.ZipFile(out + ".part", "w", zipfile.ZIP_STORED) as z:
    t_start = __import__("time").time()
    for key in X.key:
        p = CAMS + "/" + key
        try: body = open(p, "rb").read()
        except OSError: continue
        z.writestr(zipfile.ZipInfo("stills/" + key, (2026, 12, 30, 0, 0, 0)), body); n += 1; size += len(body)
        if n % 3000 == 0: print("  zipped", n, "of", len(X), "seconds", round(__import__("time").time() - t_start), flush=True)
    def put(name, df):
        b = io.BytesIO(); df.to_parquet(b, index=False); z.writestr(name, b.getvalue())
    put("index.parquet", X); put("sequences.parquet", B)
    z.writestr("cameras.csv", cams.drop(columns=["name"]).to_csv(index=False, lineterminator="\n"))
    z.writestr("constants.json", json.dumps({"T_LIVE": T_LIVE, "T_CUT_A": T_CUT_A, "T_CUT_B": T_CUT_B, "T_FREEZE": T_FREEZE, "DAY0": DAY0,
                                              "built_unix": __import__("time").time(), "tiny": tiny}))
    z.writestr("README.txt", open(HERE + "/colab/README.txt", encoding="utf-8").read())
os.replace(out + ".part", out)
print(out, "stills", n, "of", len(X), "| MB", round(os.path.getsize(out) / 1e6, 1), "| stage A stills", int(X.A_set.sum()), "+ extra", int(X.extra.sum()),
      "| sequences", len(B), "| test-span stage A stills so far", int(((X.span_A == "test") & X.A_set).sum()))
