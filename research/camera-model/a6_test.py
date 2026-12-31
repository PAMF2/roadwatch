"""Stage A test (plan.md). Applies the frozen model/stageA_A.pt to the stills of the test span, once.

  python a6_test.py --dry    code check on the TRAINING span only (cross-fitted outputs of training cameras; the
                             held-out cameras and the test span are not read) -> results/dry_A.json
  python a6_test.py          the test: refuses before the freeze and when frozen.json does not match the model file

Writes results/test_A.json, results/pred_A.parquet (per still), cameras.csv."""
import hashlib, json, os, sys, time
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from common import *
from lib import *
from stagea import *

dry = "--dry" in sys.argv
os.makedirs(HERE + "/results", exist_ok=True)
sha = hashlib.sha256(open(HERE + "/model/stageA_A.pt", "rb").read()).hexdigest()
if not dry:
    fz = json.load(open(HERE + "/frozen.json"))
    assert fz["stageA_A.pt"] == sha, "model file differs from frozen.json"
    assert time.time() >= T_FREEZE, "the test span is not over"
M = ModelA("A"); B = M.B
D = pd.read_parquet(CACHE + "/stills.parquet").merge(pd.read_parquet(CACHE + "/aset.parquet"), on="path", how="left")
D["A_set"] = D.A_set.fillna(False).astype(bool)
D = D[D.A_set & (D.t >= T_LIVE) & (D.t < T_FREEZE) & np.isfinite(D.vmin)]
if dry: D = D[(D.test_cam == 0) & (D.t < T_CUT_A)]
F = {tag: Feats(tag, keys=set(D.path.values)) for tag in ("dino", "res")}      # only the stills scored here (memory)
D["rd"] = F["dino"].rows(D.path.values); D["rr"] = F["res"].rows(D.path.values)
n_all = len(D); D = D[D.rd >= 0].copy(); n_feat = len(D)
D["ok"] = gate(F["dino"].stats[D.rd.values]); n_gate = int((~D.ok).sum())
D = D[D.ok].reset_index(drop=True)
D["train_span"] = D.t < T_CUT_A
cams = pd.read_csv(CACHE + "/cams.csv").set_index("k")
print("stills in scope", n_all, "| with features", n_feat, "| removed by the image rule", n_gate, flush=True)

# ---- outputs; training cameras in the training span get the fold copy that never saw the camera
kcf = np.where(D.train_span.values & (D.test_cam.values == 0), D.k.values, -1)
for tag in ("dino", "res"):
    r = D.rr.values if tag == "res" else D.rd.values; has = r >= 0
    lg = np.full(len(D), np.nan, np.float32); sp = lg.copy(); oc = lg.copy(); sh = lg.copy()
    idx = np.nonzero(has)[0]
    for a0 in range(0, len(idx), 2000):                         # in pieces, to stay under 1 GB
        j = idx[a0:a0 + 2000]; gg = F[tag].g[r[j]].astype(np.float32); gr_ = F[tag].grid[r[j]].astype(np.float32)
        lg[j], sp[j], oc[j] = M.single(gg, gr_, kcf[j], tag); sh[j] = M.single(gg, gr_, None, tag, shuffled=True)[0]
    D[tag + "_logit"], D[tag + "_speed"], D[tag + "_occ"], D[tag + "_shuffled"] = lg, sp, oc, sh
tag = M.tag
D["logit"], D["speed"], D["occp"] = D[tag + "_logit"], D[tag + "_speed"], D[tag + "_occ"]
rmain = D.rd.values if tag == "dino" else D.rr.values
D["usable"] = M.usable(F[tag].g[rmain], F["dino"].stats[D.rd.values])
# extra variant: the camera's own baseline = mean feature of its stills before the cut (no label used)
gm = F[tag].g[rmain].astype(np.float32); trm = D.train_span.values
base = pd.DataFrame(gm[trm]).groupby(D.k.values[trm]).mean().reindex(D.k.values).values.astype(np.float32)
Xr = np.concatenate([gm, gm - base], 1); hasb = np.isfinite(base[:, 0]); rel = np.full(len(D), np.nan, np.float32)
fo = np.array([B["camfold"].get(int(k), -1) if k >= 0 else -1 for k in kcf])
for f in sorted(set(fo.tolist())):
    m = hasb & (fo == f)
    if m.any(): rel[m] = apply_lr(B["rel"]["lr"] if f < 0 else B["rel"]["folds"][f], Xr[m])
D["rel_logit"] = rel; D["rel_speed"] = np.nan
del Xr, gm, base
h = ((D.t.values - DAY0) / 3600.0) % 24
D["b_time"] = apply_lr(B["time_only"], np.stack([np.sin(h / 24 * 2 * np.pi), np.cos(h / 24 * 2 * np.pi), D.sun.values], 1))
D["b_stats"] = apply_lr(B["stats_only"], F["dino"].stats[D.rd.values])
dr = cams.district.reindex(D.k).values * 1000 + cams.route.reindex(D.k).values
D["b_cam"] = [B["cam_share"].get(int(k), np.nan) for k in D.k]            # known for seen cameras only
D["b_route"] = [B["route_share"].get(int(x), B["all_share"]) for x in dr]
D["b_cam"] = D.b_cam.fillna(D.b_route)

cells = ({"DRY RUN, training cameras in the training span, cross-fitted (stands in for HEADLINE, seen cameras, test span)": np.ones(len(D), bool)} if dry else
         {"held-out cameras, test span (HEADLINE)": ((D.test_cam == 1) & ~D.train_span).values,
          "training cameras, test span (seen cameras)": ((D.test_cam == 0) & ~D.train_span).values,
          "held-out cameras, training span (descriptive)": ((D.test_cam == 1) & D.train_span).values})
day = (D.sun > 0).values; y = D.cong.values.astype(float); NB = 200 if dry else 1000
res = {"model_sha256": sha, "backbone_chosen": tag, "heads": B["best"], "dry": dry, "stills": n_all, "with_features": n_feat,
       "image_rule_removed": n_gate, "single": [], "pair": [], "usable": {}}


def line(name, part, m, score):
    mm = m & np.isfinite(y) & np.isfinite(score); yy = y[mm] == 1; s = score[mm]; kk = D.k.values[mm]
    a, lo, hi = boot_auc(yy, s, kk, NB)
    return {"cell": name, "part": part, "stills": int(mm.sum()), "congested": int(yy.sum()), "cameras": int(len(set(kk))),
            "cameras_congested": int(len(set(kk[yy]))), "auc": a, "lo": lo, "hi": hi,
            "prec_r50": prec_at_recall(yy, s, 0.5)[0], "prec_r80": prec_at_recall(yy, s, 0.8)[0], "base_rate": float(yy.mean()) if len(yy) else np.nan}


for name, m in cells.items():
    for part, pm in (("all", m), ("day", m & day), ("night", m & ~day)):
        for tg in ("dino", "res", "rel"):
            r = line(name, part, pm, D[tg + "_logit"].values); r["backbone"] = (tg + "/" + B["best"][tg]) if tg != "rel" else "extra: %s with the camera's own baseline" % tag
            ok = pm & np.isfinite(D[tg + "_speed"].values)
            r["speed_rho"] = float(spearmanr(D[tg + "_speed"].values[ok], D.vmin.values[ok])[0]) if ok.sum() > 5 else np.nan
            if tg == tag:
                # at the thresholds fixed on the training span
                mm = pm & np.isfinite(y)
                for nm, th in B["thr"].items():
                    fl = D.logit.values[mm] >= th; yy = y[mm] == 1
                    r["fixed_%s_precision" % nm] = float(yy[fl].mean()) if fl.any() else np.nan
                    r["fixed_%s_recall" % nm] = float(fl[yy].mean()) if yy.any() else np.nan; r["fixed_%s_flagged" % nm] = int(fl.sum())
                for bn in ("shuffled", "b_time", "b_stats", "b_cam"):
                    s = D[tag + "_shuffled"].values if bn == "shuffled" else D[bn].values
                    r["auc_" + bn] = auc(y[mm] == 1, s[mm])
            res["single"].append(r)

# ---- pair head: worse than 30 to 60 minutes before
i, gr, aux = pairs(D, rmain, F[tag].g)
if len(i):
    yl = pair_label(D.vmin.values[i], aux[:, 3]); a, d = pair_inputs(D.logit.values[i], D.speed.values[i], D.occp.values[i], F[tag].g[rmain[i]], aux, gr)
    ps = M.pair(a, d); D["pair"] = np.nan; D.loc[i, "pair"] = ps
    for name, m in cells.items():
        for part, pm in (("all", m), ("day", m & day), ("night", m & ~day)):
            mm = pm[i] & np.isfinite(yl) & np.isfinite(ps); yy = yl[mm] == 1; kk = D.k.values[i][mm]
            if dry and B.get("pair"): continue                 # in-sample for the pair head: see cvA_A.json instead
            aa, lo, hi = boot_auc(yy, ps[mm], kk, NB)
            res["pair"].append({"cell": name, "part": part, "pairs": int(mm.sum()), "worse": int(yy.sum()), "cameras_worse": int(len(set(kk[yy]))),
                                "auc": aa, "lo": lo, "hi": hi, "auc_logit_difference": auc(yy, a[mm, 2]),
                                "prec_r50": prec_at_recall(yy, ps[mm], 0.5)[0], "base_rate": float(yy.mean()) if len(yy) else np.nan})

# ---- usable view, per camera
rows = []
for k, g in D.groupby("k"):
    for span, gs in (("train", g[g.train_span]), ("test", g[~g.train_span])):
        if len(gs) < 12: continue
        ya = gs.cong.values; okc = np.isfinite(ya)
        rows.append({"k": k, "span": span, "heldout": int(gs.test_cam.values[0]), "stills": len(gs), "congested": int((ya == 1).sum()),
                     "usable_score": float(gs.usable.mean()),
                     "rho_occ": float(spearmanr(gs.occp, gs.occmax)[0]) if gs.occmax.nunique() > 3 else np.nan,
                     "rho_speed": float(spearmanr(gs.speed, gs.vmin)[0]) if gs.vmin.nunique() > 3 else np.nan,
                     "auc": auc(ya[okc] == 1, gs.logit.values[okc]) if (ya == 1).sum() >= 4 and (ya == 0).sum() >= 4 else np.nan})
CT = pd.DataFrame(rows)
if len(CT):
    thr_u = float(B["usable"]["thr"])
    CT["usable"] = (CT.usable_score >= thr_u).astype(int); res["usable"]["threshold"] = thr_u
    for name, m in (("held-out cameras, test span", (CT.heldout == 1) & (CT.span == "test")), ("training cameras, test span", (CT.heldout == 0) & (CT.span == "test")),
                    ("held-out cameras, training span", (CT.heldout == 1) & (CT.span == "train")), ("training cameras, training span (cross-fitted outputs)", (CT.heldout == 0) & (CT.span == "train"))):
        c = CT[m & CT.rho_occ.notna()]
        if len(c) < 5: continue
        rng = np.random.default_rng(0); bs = []
        for _ in range(NB):
            j = rng.integers(0, len(c), len(c)); v = spearmanr(c.usable_score.values[j], c.rho_occ.values[j])[0]
            if v == v: bs.append(v)
        e = {"cameras": int(len(c)), "rank_corr_usable_vs_measured": float(spearmanr(c.usable_score, c.rho_occ)[0]),
             "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
             "median_rho_occ_usable": float(c[c.usable == 1].rho_occ.median()), "median_rho_occ_not": float(c[c.usable == 0].rho_occ.median()),
             "cameras_usable": int((c.usable == 1).sum())}
        ku = set(CT[m & (CT.usable == 1)].k); sp = "train" if "training span" in name else "test"
        mm = D.k.isin(set(CT[m].k)).values & (D.train_span.values == (sp == "train")) & np.isfinite(y)
        for nm, sel in (("auc_usable_cameras", D.k.isin(ku).values), ("auc_other_cameras", ~D.k.isin(ku).values)):
            e[nm] = auc(y[mm & sel] == 1, D.logit.values[mm & sel]); e[nm.replace("auc", "congested")] = int((y[mm & sel] == 1).sum())
        res["usable"][name] = e
    # within one camera: does the score rank that camera's own congested stills above its free ones? (4 or more of each)
    res["within_camera"] = {}
    for name, m in (("held-out cameras, test span", (CT.heldout == 1) & (CT.span == "test")), ("training cameras, test span", (CT.heldout == 0) & (CT.span == "test")),
                    ("held-out cameras, training span", (CT.heldout == 1) & (CT.span == "train")), ("training cameras, training span (cross-fitted outputs)", (CT.heldout == 0) & (CT.span == "train"))):
        a = CT[m].auc.dropna().values
        if len(a): res["within_camera"][name] = {"cameras": int(len(a)), "median": float(np.median(a)), "mean": float(a.mean()), "q25": float(np.percentile(a, 25)),
                                                  "q75": float(np.percentile(a, 75)), "share_above_0.7": float((a > 0.7).mean())}
    out = CT.pivot(index="k", columns="span", values=["stills", "congested", "usable_score", "usable", "rho_occ", "rho_speed", "auc"])
    out.columns = ["%s_%s" % c for c in out.columns]
    info = cams[["district", "route", "dir", "src", "test_cam", "n_meas1", "n_est1"]].rename(columns={"test_cam": "heldout", "dir": "direction_field"})
    out = info.join(out, how="left")
    gf = pd.Series(~gate(F["dino"].stats), index=F["dino"].keys)
    gf = gf[gf.index.str.startswith("mon")]; gk = gf.index.str.split("/").str[1].astype(int)
    out["stills_embedded"] = gf.groupby(gk).size().reindex(out.index); out["card_or_blank_share"] = gf.groupby(gk).mean().reindex(out.index).round(3)
    if not dry: out.round(3).to_csv(HERE + "/cameras.csv", lineterminator="\n")
json.dump(res, open(HERE + "/results/%s_A.json" % ("dry" if dry else "test"), "w", newline="\n"), indent=1, default=float)
D.drop(columns=["rd", "rr"]).to_parquet(HERE + "/results/%spred_A.parquet" % ("dry_" if dry else ""), index=False)
pd.set_option("display.width", 250)
S = pd.DataFrame(res["single"])
print(S[["cell", "part", "backbone", "stills", "congested", "cameras", "cameras_congested", "auc", "lo", "hi", "prec_r50", "prec_r80", "base_rate", "speed_rho"]].round(3).to_string(index=False))
print(S[S.auc_shuffled.notna()][["cell", "part", "auc", "auc_shuffled", "auc_b_time", "auc_b_stats", "auc_b_cam", "fixed_recall50_precision", "fixed_recall50_recall", "fixed_recall80_precision", "fixed_recall80_recall"]].round(3).to_string(index=False))
if res["pair"]: print(pd.DataFrame(res["pair"]).round(3).to_string(index=False))
print(json.dumps(res["usable"], indent=1, default=float)); print("within camera:", json.dumps(res.get("within_camera"), default=float))
