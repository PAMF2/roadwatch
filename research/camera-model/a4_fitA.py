"""Stage A fit on the training span (plan.md). Never reads a still at or after the cut, never a held-out camera.

  python a4_fitA.py A     cut 15:15 Pacific -> model/stageA_A.pt   (the stage A model that is tested)
  python a4_fitA.py B     cut 14:00 Pacific -> model/stageA_B.pt   ("early copy" that feeds stages B and C)

Writes also model/cvA_<which>.json: the camera-grouped cross-validation that chooses backbone and head."""
import json, os, sys, time
import numpy as np, pandas as pd, torch
from scipy.stats import spearmanr
from common import *
from lib import *
from stagea import pairs, pair_label, pair_inputs, fit_pair, apply_pair

which = sys.argv[1]; cut = {"A": T_CUT_A, "B": T_CUT_B}[which]
os.makedirs(HERE + "/model", exist_ok=True)
t00 = time.time()
D = pd.read_parquet(CACHE + "/stills.parquet").merge(pd.read_parquet(CACHE + "/aset.parquet"), on="path", how="left")
D["A_set"] = D.A_set.fillna(False).astype(bool)
F = {tag: Feats(tag) for tag in ("dino", "res")}
D["rd"] = F["dino"].rows(D.path.values); D["rr"] = F["res"].rows(D.path.values)
D["ok"] = False
has = D.rd.values >= 0
D.loc[has, "ok"] = gate(F["dino"].stats[D.rd.values[has]])
TR = D[D.A_set & (D.test_cam == 0) & (D.t >= T_LIVE) & (D.t < cut) & (D.rd >= 0) & D.ok & np.isfinite(D.vmin)].reset_index(drop=True)
print("training stills", len(TR), "cameras", TR.k.nunique(), "congested", int((TR.cong == 1).sum()), "on",
      TR[TR.cong == 1].k.nunique(), "cameras | free", int((TR.cong == 0).sum()), "| with ResNet features", int((TR.rr >= 0).sum()), flush=True)
fold = group_folds(TR.k.values, 5, 0); camfold = dict(zip(TR.k.tolist(), fold.tolist()))
y = TR.cong.values.astype(np.float32); clear = np.isfinite(y); v = TR.vmin.values; o = TR.occmax.values


def arrays(tag, rows):
    f = F[tag]; return f.g[rows].astype(np.float32), f.grid[rows].astype(np.float32)


cv = {}; oof = {}; folds_att = {}
for tag in ("dino", "res"):
    use = (TR.rr.values >= 0) if tag == "res" else np.ones(len(TR), bool)
    rows = np.where(use, TR.rr.values if tag == "res" else TR.rd.values, 0)
    g, grid = arrays(tag, rows)
    # logistic regression on the global feature
    for C in (0.01, 0.1, 1.0):
        p = np.full(len(TR), np.nan, np.float32)
        for f in range(5):
            tr = use & clear & (fold != f); te = use & (fold == f)
            if y[tr].sum() < 5: continue
            p[te] = apply_lr(fit_lr(g[tr], y[tr], C), g[te])
        oof[(tag, "lr%g" % C)] = p
    # attention head on the grid tokens
    p = np.full((len(TR), 3), np.nan, np.float32); ms = []
    for f in range(5):
        tr = use & (fold != f); te = use & (fold == f)
        m = fit_head(g[tr], grid[tr], y[tr], v[tr], o[tr], seed=f); ms.append(m)
        p[te] = np.stack(apply_head(m, g[te], grid[te]), 1)
    oof[(tag, "att")] = p[:, 0]; oof[(tag, "att_speed")] = p[:, 1]; oof[(tag, "att_occ")] = p[:, 2]; folds_att[tag] = ms
    both = clear & (TR.rr.values >= 0) & np.isfinite(p[:, 0])        # same rows for both backbones
    for name in ("lr0.01", "lr0.1", "lr1", "att"):
        s = oof[(tag, name)]; bs = both & np.isfinite(s); a, lo, hi = boot_auc(y[bs] == 1, s[bs], TR.k.values[bs], 300)
        cv["%s/%s" % (tag, name)] = {"auc": a if a == a else 0.0, "lo": lo, "hi": hi, "n": int(bs.sum()), "congested": int(y[bs].sum()),
                                     "by_fold": [auc(y[bs & (fold == f)] == 1, s[bs & (fold == f)]) for f in range(5)]}
        print("cv", tag, name, "AUC %.3f (%.3f-%.3f)" % (a, lo, hi), ["%.2f" % x for x in cv["%s/%s" % (tag, name)]["by_fold"]], flush=True)
    ok = use & np.isfinite(v) & np.isfinite(p[:, 1])
    cv["%s/speed_rho" % tag] = float(spearmanr(p[ok, 1], v[ok])[0]); cv["%s/occ_rho" % tag] = float(spearmanr(p[ok, 2], o[ok])[0])
    print("cv", tag, "rank correlation speed %.3f occupancy %.3f" % (cv["%s/speed_rho" % tag], cv["%s/occ_rho" % tag]), "seconds", round(time.time() - t00), flush=True)

best = {tag: max(("lr0.01", "lr0.1", "lr1", "att"), key=lambda n: cv["%s/%s" % (tag, n)]["auc"]) for tag in ("dino", "res")}
tag = max(("dino", "res"), key=lambda t: cv["%s/%s" % (t, best[t])]["auc"])
if which == "B": tag = "dino"      # the sequence and night stills of stages B and C were embedded with DINOv2 only (CPU time)
print("chosen heads", best, "| chosen backbone", tag, flush=True)

# ---- final single-still models of both backbones (full training span) and their fold copies (for cross-fitting)
B = {"which": which, "cut": cut, "tag": tag, "best": best, "camfold": camfold, "single": {}}
for tg in ("dino", "res"):
    use = (TR.rr.values >= 0) if tg == "res" else np.ones(len(TR), bool)
    rows = np.where(use, TR.rr.values if tg == "res" else TR.rd.values, 0); g, grid = arrays(tg, rows)
    S = {"att": fit_head(g[use], grid[use], y[use], v[use], o[use], seed=9), "att_folds": folds_att[tg], "type": best[tg]}
    if best[tg].startswith("lr"):
        C = float(best[tg][2:]); S["lr"] = fit_lr(g[use & clear], y[use & clear], C)
        S["lr_folds"] = [fit_lr(g[use & clear & (fold != f)], y[use & clear & (fold != f)], C) for f in range(5)]
    # no-skill: the same head type fitted on shuffled labels
    ys = y.copy(); ys[clear] = np.random.default_rng(1).permutation(y[clear])
    S["shuffled"] = fit_lr(g[use & clear], ys[use & clear], 0.1) if best[tg].startswith("lr") else fit_head(g[use], grid[use], ys[use], v[use], o[use], seed=9)
    B["single"][tg] = S

# ---- extra variant (added to the plan before the test): the same logistic head when the camera's own baseline is
#      known = the mean feature of that camera's stills in the training span (no label needed). Inputs: g, g - baseline.
rows = TR.rd.values if tag == "dino" else TR.rr.values
cr = clear & (rows >= 0)
gg = F[tag].g[np.maximum(rows, 0)].astype(np.float32)
base = pd.DataFrame(gg[rows >= 0]).groupby(TR.k.values[rows >= 0]).mean().reindex(TR.k.values).values.astype(np.float32)
Xr = np.concatenate([gg, gg - base], 1); p = np.full(len(TR), np.nan, np.float32); rel_folds = []
for f in range(5):
    tr = cr & (fold != f); m = fit_lr(Xr[tr], y[tr], 0.1); rel_folds.append(m); p[cr & (fold == f)] = apply_lr(m, Xr[cr & (fold == f)])
a, lo, hi = boot_auc(y[cr] == 1, p[cr], TR.k.values[cr], 300)
cv["%s/camera_baseline_lr0.1" % tag] = {"auc": a, "lo": lo, "hi": hi, "n": int(cr.sum()), "congested": int(y[cr].sum()),
                                        "by_fold": [auc(y[cr & (fold == f)] == 1, p[cr & (fold == f)]) for f in range(5)]}
print("cv", tag, "with the camera's own baseline: AUC %.3f (%.3f-%.3f)" % (a, lo, hi), flush=True)
B["rel"] = {"lr": fit_lr(Xr[cr], y[cr], 0.1), "folds": rel_folds}
del Xr, gg, base

# ---- out-of-fold outputs of the chosen backbone (training cameras), used by the pair and usable heads
logit = oof[(tag, best[tag])]; speed = oof[(tag, "att_speed")]; occp = oof[(tag, "att_occ")]
TR["logit"], TR["speed"], TR["occp"] = logit, speed, occp
rows = TR.rd.values if tag == "dino" else TR.rr.values
G = F[tag].g


use = np.isfinite(logit) & np.isfinite(speed)
T2 = TR[use].reset_index(drop=True); r2 = rows[use]
i, gr, aux = pairs(T2, r2, G)
yl = pair_label(T2.vmin.values[i], aux[:, 3])
a, d = pair_inputs(T2.logit.values[i], T2.speed.values[i], T2.occp.values[i], G[r2[i]], aux, gr)
okp = np.isfinite(yl) & np.isfinite(a).all(1)
print("pairs", len(i), "worse", int(np.nansum(yl == 1)), "not worse", int(np.nansum(yl == 0)), "cameras with a worse pair", T2.k.values[i][yl == 1].size and len(set(T2.k.values[i][yl == 1])), flush=True)


if okp.sum() > 50 and (yl[okp] == 1).sum() >= 10:
    pf = np.array([camfold[k] for k in T2.k.values[i]]); pp = np.full(len(i), np.nan)
    for f in range(5):
        tr = okp & (pf != f); te = pf == f
        if (yl[tr] == 1).sum() >= 5: pp[te] = apply_pair(fit_pair(a[tr], d[tr], yl[tr]), a[te], d[te])
    m = okp & np.isfinite(pp); pa = boot_auc(yl[m] == 1, pp[m], T2.k.values[i][m], 300)
    base = auc(yl[m] == 1, a[m, 2])                                   # plain difference of the congested logits
    cv["pair"] = {"auc": pa[0], "lo": pa[1], "hi": pa[2], "n": int(m.sum()), "worse": int((yl[m] == 1).sum()), "auc_logit_difference": base}
    print("cv pair AUC %.3f (%.3f-%.3f); plain logit difference %.3f" % (*pa, base), flush=True)
    B["pair"] = fit_pair(a[okp], d[okp], yl[okp])
else:
    cv["pair"] = {"note": "too few worse pairs in the training span", "worse": int(np.nansum(yl == 1))}
    B["pair"] = None

# ---- usable view (changed after the plan, see plan.md): target = the camera's out-of-fold rank correlation between
#      predicted and measured occupancy in the training span; per-still ridge on the global feature and image statistics
cam = []
for k, gk in TR[use].groupby("k"):
    if len(gk) < 20: continue
    ya = gk.cong.values
    cam.append({"k": k, "n": len(gk), "rho_occ": float(spearmanr(gk.occp, gk.occmax)[0]) if gk.occmax.nunique() > 3 else np.nan,
                "rho_speed": float(spearmanr(gk.speed, gk.vmin)[0]) if gk.vmin.nunique() > 3 else np.nan,
                "auc": auc(ya[np.isfinite(ya)] == 1, gk.logit.values[np.isfinite(ya)]) if (ya == 1).sum() >= 4 and (ya == 0).sum() >= 4 else np.nan})
CAMT = pd.DataFrame(cam, columns=["k", "n", "rho_occ", "rho_speed", "auc"]); CAMT.to_csv(HERE + "/model/train_cameras_%s.csv" % which, index=False, lineterminator="\n")
print("training cameras with 20+ stills", len(CAMT), "| median rank correlation with occupancy %.2f" % CAMT.rho_occ.median(),
      "| cameras with a per-camera AUC", int(CAMT.auc.notna().sum()), "median %.2f" % CAMT.auc.median(), flush=True)
rho = CAMT.set_index("k").rho_occ.dropna()
if len(rho) < 10: rho = pd.Series(0.0, index=sorted(set(TR.k[use])))        # too few cameras to learn from: a flat target (dev runs only)
m = TR.k.isin(rho.index).values & use
Xu = np.concatenate([G[rows[m]].astype(np.float32), F["dino"].stats[TR.rd.values[m]]], 1); yu = rho.reindex(TR.k.values[m]).values
ku = TR.k.values[m]; fu = np.array([camfold[k] for k in ku])
from sklearn.linear_model import Ridge
mu, sd = Xu.mean(0), Xu.std(0) + 1e-6; Xs = (Xu - mu) / sd; res = {}
for alpha in (100.0, 1000.0, 10000.0, 100000.0):
    p = np.zeros(len(yu))
    for f in range(5): p[fu == f] = Ridge(alpha=alpha).fit(Xs[fu != f], yu[fu != f]).predict(Xs[fu == f])
    pc = pd.Series(p).groupby(ku).mean(); res[alpha] = float(spearmanr(pc.values, rho.reindex(pc.index).values)[0])
alpha = max(res, key=res.get); r = Ridge(alpha=alpha).fit(Xs, yu)
cv["usable"] = {"cameras": int(len(rho)), "camera_rank_correlation_by_alpha": res, "alpha": alpha}
print("cv usable head: predicted against measured relation, rank correlation over cameras", res, flush=True)
B["usable"] = {"m": mu, "s": sd, "w": r.coef_.astype(np.float32), "b": float(r.intercept_), "tag": tag,
               "thr": float(pd.Series(r.predict(Xs)).groupby(ku).mean().median())}      # usable = at or above the median training camera

# ---- no-skill baselines fitted on the training span
h = ((TR.t.values - DAY0) / 3600.0) % 24
B["time_only"] = fit_lr(np.stack([np.sin(h / 24 * 2 * np.pi), np.cos(h / 24 * 2 * np.pi), TR.sun.values], 1)[clear], y[clear], 1.0)
B["stats_only"] = fit_lr(F["dino"].stats[TR.rd.values][clear], y[clear], 1.0)
cams = pd.read_csv(CACHE + "/cams.csv").set_index("k")
B["cam_share"] = TR[clear].groupby("k").cong.mean().to_dict()
TR["dr"] = cams.district.reindex(TR.k).values * 1000 + cams.route.reindex(TR.k).values
B["route_share"] = TR[clear].groupby("dr").cong.mean().to_dict(); B["all_share"] = float(y[clear].mean())
# thresholds from out-of-fold training scores, for precision tables and for infer.py
B["thr"] = {"recall50": prec_at_recall(y[clear & np.isfinite(logit)] == 1, logit[clear & np.isfinite(logit)], 0.5)[1],
            "recall80": prec_at_recall(y[clear & np.isfinite(logit)] == 1, logit[clear & np.isfinite(logit)], 0.8)[1]}
B["cv"] = cv; B["n_train"] = len(TR); B["train_cams"] = sorted(set(TR.k.tolist()))
torch.save(B, HERE + "/model/stageA_%s.pt" % which)
json.dump({k: v for k, v in cv.items()}, open(HERE + "/model/cvA_%s.json" % which, "w", newline="\n"), indent=1, default=float)
print("saved model/stageA_%s.pt" % which, "seconds", round(time.time() - t00), flush=True)
