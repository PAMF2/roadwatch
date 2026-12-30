"""Leak test (b) on the research code itself (read-only import): every array read by their input builder is
replaced by random values on all rows after a cut step (all stations, neighbours and usual profile included),
then their own load_block/build are run and the score at the cut step is compared with the saved score.
Nothing is written in the research folder."""
import os, sys, pickle, json
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["NUMBA_NUM_THREADS"] = "1"
sys.dont_write_bytecode = True
sys.path.insert(0, "../2026-crash-reports")
import numpy as np
import c26, f26
from aud import rd as myrd, RES

DIST, DAY = int(sys.argv[1]), int(sys.argv[2])
S = c26.stations()
own = np.nonzero(S.district.values == DIST)[0]
ext = f26.ext_of(own, S)
M = pickle.load(open(RES + "/work/" + json.load(open(RES + "/frozen2.json"))["new"]["model_file"], "rb"))
keep = np.array([n in set(M["inputs"]) for n in M["all_inputs"]])
saved = myrd("sc_NEW2", DAY * 288, (DAY + 1) * 288, np.float32, cols=own)
orig_rd = c26.rd
rng = np.random.default_rng(11)
CUT = [None]

def garbled(name, lo, hi, dtype=np.float16, n=None):
    a = orig_rd(name, lo, hi, dtype, n).copy()
    g = CUT[0] + 1                                         # first global row to destroy
    if hi > g:
        part = a[max(g - lo, 0):]
        if np.dtype(dtype) == np.uint8:
            part[:] = 100                                  # "measured"
        else:
            part[:] = rng.uniform(0.01, 90, part.shape).astype(dtype)
    return a

f26.rd = garbled
for cut in (70, 101, 150, 215, 287):
    CUT[0] = DAY * 288 + cut
    B, loc = f26.load_block(DAY * 288 - f26.HIST, (DAY + 1) * 288, ext, S)
    jj = np.nonzero(B.scorable[f26.HIST + cut][loc[own]])[0]
    X, names = f26.build(B, np.full(len(jj), f26.HIST + cut), loc[own][jj])
    assert names == M["all_inputs"]
    z = M["model"].decision_function(X[:, keep])
    sv = saved[cut, jj]
    # and every earlier step of the day, one sample of 4000 station-steps
    tt, ss = np.nonzero(B.scorable[f26.HIST:f26.HIST + cut + 1][:, loc[own]])
    pick = rng.choice(len(tt), min(4000, len(tt)), replace=False)
    X2, _ = f26.build(B, tt[pick] + f26.HIST, loc[own][ss[pick]])
    z2 = M["model"].decision_function(X2[:, keep])
    print(f"district {DIST} day {DAY} cut at step {cut}: {len(jj)} stations at the cut step, max |score - saved| = {np.nanmax(np.abs(z - sv)):.2e}, "
          f"saved missing {int(np.isnan(sv).sum())}; {len(pick)} earlier station-steps: max diff {np.nanmax(np.abs(z2 - saved[tt[pick], ss[pick]])):.2e}", flush=True)
# control: the test must be able to fail. Destroy from the cut step itself on (the scored step included).
CUT[0] = DAY * 288 + 150 - 1
B, loc = f26.load_block(DAY * 288 - f26.HIST, (DAY + 1) * 288, ext, S)
jj = np.nonzero(B.scorable[f26.HIST + 150][loc[own]])[0]
X, _ = f26.build(B, np.full(len(jj), f26.HIST + 150), loc[own][jj])
z = M["model"].decision_function(X[:, keep])
print("control (step 150 itself destroyed): max |score - saved| =", float(np.nanmax(np.abs(z - saved[150, jj]))), "-> the test can fail")
