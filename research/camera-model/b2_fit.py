"""Stage B fit on training sequences (training cameras, anchors before 14:00 Pacific). Writes model/stageB.pkl
and model/cvB.json. Never reads a held-out camera or a test-span anchor."""
import json, pickle, sys, time
import numpy as np, pandas as pd
from common import *
from lib import *
from stagea import *
from stageb import *

MA = ModelA("B"); FD = Feats("dino"); F = FD if MA.tag == "dino" else Feats(MA.tag)
S = pd.read_parquet(CACHE + "/bseq.parquet")
S = S[(S.test_cam == 0) & (S.span == "train")].reset_index(drop=True)
Q = Seqs(F, FD, MA)
keep, X, E, H = Q.build(S, crossfit_before=T_CUT_B)
REP = {"emb": E, "hid": H}       # difference vector: frozen backbone feature, or the hidden vector of the stage A head
S = S.iloc[keep].reset_index(drop=True)
y = (S.label == "collision").values.astype(int); cons = S.cons.values; k = S.k.values
print("training sequences with features on both sides:", S.groupby(["cons", "label"]).size().to_dict(), flush=True)
fold = group_folds(k, 5, 1); w = balance(cons, y)
cands = [(kind, C, rep) for rep in ("emb", "hid") for kind, C in (("lr", 0.01), ("lr", 0.1), ("lr", 1.0), ("gb", 0.0))]
cv = {}; oof = {}
for kind, C, rep in cands:
    p = np.full(len(S), np.nan); R = REP[rep]
    for f in range(5):
        tr = fold != f
        p[fold == f] = apply_B(fit_B(X[tr], R[tr], y[tr], balance(cons[tr], y[tr]), kind, C), X[fold == f], R[fold == f])
    name = "%s%g/%s" % (kind, C, rep); oof[name] = p; r = {}
    for c in ("B1", "B2"):
        m = cons == c; r[c] = boot_auc(y[m] == 1, p[m], k[m], 300)
        hard = m & ((S.label == "collision") | (S.label == "hard")).values
        r[c + "_hard"] = auc(y[hard] == 1, p[hard]) if (S.label[m] == "hard").any() else float("nan")
    r["mean"] = float(np.mean([r["B1"][0], r["B2"][0]])); cv[name] = r
    print("cv", name, "B1 AUC %.3f (%.3f-%.3f)" % r["B1"], "| B2 AUC %.3f (%.3f-%.3f)" % r["B2"], "| B2 against hard %.3f" % r["B2_hard"], flush=True)
# single inputs, for orientation (training span, no fitting)
for j, nm in enumerate(NAMES[:15]):
    cv["input/" + nm] = {c: auc(y[cons == c] == 1, np.nan_to_num(X[cons == c, j], nan=np.nanmedian(X[:, j]))) for c in ("B1", "B2")}
print("single inputs, AUC on training sequences:", {n[6:]: [round(v, 2) for v in d.values()] for n, d in cv.items() if n.startswith("input/")}, flush=True)
best = max(oof, key=lambda n: cv[n]["mean"]); kind, C, rep = [c for c in cands if "%s%g/%s" % c == best][0]
print("chosen", best, flush=True)
E = REP[rep]
M = {"model": fit_B(X, E, y, w, kind, C), "best": best, "names": NAMES, "rep": rep}
rng = np.random.default_rng(3); ys = y.copy()
for c in ("B1", "B2"): ys[cons == c] = rng.permutation(y[cons == c])
M["shuffled"] = fit_B(X, E, ys, balance(cons, ys), kind, C)
h = ((S.t0.values - DAY0) / 3600.0) % 24
M["time_only"] = fit_lr(np.stack([np.sin(h / 24 * 2 * np.pi), np.cos(h / 24 * 2 * np.pi), S.sun.values, (cons == "B1").astype(float)], 1), y, 1.0)
M["cam_share"] = pd.Series(y).groupby([cons, k]).mean().to_dict(); M["cons_share"] = pd.Series(y).groupby(cons).mean().to_dict()
# thresholds: out-of-fold score quantiles over the calm twins of the monitor construction (what a camera shows when nothing is logged)
tw = oof[best][(cons == "B2") & (S.label == "twin").values]
M["thr"] = {"top50": float(np.quantile(tw, 0.5)), "top20": float(np.quantile(tw, 0.8)), "top10": float(np.quantile(tw, 0.9)), "top5": float(np.quantile(tw, 0.95)), "top2": float(np.quantile(tw, 0.98))}
M["cv"] = cv; M["train_cams"] = sorted(set(k.tolist()))
pickle.dump(M, open(HERE + "/model/stageB.pkl", "wb"))
json.dump({"cv": cv, "best": best, "thr": M["thr"], "counts": {str(a): int(b) for a, b in S.groupby(["cons", "label"]).size().items()}},
          open(HERE + "/model/cvB.json", "w", newline="\n"), indent=1, default=float)
print("saved model/stageB.pkl; thresholds", M["thr"])
