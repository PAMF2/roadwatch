"""Stage B test (plan.md): the frozen confirmer on test-span sequences, once.

  python b3_test.py --dry   code check on TRAINING sequences only (in-sample, not a result) -> results/dry_B.json
  python b3_test.py         the test; refuses before the freeze + 15 min and when frozen.json does not match

Writes results/test_B.json and results/pred_B.parquet."""
import hashlib, json, os, pickle, sys, time
import numpy as np, pandas as pd
from common import *
from lib import *
from stagea import *
from stageb import *

dry = "--dry" in sys.argv
os.makedirs(HERE + "/results", exist_ok=True)
sha = {f: hashlib.sha256(open(HERE + "/model/" + f, "rb").read()).hexdigest() for f in ("stageA_B.pt", "stageB.pkl")}
if not dry:
    fz = json.load(open(HERE + "/frozen.json"))
    assert all(fz[f] == sha[f] for f in sha), "model files differ from frozen.json"
    assert time.time() >= T_FREEZE + 900, "wait 15 minutes after the freeze (the last twins need the log that long)"
_S = pd.read_parquet(CACHE + "/bseq.parquet"); _S = _S[(_S.span == "train") & (_S.test_cam == 0)] if dry else _S[_S.span == "test"]
MA = ModelA("B"); FD = Feats("dino", keys=set(k for a, b in zip(_S.after, _S.before) for k in list(a) + list(b))); F = FD   # only the stills scored here (memory)
M = pickle.load(open(HERE + "/model/stageB.pkl", "rb"))
S = pd.read_parquet(CACHE + "/bseq.parquet")
S = S[(S.span == "train") & (S.test_cam == 0)] if dry else S[S.span == "test"]
S = S.reset_index(drop=True); n_all = S.groupby(["cons", "label", "test_cam"]).size()
keep, X, E, H = Seqs(F, FD, MA).build(S, crossfit_before=T_CUT_B if dry else None)
if M.get("rep") == "hid": E = H
S = S.iloc[keep].reset_index(drop=True)
y = (S.label == "collision").values; cons = S.cons.values; k = S.k.values
S["score"] = apply_B(M["model"], X, E); S["shuffled"] = apply_B(M["shuffled"], X, E)
h = ((S.t0.values - DAY0) / 3600.0) % 24
S["time_only"] = apply_lr(M["time_only"], np.stack([np.sin(h / 24 * 2 * np.pi), np.cos(h / 24 * 2 * np.pi), S.sun.values, (cons == "B1").astype(float)], 1))
S["camera_only"] = [M["cam_share"].get((c, int(kk)), M["cons_share"].get(c, 0.0)) for c, kk in zip(cons, k)]
S["congested_only"] = X[:, 0]; S["worse_only"] = X[:, 10]
for j, nm in enumerate(NAMES): S["x_" + nm] = X[:, j]
NB = 200 if dry else 1000; rows = []
names = ["score", "shuffled", "time_only", "camera_only", "congested_only", "worse_only"]


def flagged(yy, s, share):
    neg = s[~yy]
    if len(neg) < 5 or yy.sum() == 0: return float("nan")
    return float((s[yy] > np.quantile(neg, 1 - share)).mean())


cellset = ([("DRY RUN, IN-SAMPLE on training sequences (stands in for HEADLINE, seen cameras, test span)", np.ones(len(S), bool))] if dry else
           [("held-out cameras, test span (HEADLINE)", (S.test_cam == 1).values), ("training cameras, test span (seen cameras)", (S.test_cam == 0).values)])
for c in ("B1", "B2"):
    for cname, cm in cellset:
        for neg in ("twin", "hard"):
            base = cm & (cons == c) & S.label.isin(["collision", neg]).values
            for part, pm in (("all", base), ("day", base & (S.sun.values > 0)), ("night", base & (S.sun.values <= 0))):
                yy = y[pm]
                if (~yy).sum() == 0 or yy.sum() == 0: continue
                r = {"construction": c, "cell": cname, "against": neg, "part": part, "collisions": int(yy.sum()), "others": int((~yy).sum()),
                     "cameras": int(len(set(k[pm]))), "settled_by_count": bool(yy.sum() >= 30)}
                for nm in names:
                    a, lo, hi = boot_auc(yy, S[nm].values[pm], k[pm], NB)
                    r["auc_" + nm] = a
                    if nm == "score": r["lo"], r["hi"] = lo, hi
                for sh in (0.05, 0.10, 0.20): r["flag_at_%d" % round(sh * 100)] = flagged(yy, S.score.values[pm], sh)
                for tn, th in M["thr"].items():
                    fl = S.score.values[pm] >= th
                    r["fixed_%s_collisions" % tn] = float(fl[yy].mean()) if yy.any() else np.nan; r["fixed_%s_others" % tn] = float(fl[~yy].mean()) if (~yy).any() else np.nan
                # paired bootstrap over cameras: model minus 'congested only' and minus 'time only'
                ug, gi = np.unique(k[pm], return_inverse=True); idx = [np.nonzero(gi == j)[0] for j in range(len(ug))]; rng = np.random.default_rng(0)
                for bn in ("congested_only", "time_only"):
                    dd = []
                    for _ in range(NB if yy.sum() >= 5 else 0):
                        pick = np.concatenate([idx[j] for j in rng.integers(0, len(ug), len(ug))])
                        v = auc(yy[pick], S.score.values[pm][pick]) - auc(yy[pick], S[bn].values[pm][pick])
                        if v == v: dd.append(v)
                    r["minus_%s_lo" % bn], r["minus_%s_hi" % bn] = (float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))) if len(dd) > NB / 2 else (np.nan, np.nan)
                rows.append(r)
res = {"dry": dry, "sha256": sha, "model": M["best"], "sequences_before_feature_rule": {str(a): int(b) for a, b in n_all.items()},
       "sequences_used": {str(a): int(b) for a, b in S.groupby(["cons", "label", "test_cam"]).size().items()}, "rows": rows, "thr": M["thr"]}
json.dump(res, open(HERE + "/results/%s_B.json" % ("dry" if dry else "test"), "w", newline="\n"), indent=1, default=float)
S["after_keys"] = [";".join(list(a)[:3]) for a in S.after]; S["before_keys"] = [";".join(list(b)[-2:]) for b in S.before]
S.drop(columns=["after", "before"]).to_parquet(HERE + "/results/%spred_B.parquet" % ("dry_" if dry else ""), index=False)
pd.set_option("display.width", 250)
R = pd.DataFrame(rows)
print(R[["construction", "cell", "against", "part", "collisions", "others", "auc_score", "lo", "hi", "auc_shuffled", "auc_time_only", "auc_camera_only", "auc_congested_only",
         "auc_worse_only", "flag_at_10", "flag_at_20"]].round(3).to_string(index=False))
