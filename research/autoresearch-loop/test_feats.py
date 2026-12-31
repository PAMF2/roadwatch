"""Local check: the device inputs of ar_runner.blk_base equal common.features of the base work (same rows)."""
import os
import sys

os.environ.setdefault("AR_SMOKE", "1")
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "pylib"))
sys.path.insert(0, HERE)
sys.path.insert(0, "../2024-dispatch-log")
import numpy as np
import torch
import common
import ar_runner as R

g0 = R.A.g("2024-10-23")
nt = 40
a = g0 - (R.HIST - 1)
blk = [np.asarray(R.A.mm(k)[a:g0 + nt], np.float32) for k in ("V", "O", "Q", "PV", "PO", "PQ")]
tod, dow = np.arange(g0, g0 + nt) % 288, (R.A.epoch.dayofweek + np.arange(g0, g0 + nt) // 288) % 7
rng = np.random.default_rng(0)
ti, si = rng.integers(0, nt, 5000), rng.integers(0, R.N, 5000)
ref = common.features(blk[0], blk[1], blk[2], tuple(blk[3:]), R.NBR, R.DIST_UP, R.DIST_DN, tod, dow, (ti, si))
got = R.blk_base(R.STA, torch.from_numpy(ti + g0).to(R.DEV), torch.from_numpy(si).to(R.DEV)).cpu().numpy()
names = common.feature_names(True)
assert ref.shape == got.shape == (5000, len(names)), (ref.shape, got.shape, len(names))
bad = []
for j, n in enumerate(names):
    x, y = ref[:, j], got[:, j]
    same_nan = (np.isnan(x) == np.isnan(y)).all()
    ok = np.isfinite(x) & np.isfinite(y)
    err = float(np.max(np.abs(x[ok] - y[ok]) / (1.0 + np.abs(x[ok])))) if ok.any() else 0.0
    inf_ok = (np.isinf(x) == np.isinf(y)).all()
    if not same_nan or err > 2e-3 or not inf_ok:
        bad.append((n, same_nan, err, inf_ok))
print("columns", len(names), "finite share", round(float(np.isfinite(ref).mean()), 3), "bad", bad)
assert not bad
print("FEATURES EQUAL")
