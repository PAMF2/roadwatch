"""TEST (1 Nov-31 Dec 2024), run once after work/frozen.json exists (plan section 6).

  python 07_test.py

Writes work/test_opened.json, work/test.json, work/step1_TEST.json/.md, figure.png. Refuses to run a second time."""
import os
import pickle
import time

import numpy as np
import pandas as pd

import meas
import tr

RANKS = ("L", "P", "Q", "S", "hindsight")
GRIDX = np.concatenate([np.arange(0.001, 0.02, 0.001), np.arange(0.02, 0.2, 0.005), np.arange(0.2, 1.0001, 0.02)])
PBINS = (0, 0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.9, 1.0001)


def load_model(name, h, X, kind):
    with open(f"{tr.MODELS}/{name}_h{h}_{X}_{kind}.pkl", "rb") as f:
        return pickle.load(f)


def scores(T, name, h, q_m):
    """Rankings and class probabilities of the frozen models for the rows of T."""
    rk, pr = {}, {}
    for X in ("L", "P", "S"):
        m = load_model(name, h, X, "reg")
        rk[X] = m["model"].predict(T[m["columns"]])
        m = load_model(name, h, X, "clf")
        pr[X] = m["model"].predict_proba(T[m["columns"]])[:, 1]
    rk["Q"] = T[f"Q{q_m}"].values.astype(np.float64)
    rk["hindsight"] = T[f"F{h}"].values.astype(np.float64)
    return rk, pr


def rank_table(y, rk, W, nb, idx=None):
    """Top shares, list lengths, paired differences S - other. idx = subset of rows (the measures are taken inside it)."""
    if idx is not None:
        y, rk, W = y[idx], {k: v[idx] for k, v in rk.items()}, W[:, idx]
    out, tops = {"n": int(len(y)), "delay_per_day": meas.triple((W.astype(np.float64) @ y) / nb)}, {}
    for k, s in rk.items():
        top, need = meas.curve_stats(y, meas.order_of(s), W, nb)
        tops[k] = top
        out[k] = {"top": {f"{int(100 * f)}%": meas.triple(top[:, i]) for i, f in enumerate(meas.FRACS)},
                  "per_day_for": {f"{int(100 * c)}%": meas.triple(need[:, i]) for i, c in enumerate(meas.COVER)}}
    for k in rk:
        if k != "S":
            out[f"S_minus_{k}"] = {f"{int(100 * f)}%": meas.triple(tops["S"][:, i] - tops[k][:, i]) for i, f in enumerate(meas.FRACS)}
    return out


def clf_table(pr, thr, major, y, W, nb, idx=None):
    if idx is not None:
        y, major, pr, W = y[idx], major[idx], {k: v[idx] for k, v in pr.items()}, W[:, idx]
    out = {"major_share": float(major.mean()), "major_per_day": float(major.sum() / nb)}
    for X, p in pr.items():
        out[X] = {}
        for lvl, t in thr[X].items():
            if t is None:
                out[X][lvl] = None
                continue
            st = meas.flag_stats(p >= t["threshold"], major, y, W, nb)
            out[X][lvl] = {"flagged": st["n"], "precision": meas.triple(st["precision"]), "recall": meas.triple(st["recall"]),
                           "per_day": meas.triple(st["per_block"]), "share_of_delay": meas.triple(st["share"])}
    return out


def calibration(p, major, pred_log, y):
    rows = []
    for a, b in zip(PBINS[:-1], PBINS[1:]):
        m = (p >= a) & (p < b)
        if m.any():
            rows.append({"bin": [a, min(b, 1.0)], "n": int(m.sum()), "mean_predicted": float(p[m].mean()), "observed": float(major[m].mean())})
    dec = []
    o = np.argsort(pred_log)
    for part in np.array_split(o, 10):
        dec.append({"n": int(len(part)), "predicted_exp_mean_log": float(np.expm1(pred_log[part]).mean()),
                    "observed_mean": float(y[part].mean()), "observed_median": float(np.median(y[part]))})
    return {"probability_bins": rows, "brier": float(np.mean((p - major) ** 2)),
            "brier_of_the_base_rate": float(np.mean((major.mean() - major) ** 2)), "regression_tenths": dec}


def curves(y, rk):
    out = {"x": GRIDX.tolist()}
    for k, s in rk.items():
        cy = np.cumsum(y[meas.order_of(s)]) / y.sum()
        out[k] = [float(cy[max(int(np.floor(f * len(y))) - 1, 0)]) for f in GRIDX]
    return out


def figure(cv, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.5, 5))
    x = 100 * np.array(cv["x"])
    for k, lab, st in (("hindsight", "hindsight (ceiling)", "k--"), ("S", "S: log + place + loops up to t0", "C3-"),
                       ("Q", "Q: delay already measured (persistence)", "C1-"), ("P", "P: log + place and clock", "C0-"),
                       ("L", "L: log only", "C2-")):
        ax.plot(x, 100 * np.array(cv[k]), st, label=lab, lw=1.8)
    ax.plot([0, 100], [0, 100], color="0.7", lw=1, label="no ranking")
    for v in (1, 5, 10):
        ax.axvline(v, color="0.85", lw=0.8, zorder=0)
    ax.set_xlim(0, 30)
    ax.set_ylim(0, 115)
    ax.set_xticks([0, 1, 5, 10, 15, 20, 25, 30])
    ax.set_xlabel("share of incidents looked at, from the top of the ranking (%)")
    ax.set_ylabel("share of future net delay held (%)")
    ax.set_title(title, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=130)


def placebo(T, rk, pr, thr, q_m):
    """Plan change 3: the frozen rankings at the placebo moments of the TEST incidents (same place and clock, 14 days
    earlier). T, rk, pr = the true TEST incidents with their scores."""
    P = pd.read_parquet(f"{tr.WORK}/tab_COLP_h10.parquet")
    P = P[P.id.isin(T.id.values)].reset_index(drop=True)
    prk, ppr = scores(P, "COL", 10, q_m)
    W, nb = meas.weights(P.day.values)
    Wd = W.astype(np.float64)
    k5 = int(np.floor(0.05 * len(T)))
    pm = P.major.values.astype(bool)
    out = {"placebo_moments": len(P), "true_incidents": len(T), "placebo_major_share": meas.triple((Wd @ pm.astype(float)) / Wd.sum(1)),
           "true_major_share": float(T.major.mean()), "placebo_mean_future_delay": float(P.F10.mean()),
           "true_mean_future_delay": float(T.F10.mean()), "above_true_top5_cut": {}, "flags": {}}
    for X in ("L", "P", "Q", "S"):
        cut = np.sort(rk[X])[::-1][k5 - 1]
        ab = prk[X] >= cut
        tb = rk[X] >= cut
        out["above_true_top5_cut"][X] = {"placebo_share": meas.triple((Wd @ ab.astype(float)) / Wd.sum(1)),
                                         "true_share": float(tb.mean()),
                                         "placebo_major_among_those": float(pm[ab].mean()) if ab.any() else None,
                                         "true_major_among_those": float(T.major.values[tb].mean())}
    for lvl, t in thr["S"].items():
        if t is None:
            continue
        fl = ppr["S"] >= t["threshold"]
        out["flags"][lvl] = {"placebo_flagged_share": meas.triple((Wd @ fl.astype(float)) / Wd.sum(1)),
                             "true_flagged_share": float((pr["S"] >= t["threshold"]).mean()),
                             "placebo_precision": float(pm[fl].mean()) if fl.any() else None, "placebo_flagged": int(fl.sum())}
    return out


def main():
    fz = tr.read_json(f"{tr.WORK}/frozen.json")
    op = f"{tr.WORK}/test_opened.json"
    dry = os.environ.get("TRIAGE_DRY")                 # code check on CHOOSE: same code, nothing of TEST is read
    span, tag = ("CHOOSE", "dry") if dry else ("TEST", "test")
    if not dry:
        assert not os.path.exists(f"{tr.WORK}/test.json"), "TEST was already run"
        tr.write_json(op, {"opened": time.strftime("%Y-%m-%d %H:%M:%S"), "frozen_at": fz["frozen_at"]})
    R = {}
    for name in ("COL", "ALL"):
        fs = fz["sets"][name]
        R[name] = {}
        for h in (10, 5, 20):
            T = pd.read_parquet(f"{tr.WORK}/tab_{name}_h{h}.parquet")
            T = T[T.span == span].reset_index(drop=True)
            y = T[f"F{h}"].values.astype(np.float64)
            major = T.major.values.astype(bool)
            rk, pr = scores(T, name, h, fs["chosen"]["Q_m"])
            W, nb = meas.weights(T.day.values)
            thr = fs["h"][str(h)]["thresholds"]
            r = {"days": nb, "incidents": len(T), "per_day": len(T) / nb, "rank": rank_table(y, rk, W, nb),
                 "class": clf_table(pr, thr, major, y, W, nb)}
            if h == 10:
                r["calibration"] = calibration(pr["S"], major, rk["S"], y)
                r["calibration_P"] = calibration(pr["P"], major, rk["P"], y)
                r["curves"] = curves(y, rk)
                hour = (T.tmin.values % 1440) // 60
                subs = {"day (06-20h)": (hour >= 6) & (hour < 20), "night": (hour < 6) | (hour >= 20),
                        "queue visible at t0": T.qvis.values.astype(bool), "no queue visible at t0": ~T.qvis.values.astype(bool)}
                for d in sorted(T.district.unique()):
                    subs[f"district {int(d)}"] = (T.district.values == d)
                r["splits"] = {}
                for k, m in subs.items():
                    idx = np.nonzero(m)[0]
                    if len(idx) < 200:
                        continue
                    r["splits"][k] = {"rank": rank_table(y, rk, W, nb, idx), "class": clf_table(pr, thr, major, y, W, nb, idx),
                                      "share_of_incidents": float(m.mean()), "share_of_delay": meas.triple((W[:, idx].astype(np.float64) @ y[idx]) / (W.astype(np.float64) @ y)),
                                      "share_of_major": float(major[idx].sum() / major.sum())}
                # what is new: major incidents by whether a queue was visible, and who finds them
                qv = T.qvis.values.astype(bool)
                k5 = int(np.floor(0.05 * len(T)))
                new = {"major": int(major.sum()), "major_without_visible_queue": int((major & ~qv).sum())}
                Wd = W.astype(np.float64)
                for X in ("L", "P", "Q", "S"):
                    intop = np.zeros(len(T), bool)
                    intop[meas.order_of(rk[X])[:k5]] = True
                    for lab, m in (("with_queue", major & qv), ("without_queue", major & ~qv), ("all", major)):
                        new[f"{X}_top5_finds_major_{lab}"] = meas.triple((Wd @ (intop & m).astype(float)) / (Wd @ m.astype(float)))
                r["new"] = new
                if name == "COL":
                    r["placebo"] = placebo(T, rk, pr, thr, fs["chosen"]["Q_m"])
                    figure(r["curves"], f"{tr.HERE}/figure.png" if not dry else f"{tr.WORK}/dry.png",
                           f"Logged collisions with sensors, 1 Nov-31 Dec 2024 ({len(T):,} incidents), decision at log + 10 min")
            R[name][str(h)] = r
            print(name, h, {k: r["rank"][k]["top"]["5%"] for k in RANKS}, flush=True)
    tr.write_json(f"{tr.WORK}/{tag}.json", R)
    if not dry:
        os.system("python 05_step1.py TEST")


if __name__ == "__main__":
    main()
