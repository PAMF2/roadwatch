"""The searcher of the loop: a Thompson-sampling bandit over idea families (plan.md section 5).

Reads the AR_RESULT lines of every inbox/batch_K.txt, takes reward = M minus the bar's M of the same batch (points;
an experiment that failed or ran over budget counts as -0.5), keeps a Gaussian posterior per family (prior mean
0.3, prior sd 1.0, noise sd = the measured noise floor) and draws the slots of the next batch.

Usage: python bandit.py <slots> [noise_floor_points] [new families never tried, comma separated]
Prints the arm table (markdown) and the allocation; the journal keeps a copy.
"""
import glob
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PRIOR_MEAN, PRIOR_SD, FAIL = 0.3, 1.0, -0.5
# not attempts to improve: points of the learning curve below the bar's own training size, and controls of others
NOT_ARMS = {"e03_days10", "e04_days20", "e28_net_corridor", "e41_cnn13_40d"}


def read_results():
    rows = {}
    for p in sorted(glob.glob(os.path.join(HERE, "inbox", "batch_*.txt"))):
        for line in open(p, encoding="utf-8", errors="replace"):
            m = re.search(r"AR_RESULT (\{.*\})", line)
            if not m:
                continue
            try:
                j = json.loads(m.group(1))
            except json.JSONDecodeError:
                continue
            rows[(j["b"], j["exp"])] = j                      # a later copy of the same line replaces the earlier
    return list(rows.values())


def arms(rows, noise):
    fam = {}
    bar_eq = {j["b"]: j.get("Meq") for j in rows if j["exp"] == "e01_bar"}
    for j in rows:
        if j["family"] == "control" or j["exp"] in NOT_ARMS or j.get("status") == "error":
            continue                                          # a run that never started (memory, a bug) says nothing of the idea
        r = j.get("dM") if j.get("status") == "ok" and j.get("dM") is not None else FAIL
        if j.get("status") == "ok" and j.get("Meq") is not None and bar_eq.get(j["b"]) is not None:
            r = min(r, j["Meq"] - bar_eq[j["b"]])             # from batch 3: the gain must hold at equal false-alarm rate
        fam.setdefault(j["family"], []).append((j["b"], j["exp"], float(r)))
    out = {}
    for f, xs in fam.items():
        r = np.array([x[2] for x in xs])
        prec = 1 / PRIOR_SD ** 2 + len(r) / noise ** 2
        mean = (PRIOR_MEAN / PRIOR_SD ** 2 + r.sum() / noise ** 2) / prec
        out[f] = {"n": len(r), "mean_reward": float(r.mean()), "best": float(r.max()), "post_mean": float(mean),
                  "post_sd": float(prec ** -0.5), "runs": xs}
    return out


def allocate(A, slots, new, seed):
    rng = np.random.default_rng(seed)
    names = list(A) + [f for f in new if f not in A]
    mu = np.array([A[f]["post_mean"] if f in A else PRIOR_MEAN for f in names])
    sd = np.array([A[f]["post_sd"] if f in A else PRIOR_SD for f in names])
    got = {f: 0 for f in names}
    for f in new:                                            # forced exploration: one slot for each new family
        if f not in A and slots > 0:
            got[f] += 1
            slots -= 1
    for _ in range(slots):
        got[names[int(np.argmax(rng.normal(mu, sd)))]] += 1
    return got


if __name__ == "__main__":
    slots = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    noise = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    new = [x for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else []) if x]
    rows = read_results()
    A = arms(rows, noise)
    last = max([j["b"] for j in rows], default=0)
    got = allocate(A, slots, new, seed=100 + last)
    print(f"Bandit after batch {last}: {len(rows)} results, noise sd {noise} points, {slots} slots to draw")
    print("| family | runs | mean reward | best | posterior mean | posterior sd | slots next batch |")
    print("|---|---|---|---|---|---|---|")
    for f in sorted(got, key=lambda f: -(A[f]["post_mean"] if f in A else PRIOR_MEAN)):
        a = A.get(f)
        if a:
            print(f"| {f} | {a['n']} | {a['mean_reward']:+.2f} | {a['best']:+.2f} | {a['post_mean']:+.2f} | {a['post_sd']:.2f} | {got[f]} |")
        else:
            print(f"| {f} | 0 | - | - | {PRIOR_MEAN:+.2f} | {PRIOR_SD:.2f} | {got[f]} (new) |")
