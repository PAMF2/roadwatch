"""Profile-free model (plan.md section 12): fit on Jan-Apr 2017, freeze thresholds on May 2017, then score June
2017 again (a SECOND use of June, marked as such). Mainline sensors only.
  python 10_pf_2017.py          fit + May + frozen_live.json + June (second use) + results_pf.md"""
import hashlib
import json
import os
import pickle
import time

import numpy as np
import pandas as pd

from common import Store, Evaluator, WORK, ROOT, LEAD, DAY, TARGETS, span_idx, threshold_grid, write_json, write_text
from pf import pf_features, pf_names, chain, FF_MAX, HIST
from report import curve, choose, op_stats, op_row, MAIN_HEAD, pct

SEED = 0
st = Store()
S_ = st.sensors
ml = (S_.Type.to_numpy(dtype=object) == "ML")
nb = chain(S_.Fwy.values, S_.Dir.to_numpy(dtype=object), S_.Abs_PM.values, ml)
abs_pm, lanes = S_.Abs_PM.values, S_.Lanes.values
VARIANTS = {"PFff": True, "PF60": False}


def clock(ti):
    return ti % DAY, ((ti // DAY) + 6) % 7          # 1 Jan 2017 was a Sunday


def fit(name):
    p = os.path.join(WORK, f"model_{name}.pkl")
    if os.path.exists(p):
        return pickle.load(open(p, "rb"))
    from sklearn.ensemble import HistGradientBoostingClassifier
    z = np.load(os.path.join(WORK, "train_rows.npz"))
    keep = ml[z["si"]]
    ti, si, y = z["ti"][keep], z["si"][keep], z["y"][keep]
    H = np.random.default_rng(SEED).integers(HIST, FF_MAX + 1, len(ti))
    t = time.time()
    X = pf_features(st.V, ti, si, nb, abs_pm, lanes, *clock(ti), H, VARIANTS[name])
    gb = HistGradientBoostingClassifier(learning_rate=0.06, max_iter=400, max_leaf_nodes=31, min_samples_leaf=200,
                                        l2_regularization=1.0, early_stopping=False, random_state=SEED)
    gb.fit(X, y)
    pickle.dump(gb, open(p, "wb"))
    print(name, "fitted on", len(y), "rows,", int(y.sum()), "positive,", X.shape[1], "inputs,",
          round(time.time() - t), "s", flush=True)
    return gb


def scores(name, gb, span):
    p = os.path.join(WORK, f"score_{span}_{name}.npy")
    if os.path.exists(p):
        return np.load(p)
    i0, i1 = span_idx(span)
    i0 -= LEAD
    S = np.full((i1 - i0, st.N), np.nan, np.float32)
    cols = np.nonzero(ml)[0]
    for a in range(i0, i1, 720):
        b = min(a + 720, i1)
        ti = np.repeat(np.arange(a, b), len(cols))
        si = np.tile(cols, b - a)
        X = pf_features(st.V, ti, si, nb, abs_pm, lanes, *clock(ti), np.full(len(ti), FF_MAX), VARIANTS[name])
        z = gb.decision_function(X)
        z[np.isnan(X[:, :HIST]).any(1)] = np.nan          # scored only with 60 minutes of own speeds
        S[a - i0:b - i0, cols] = z.reshape(b - a, len(cols))
    np.save(p, S)
    return S


models = {n: fit(n) for n in VARIANTS}

# ---- May 2017: thresholds and choice of variant
fp = os.path.join(ROOT, "frozen_live.json")
if not os.path.exists(fp):
    ev = Evaluator(st, "val", cols=ml)
    out = {"chosen_on": "validation span, 1-31 May 2017, mainline sensors only", "variants": {}}
    for n in VARIANTS:
        S = scores(n, models[n], "val")
        cv = curve(ev, S, threshold_grid(S[LEAD:]))
        out["variants"][n] = choose(cv)
        print(n, {t: (round(v["val_share"], 3), round(v["val_fa_rate"], 3), v["k"]) for t, v in
                  out["variants"][n].items()}, flush=True)
    best = max(VARIANTS, key=lambda n: out["variants"][n]["week"]["val_share"])
    out.update({"model": best, "with_ff": VARIANTS[best], "levels": out["variants"][best],
                "inputs": pf_names(VARIANTS[best]),
                "model_sha256": hashlib.sha256(open(os.path.join(WORK, f"model_{best}.pkl"), "rb").read()).hexdigest()})
    write_json(fp, out)
frozen = json.load(open(fp, encoding="utf-8"))
print("live model =", frozen["model"], flush=True)

# ---- June 2017, second use
mark = os.path.join(ROOT, "june_second_use.json")
if not os.path.exists(mark):
    write_json(mark, {"opened_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                      "note": "June 2017 scored a second time, for the profile-free model only; thresholds from "
                              "frozen_live.json", "frozen_live_sha256": hashlib.sha256(open(fp, "rb").read()).hexdigest()})
ev = Evaluator(st, "test", cols=ml)
n = ev.nC
rng = np.random.default_rng(12345)
idx = rng.integers(0, n, (2000, n))
didx = rng.integers(0, 30, (2000, 30))
vis = ev.ceiling()["visible"]
gbf = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))["detectors"]["GB"]
Sg = np.load(os.path.join(WORK, "score_test_GB.npy")).copy()
Sg[:, ~ml] = np.nan
rows, J, res = [], {}, {}
for name, S, lv in [("GB (profile model, first use of June)", Sg, gbf)] + [
        (f"{v} (profile-free{', runs live' if v == frozen['model'] else ''}; second use of June)",
         scores(v, models[v], "test"), frozen["variants"][v]) for v in VARIANTS]:
    key = name.split(" ")[0]
    J[key] = {}
    for t in TARGETS:
        r = ev.evaluate(S, lv[t]["th"], lv[t]["k"], detail=True)
        res[key, t] = r
        J[key][t] = op_stats(r, n, idx, didx, vis)
        rows.append(op_row(name, t, J[key][t]))
md = ["# Profile-free model on June 2017 — a SECOND use of June\n",
      "June 2017 was opened once for the first models (`results.md`). The profile-free model was designed after "
      "that, so these June numbers are a second use: its thresholds come from May only, but the decision to build "
      "it was taken knowing the June results of the profile model. Mainline sensors only (323 of 325); "
      f"**{n}** collisions in range.\n", MAIN_HEAD] + rows + [""]
md += ["## Profile-free minus profile model (paired over collisions)\n", "| allowed | profile-free (live model) | "
       "profile model GB | difference (interval) |", "|---|---|---|---|"]
J["paired"] = {}
for t in TARGETS:
    a, b = res[frozen["model"], t]["det"], res["GB", t]["det"]
    df = (a.astype(float) - b)[idx].mean(1)
    lo, hi = np.percentile(df, [2.5, 97.5])
    md.append(f"| 1 per {t} | {pct(a.mean(), 1)} | {pct(b.mean(), 1)} | {pct(a.mean() - b.mean(), 1)} "
              f"({pct(lo, 1)} to {pct(hi, 1)}) |")
    J["paired"][t] = {"diff": float(a.mean() - b.mean()), "ci": [lo, hi]}
md += ["", "Frozen for the live run (`frozen_live.json`): " + "; ".join(
    f"1 per {t}: score >= {frozen['levels'][t]['th']:.4f} for {frozen['levels'][t]['k']} step(s) "
    f"(May: {pct(frozen['levels'][t]['val_share'], 1)} detected at {frozen['levels'][t]['val_fa_rate']:.3f} per "
    f"station per day)" for t in TARGETS) + ".", ""]
write_text(os.path.join(ROOT, "results_pf.md"), "\n".join(md))
write_json(os.path.join(ROOT, "results_pf.json"), J)
print("\n".join(md))
