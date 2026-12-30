"""Scores of every detector for one span, written to work/score_<name>_<span>.f16 (float16, NaN = not scored).

  python 04_score.py val [part n_parts]
  python 04_score.py test [part n_parts]     refuses unless frozen.json exists (the sealed month)

Detectors: GB, GBnf (model raw scores), R1 (1 - speed / usual), R2 (speed 10 min ago - speed now),
CA1 CA2 CA3 (the three quantities of the California algorithm: occupancy sensor - downstream; the same over the
sensor's occupancy; relative fall of the downstream occupancy over 10 minutes)."""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pylib"))
from common import ROOT, WORK, SPANS, HIST, COR_HIST, block, clock, feature_names, features, mm, sensors
from evalx import load_score

MODELS = ("GB", "GBnf")
RULES = ("R1", "R2", "CA1", "CA2", "CA3")
THREADS = int(os.environ.get("XT_THREADS", "4"))


def rules(V, O, PV, nb):
    """Rule quantities for the last nt steps. Arrays as in common.features."""
    L = V.shape[0]

    def lag(A, k):
        return A[HIST - 1 - k:L - k]

    dn = nb["dn1"]
    Od = O[:, np.maximum(dn, 0)]
    Od[:, dn < 0] = np.nan
    with np.errstate(invalid="ignore", divide="ignore"):
        r1 = 1.0 - lag(V, 0) / lag(PV, 0) if PV is not None else None
        r2 = lag(V, 2) - lag(V, 0)
        ca1 = lag(O, 0) - lag(Od, 0)
        ca2 = ca1 / np.maximum(lag(O, 0), 1e-3)
        ca3 = (lag(Od, 2) - lag(Od, 0)) / np.maximum(lag(Od, 2), 1e-3)
    return r1, r2, ca1, ca2, ca3


def main(span, part=0, parts=1, models=MODELS, do_rules=True):
    import lightgbm as lgb
    if span == "test" and not os.path.exists(os.path.join(ROOT, "frozen.json")):
        raise SystemExit("the sealed month is scored only after frozen.json exists")
    g0, g1 = SPANS[span]
    T = g1 - g0
    s = sensors()
    N = len(s)
    nb = {k: s[k].values for k in ("up1", "dn1", "up2", "dn2")}
    arrs = [mm(k) for k in ("V", "O", "Q", "PV", "PO", "PQ")]
    gb = {m: lgb.Booster(model_file=os.path.join(WORK, f"model_{m}.txt")) for m in models}
    nfeat = {m: gb[m].num_feature() for m in models}
    out = {m: load_score(m, span, "w+") for m in list(models) + (list(RULES) if do_rules else [])}
    cor = any(k > len(feature_names(True)) for k in nfeat.values())      # a corridor model needs 90 minutes
    hist = COR_HIST if cor else HIST
    # second-stage variants (plan addition 2): score only the steps that the frozen GB puts above a fixed cut
    cand = os.environ.get("XT_CAND")
    GBs = load_score("GB", span) if cand else None
    B = 36
    a0, a1 = T * part // parts, T * (part + 1) // parts
    a0 -= a0 % B
    a1 = T if part == parts - 1 else a1 - a1 % B
    t0 = time.time()
    def one_block(a, b):
        V, O, Q, PV, PO, PQ = block(g0 + a, g0 + b, arrs, hist)
        tod, dow = clock(np.arange(g0 + a, g0 + b))
        if cand:
            with np.errstate(invalid="ignore"):
                ti, si = np.nonzero(np.asarray(GBs[a:b], np.float32) >= float(cand))
        else:
            ti, si = np.nonzero(np.isfinite(V[hist - 1:]))
        if models and len(ti):
            zs = {m: np.full((b - a, N), np.nan, np.float32) for m in models}
            for i in range(0, len(ti), 60000):                      # row batches keep the matrix small
                tj, sj = ti[i:i + 60000], si[i:i + 60000]
                X = features(V, O, Q, (PV, PO, PQ), nb, s.dist_up.values, s.dist_dn.values, tod, dow, (tj, sj),
                             hist=hist, corridor=cor)
                for m in models:
                    zs[m][tj, sj] = gb[m].predict(X[:, :nfeat[m]], raw_score=True, num_threads=THREADS)
                del X
            for m in models:
                out[m][a:b] = zs[m]
        elif models:
            for m in models:
                out[m][a:b] = np.nan
        if do_rules:
            for name, z in zip(RULES, rules(V[hist - HIST:], O[hist - HIST:], PV[hist - HIST:], nb)):
                out[name][a:b] = z

    tag = "_".join([span, str(part), str(parts)] + list(models))
    prog = os.path.join(WORK, f"prog_{tag}.txt")
    start = a0
    if os.path.exists(prog):                       # resume after a crash (the machine is short of memory)
        start = max(a0, int(open(prog).read().strip() or a0))
    if os.environ.get("XT_START"):
        start = max(a0, int(os.environ["XT_START"]))
    for a in range(start, a1, B):
        b = min(a + B, a1)
        for attempt in range(60):
            try:
                one_block(a, b)
                break
            except MemoryError:
                print("memory short at step", a, "- waiting", flush=True)
                time.sleep(20)
        else:
            raise SystemExit("no memory")
        for m in out.values():
            m.flush()
        with open(prog, "w") as fh:
            fh.write(str(b))
        if (a - a0) % (B * 40) == 0:
            print(span, part, "step", a, "of", a1, round(time.time() - t0), "s", flush=True)
    for m in out.values():
        m.flush()
    print("done", span, part, round(time.time() - t0), "s")


def run_all(span, models=",".join(MODELS), rules_too=True, parts=2):
    """Two processes of two threads each (4 threads in all). Files are created first to avoid a race."""
    import subprocess
    if span == "test" and not os.path.exists(os.path.join(ROOT, "frozen.json")):
        raise SystemExit("the sealed month is scored only after frozen.json exists")
    for m in [x for x in models.split(",") if x] + (list(RULES) if rules_too else []):
        A = load_score(m, span, "w+")
        del A
    env = dict(os.environ, XT_THREADS="2", OMP_NUM_THREADS="2")
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), span, str(p), str(parts), models] +
                           ([] if rules_too else ["norules"]), env=env) for p in range(parts)]
    if any(p.wait() for p in ps):
        raise SystemExit("scoring failed")


if __name__ == "__main__":
    span = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == "all":
        run_all(span, sys.argv[3] if len(sys.argv) > 3 else ",".join(MODELS), len(sys.argv) <= 4)
        sys.exit(0)
    part = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    parts = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    models = tuple(sys.argv[4].split(",")) if len(sys.argv) > 4 else MODELS
    main(span, part, parts, tuple(m for m in models if m), do_rules=len(sys.argv) <= 5)
