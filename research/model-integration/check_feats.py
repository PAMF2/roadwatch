"""The product's roadwatch/features_xt.py against the research code (common.features, common.chain of
../2024-dispatch-log) on real 2026 rows; writes the saved case of the product test (tests/fixtures/xt/case.npz).

  python check_feats.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "pylib"))
sys.path.insert(0, "../..")
sys.path.insert(0, "../2026-crash-reports")
sys.path.insert(0, "../2024-dispatch-log")
import numpy as np

import common as R                      # the research code
import score_xt as sx
from roadwatch import features_xt as fx

S = sx.S
assert fx.names() == R.feature_names(True) and len(fx.names()) == 127
# neighbours: the product's copy against the research function, whole table
nb, du, dd = sx.neighbours()
ref = R.chain(S.fwy.values, S["dir"].values, S.abs_pm.values, S.good.values == 1)
assert all((nb[k] == ref[k]).all() for k in ref), "chain differs"
print("chain equal on", len(S), "stations; with upstream", int((nb["up1"] >= 0).sum()), "downstream", int((nb["dn1"] >= 0).sum()))

# inputs: Wednesday 9 Dec 2026 (day 38), 07:00-09:00, every station of the table, 20,000 random scorable rows
day, a, b = 38, 84, 108
V, O, Q, P, ok, H = sx.day_inputs(day)
lo, hi = H + a - (fx.HIST - 1), H + b
g = np.arange(day * 288 + a, day * 288 + b)
tod, dow = g % 288, ((g // 288) + 6) % 7
tt, jj = np.nonzero(ok[a:b])
pick = np.random.default_rng(0).choice(len(tt), 20000, replace=False)
tt, jj = tt[pick], jj[pick]
args = (V[lo:hi], O[lo:hi], Q[lo:hi])
mine = fx.build(*args, [p[lo:hi] for p in P], nb, du, dd, tod, dow, (tt, jj))
theirs = R.features(*args, tuple(p[lo:hi] for p in P), ref, du, dd, tod, dow, (tt, jj))
assert mine.shape == theirs.shape == (20000, 127)
assert np.array_equal(mine, theirs, equal_nan=True), "inputs differ"
print("inputs equal on 20,000 rows x 127; finite share", round(float(np.isfinite(mine).mean()), 3))

# saved case for the product test: one corridor (route 101 N of district 5 and its neighbours), the same 2 hours
own = np.nonzero((S.district.values == 5) & (S.fwy.values == 101))[0]
e = set(own.tolist())
for k in fx.NEIGHBOURS:
    e |= set(nb[k][own][nb[k][own] >= 0].tolist())
ext = np.array(sorted(e))
loc = np.full(len(S), -1)
loc[ext] = np.arange(len(ext))
nbl = {k: np.where(nb[k][ext] >= 0, loc[np.maximum(nb[k][ext], 0)], -1) for k in fx.NEIGHBOURS}
t2, j2 = np.nonzero(ok[a:b][:, own])
Vs, Os, Qs = (x[:, ext] for x in args)
Ps = tuple(p[lo:hi][:, ext] for p in P)
exp = R.features(Vs, Os, Qs, Ps, nbl, du[ext], dd[ext], tod, dow, (t2, loc[own][j2]))
import xgboost as xgb
bst = xgb.Booster()
bst.load_model(os.path.join(sx.PROD, sx.MODELS["XT"]))
z = bst.inplace_predict(exp, predict_type="margin")
out = "../../tests/fixtures/xt"
os.makedirs(out, exist_ok=True)
np.savez_compressed(os.path.join(out, "case.npz"), V=Vs.astype(np.float16), O=Os.astype(np.float16), Q=Qs.astype(np.float16),
                    PV=Ps[0].astype(np.float16), PO=Ps[1].astype(np.float16), PQ=Ps[2].astype(np.float16),
                    **{"nb_" + k: v for k, v in nbl.items()}, dist_up=du[ext], dist_dn=dd[ext], tod=tod, dow=dow,
                    ti=t2, si=loc[own][j2], X=exp, score=z.astype(np.float32),
                    fwy=S.fwy.values[ext], dir=np.array(S["dir"].values[ext].tolist(), dtype="U1"), abs_pm=S.abs_pm.values[ext],
                    good=S.good.values[ext] == 1, ids=S.id.values[ext])
print("fixture rows", len(t2), "stations", len(ext), "bytes", os.path.getsize(os.path.join(out, "case.npz")))
