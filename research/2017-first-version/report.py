"""Scores, threshold choice and the report. The same code runs on May (03_validate.py) and once on June (04_test.py)."""
import os
import pickle

import numpy as np
import pandas as pd

from common import (Store, Evaluator, WORK, ROOT, LEAD, TARGETS, D_MAIN, D_SENS, span_idx, features, rule_scores,
                    threshold_grid, write_text, write_json)

NAMES = {"GB": "Model GB (gradient boosting, with neighbours)", "GBown": "Model GB-own (no neighbours)",
         "CNN": "Model CNN (1-D convolution)", "R1": "Rule R1 (speed under usual)",
         "R2": "Rule R2 (10-min fall, downstream not falling)"}
SHORT = {"GB": "GB", "GBown": "GB-own", "CNN": "CNN", "R1": "R1", "R2": "R2"}
NBOOT = 2000


def available():
    out = ["R1", "R2"]
    for n, f in (("GB", "model_GB.pkl"), ("GBown", "model_GBown.pkl"), ("CNN", "model_CNN.pt")):
        if os.path.exists(os.path.join(WORK, f)):
            out.append(n)
    return out


def detector_scores(st, name, span):
    """[LEAD + steps of the span, N]. June scores can only be produced from 04_test.py."""
    if span == "test" and os.environ.get("T4H_TEST_OPEN") != "1":
        raise RuntimeError("the test span is opened only by 04_test.py")
    i0, i1 = span_idx(span)
    i0 -= LEAD
    if name in ("R1", "R2"):
        return rule_scores(st, name, i0, i1)
    p = os.path.join(WORK, f"score_{span}_{name}.npy")
    if os.path.exists(p):
        return np.load(p)
    N = st.N
    S = np.empty((i1 - i0, N), np.float32)
    if name == "CNN":
        import importlib
        import torch
        tr = importlib.import_module("02_train")
        torch.set_num_threads(3)
        net = tr.make_cnn()
        net.load_state_dict(torch.load(os.path.join(WORK, "model_CNN.pt")))
        net.eval()
    else:
        with open(os.path.join(WORK, f"model_{name}.pkl"), "rb") as f:
            gb = pickle.load(f)
    si0 = np.arange(N)
    for a in range(i0, i1, 720):
        b = min(a + 720, i1)
        ti = np.repeat(np.arange(a, b), N)
        si = np.tile(si0, b - a)
        if name == "CNN":
            with torch.no_grad():
                z = net(torch.from_numpy(tr.cnn_inputs(st, ti, si))).numpy()
        else:
            z = gb.decision_function(features(st, ti, si, name == "GB"))
        S[a - i0:b - i0] = z.reshape(b - a, N)
    S[np.isnan(st.V[i0:i1])] = np.nan          # no alarm on a step with no measurement
    np.save(p, S)
    return S


def curve(ev, S, grid, ks=(1, 2)):
    rows = [ev.evaluate(S, th, k) for k in ks for th in grid]
    return pd.DataFrame(rows)


def choose(cv):
    """For each target rate: the setting with the most collisions detected subject to rate <= target."""
    out = {}
    for t, rate in TARGETS.items():
        ok = cv[cv.fa_rate <= rate]
        ok = ok.sort_values(["detected", "fa_rate"], ascending=[False, True])
        r = ok.iloc[0]
        out[t] = {"th": float(r.th), "k": int(r.k), "val_share": float(r.share), "val_fa_rate": float(r.fa_rate)}
    return out


# ------------------------------------------------------------------ report

def pct(x, d=0):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def ci(a, d=0, f=pct):
    lo, hi = np.nanpercentile(a, [2.5, 97.5])
    return f"{f(lo, d)} to {f(hi, d)}"


def num(x, d=0):
    return "n/a" if not np.isfinite(x) else f"{x:.{d}f}"


def ratio_boot(numer, denom, idx):
    return numer[idx].sum(1) / np.maximum(denom[idx].sum(1), 1e-9)


def op_stats(r, n, idx, didx, vis):
    """Numbers and intervals for one detector at one operating point (r = Evaluator.evaluate(..., detail=True))."""
    det = r["det"]
    fa_b = r["per_day_false"][didx].sum(1) / r["per_day_clear"][didx].sum(1)
    diff = (det - r["base_weeks"])[idx].mean(1)
    visb = ratio_boot(det & vis, vis, idx)
    dl = np.nanmedian(np.where(det, r["delay"], np.nan)[idx], axis=1) if det.sum() > 2 else np.array([np.nan])
    return {"th": r["th"], "k": r["k"], "fa_rate": r["fa_rate"], "fa_rate_ci": np.percentile(fa_b, [2.5, 97.5]),
            "strict_fa_rate": r["strict_fa_rate"], "alarms": r["alarms"], "false": r["false"],
            "unclear_alarms": r["unclear_alarms"], "detecting_alarms": r["detecting_alarms"],
            "detected": r["detected"], "n": n, "share": float(det.mean()),
            "share_ci": np.percentile(det[idx].mean(1), [2.5, 97.5]),
            "noskill_weeks": float(r["base_weeks"].mean()), "noskill_uniform": float(r["base_uniform"].mean()),
            "diff_weeks": float(det.mean() - r["base_weeks"].mean()), "diff_weeks_ci": np.percentile(diff, [2.5, 97.5]),
            "share_of_visible": float((det & vis).sum() / max(vis.sum(), 1)),
            "share_of_visible_ci": np.nanpercentile(visb, [2.5, 97.5]),
            "noskill_weeks_of_visible": float((r["base_weeks"] * vis).sum() / max(vis.sum(), 1)),
            "median_delay": r["median_delay"], "median_delay_ci": np.nanpercentile(dl, [2.5, 97.5]),
            "lenient_share": float(r["lenient"].mean()), "lenient_noskill_weeks": float(r["lenient_weeks"].mean()),
            "flag_frac": r["flag_frac"]}


def rng_(a, d=0, f=pct):
    return f"{f(a[0], d)} to {f(a[1], d)}"


MAIN_HEAD = ("| detector | allowed false alarms per sensor | rate obtained, per sensor per day (interval) | "
             "detected / in range | share detected (interval) | no skill, other weeks | no skill, uniform | "
             "detected minus other weeks (interval) | share of the visibly slowed detected (interval) | "
             "median delay, min (interval) |\n|---|---|---|---|---|---|---|---|---|---|")


def op_row(label, t, m):
    return (f"| {label} | 1 per {t} | {m['fa_rate']:.3f} ({rng_(m['fa_rate_ci'], 3, num)}) | {m['detected']} / {m['n']} "
            f"| **{pct(m['share'], 1)}** ({rng_(m['share_ci'], 1)}) | {pct(m['noskill_weeks'], 1)} | "
            f"{pct(m['noskill_uniform'], 1)} | {pct(m['diff_weeks'], 1)} ({rng_(m['diff_weeks_ci'], 1)}) | "
            f"{pct(m['share_of_visible'], 1)} ({rng_(m['share_of_visible_ci'], 1)}) | "
            f"{num(m['median_delay'], 0)} ({rng_(m['median_delay_ci'], 0, num)}) |")


def rl_section(st, span, frz, ev, idx, didx, vis, S_gb):
    """Plan sections 9-11: the learned alarm policy against the tuned threshold and persistence rules."""
    from rl import policy_advantage, policy_alarms, C_GRID
    n, md, J, res = ev.nC, [], {"main": {}, "paired": {}}, {}
    adv = {}

    def D_of(c):
        if c not in adv:
            adv.clear()
            adv[c] = policy_advantage(st, span, c)
        return adv[c]

    lab = {"POLICY": "Learned policy (fitted Q-iteration)", "GBpers": "GB score, threshold + persistence (k of n)",
           "GBthr": "GB score, plain threshold"}
    setting = {}
    for t in TARGETS:
        p = frz["POLICY"][t]
        res["POLICY", t] = ev.evaluate(policy_alarms(D_of(p["c"]), p["m"]), 0.5, 1, detail=True)
        setting["POLICY", t] = f"c = {p['c']}, margin = {p['m_mult']} x c"
        g = frz["GBpers"][t]
        res["GBpers", t] = ev.evaluate(S_gb, g["th"], (g["k"], g["n"]), detail=True)
        setting["GBpers", t] = f"{g['k']} of the last {g['n']} steps"
        g = frz["GBthr"][t]
        res["GBthr", t] = ev.evaluate(S_gb, g["th"], 1, detail=True)
        setting["GBthr", t] = "1 step"
    md.append("## Reinforcement-learning stage: when to raise the alarm\n")
    md.append("The policy decides, per sensor and every 5 minutes, to stay silent or raise an alarm (then 30 minutes "
              "of forced silence). It is compared with the same GB score used with a plain threshold and with a "
              "tuned persistence rule. All settings were fixed on May.\n")
    md.append(MAIN_HEAD)
    for d in ("POLICY", "GBpers", "GBthr"):
        J["main"][d] = {}
        for t in TARGETS:
            m = op_stats(res[d, t], n, idx, didx, vis)
            m["setting"] = setting[d, t]
            J["main"][d][t] = m
            md.append(op_row(f"{lab[d]} [{setting[d, t]}]", t, m))
    md.append("")
    md.append("Strict false-alarm rate (every alarm that does not detect a collision, per sensor per day): " +
              "; ".join(f"{d} at 1 per {t}: {J['main'][d][t]['strict_fa_rate']:.3f}" for d in ("POLICY", "GBpers")
                        for t in TARGETS) + ".\n")
    md.append("### Does the policy beat the tuned rules? (paired over collisions)\n")
    md.append("Rule fixed in plan.md section 11: 'beats' only if the interval of the difference is entirely above 0 "
              "and the policy's false-alarm rate is not more than 10% above the comparator's.\n")
    md.append("| allowed | compared with | policy share | comparator share | difference (interval) | policy rate / "
              "comparator rate | median delay policy / comparator, min | verdict |")
    md.append("|---|---|---|---|---|---|---|---|")
    for t in TARGETS:
        for cmp_ in ("GBpers", "GBthr"):
            a, b = res["POLICY", t], res[cmp_, t]
            df = (a["det"].astype(float) - b["det"])[idx].mean(1)
            lo, hi = np.percentile(df, [2.5, 97.5])
            if lo > 0 and a["fa_rate"] <= 1.1 * b["fa_rate"]:
                v = "policy beats it"
            elif hi < 0:
                v = "policy loses"
            else:
                v = "no difference shown"
            md.append(f"| 1 per {t} | {lab[cmp_]} | {pct(a['det'].mean(), 1)} | {pct(b['det'].mean(), 1)} | "
                      f"{pct(a['det'].mean() - b['det'].mean(), 1)} ({pct(lo, 1)} to {pct(hi, 1)}) | "
                      f"{a['fa_rate']:.3f} / {b['fa_rate']:.3f} | {num(a['median_delay'], 0)} / "
                      f"{num(b['median_delay'], 0)} | **{v}** |")
            J["paired"][f"{t}|{cmp_}"] = {"diff": float(a["det"].mean() - b["det"].mean()), "ci": [lo, hi],
                                          "policy_fa": a["fa_rate"], "comparator_fa": b["fa_rate"], "verdict": v}
    md.append("")
    # curves: the learned policy itself (margin 0) for each c; the persistence rule over thresholds
    rows = []
    for c in C_GRID:
        r = ev.evaluate(policy_alarms(D_of(c), 0.0), 0.5, 1, detail=True)
        rows.append({"c": c, "fa_rate": r["fa_rate"], "share": r["share"], "strict_fa_rate": r["strict_fa_rate"],
                     "median_delay": r["median_delay"], "noskill_weeks": float(r["base_weeks"].mean())})
    pol = pd.DataFrame(rows)
    md.append("The learned policy as trained (margin 0), one line per false-alarm cost c:\n")
    md.append("| c | false alarms per sensor per day | strict rate | share detected | no skill, other weeks | "
              "median delay, min |")
    md.append("|---|---|---|---|---|---|")
    for r in rows:
        md.append(f"| {r['c']} | {r['fa_rate']:.3f} | {r['strict_fa_rate']:.3f} | {pct(r['share'], 1)} | "
                  f"{pct(r['noskill_weeks'], 1)} | {num(r['median_delay'], 0)} |")
    md.append("")
    g = frz["GBpers"]["week"]
    per = pd.DataFrame([{**{k: v for k, v in ev.evaluate(S_gb, th, (g["k"], g["n"])).items()
                            if k in ("th", "fa_rate", "share")}} for th in frz["grid"]])
    pol.to_csv(os.path.join(WORK, f"curve_{span}_POLICY.csv"), index=False, lineterminator="\n")
    per.to_csv(os.path.join(WORK, f"curve_{span}_GBpers.csv"), index=False, lineterminator="\n")
    J["policy_points"] = rows
    return "\n".join(md), J, {"POLICY": pol, "GBpers": per}


def full_report(st, span, frozen, tag, frozen_rl=None):
    """Everything of plan.md section 6 for one span. Returns (markdown, json-able dict, curves)."""
    dets = [d for d in ("GB", "GBown", "CNN", "R1", "R2") if d in frozen["detectors"]]
    model = frozen["model"]
    S = {d: detector_scores(st, d, span) for d in dets}
    rng = np.random.default_rng(12345)
    J, md = {"span": span, "model": model}, []
    evs = {D: Evaluator(st, span, D) for D in D_SENS}
    ev = evs[D_MAIN]
    n = ev.nC
    idx = rng.integers(0, n, (NBOOT, n))
    didx = rng.integers(0, int(ev.days), (NBOOT, int(ev.days)))
    ceil = ev.ceiling()
    vis, new = ceil["visible"], ceil["new"]
    ones = np.ones(n)
    groups = {"all": np.ones(n, bool), "rush hour": ev.rush, "other hours": ~ev.rush, "day": ev.daylight,
              "night": ~ev.daylight}
    a, b = [pd.Timestamp(x) for x in __import__("common").SPANS[span]]
    md.append(f"# Results on the {tag} span ({a:%d %b} to {b - pd.Timedelta(days=1):%d %b %Y})\n")
    md.append(f"Sensors: {st.N}. Collisions in range (same route and direction, within 800 m of a sensor): **{n}** "
              f"(400 m: {evs[400].nC}; 1600 m: {evs[1600].nC}). Rush hour: {int(ev.rush.sum())}, other hours: "
              f"{int((~ev.rush).sum())}; day: {int(ev.daylight.sum())}, night: {int((~ev.daylight).sum())}. "
              f"Share of sensor-time that is 'clear' (no collision within 3 km and 90 min): "
              f"{pct(ev.clear.mean(), 1)}.\n")
    md.append("All intervals are 2.5-97.5 percentiles of 2000 bootstrap resamples of the collisions "
              "(false-alarm rates: resamples of the days). 'No skill, other weeks' = same alarms scored against the "
              "same places and times of week on other weeks. 'No skill, uniform' = same number of alarms per sensor "
              "at random times. Speeds are in mph.\n")

    # ---- ceiling
    md.append("## Ceiling: collisions that visibly slow traffic\n")
    md.append("Speed at the nearest sensor at least 20% under the usual at some step from 5 min before to 30 min "
              "after the recorded time.\n")
    md.append("| group | collisions | visibly slow | interval | same place and time, other weeks | "
              "slowdown started in the window | other weeks |")
    md.append("|---|---|---|---|---|---|---|")
    J["ceiling"] = {}
    for g, m in groups.items():
        k = int(m.sum())
        md.append(f"| {g} | {k} | {pct((vis & m).sum() / max(k, 1))} | {ci(ratio_boot(vis & m, m, idx))} | "
                  f"{pct((ceil['visible_weeks'] * m).sum() / max(k, 1))} | {pct((new & m).sum() / max(k, 1))} | "
                  f"{pct((ceil['new_weeks'] * m).sum() / max(k, 1))} |")
        J["ceiling"][g] = {"n": k, "visible": float((vis & m).sum() / max(k, 1)),
                           "visible_other_weeks": float((ceil["visible_weeks"] * m).sum() / max(k, 1)),
                           "new": float((new & m).sum() / max(k, 1)),
                           "new_other_weeks": float((ceil["new_weeks"] * m).sum() / max(k, 1))}
    md.append("")

    # ---- main table
    res = {d: {t: ev.evaluate(S[d], frozen["detectors"][d][t]["th"], frozen["detectors"][d][t]["k"], detail=True)
               for t in TARGETS} for d in dets}
    md.append("## Main table: share of collisions detected at each allowed false-alarm rate\n")
    md.append("Thresholds were fixed on May. 'Rate obtained' is what the same threshold gave on this span.\n")
    md.append(MAIN_HEAD)
    J["main"] = {}
    for d in dets:
        J["main"][d] = {}
        for t in TARGETS:
            J["main"][d][t] = op_stats(res[d][t], n, idx, didx, vis)
            md.append(op_row(SHORT[d] + (" **(the model)**" if d == model else ""), t, J["main"][d][t]))
    md.append("")
    md.append("Delay = time the first alarm could be issued (end of its 5-minute interval) minus the recorded time, "
              "among detected collisions; by construction it lies between -5 and +30 minutes.\n")

    # ---- alarm bookkeeping
    md.append("## What the alarms were\n")
    md.append("| detector | allowed | alarms (runs) in the span | detecting a collision | false (clear zone) | unclear "
              "(collision within 3 km / 90 min, not a detection) | strict rate: every non-detecting alarm, per sensor "
              "per day | share of steps flagged |")
    md.append("|---|---|---|---|---|---|---|---|")
    for d in dets:
        for t in TARGETS:
            r = res[d][t]
            md.append(f"| {SHORT[d]} | 1 per {t} | {r['alarms']} | {r['detecting_alarms']} | {r['false']} | "
                      f"{r['unclear_alarms']} | {r['strict_fa_rate']:.3f} | {pct(r['flag_frac'], 2)} |")
    md.append("")

    # ---- model against R1, paired
    md.append("## Model against the classic rule (paired over collisions)\n")
    md.append("| allowed | model | R1 | model minus R1 (interval) |")
    md.append("|---|---|---|---|")
    J["model_minus_R1"] = {}
    for t in TARGETS:
        dm, dr = res[model][t]["det"], res["R1"][t]["det"]
        df = (dm.astype(float) - dr)[idx].mean(1)
        md.append(f"| 1 per {t} | {pct(dm.mean(), 1)} | {pct(dr.mean(), 1)} | {pct(dm.mean() - dr.mean(), 1)} "
                  f"({ci(df, 1)}) |")
        J["model_minus_R1"][t] = {"diff": float(dm.mean() - dr.mean()), "ci": np.percentile(df, [2.5, 97.5])}
    md.append("")

    # ---- splits
    md.append("## Split by rush hour and by daylight\n")
    md.append("| detector | allowed | group | collisions | share detected (interval) | no skill, other weeks | "
              "median delay, min |")
    md.append("|---|---|---|---|---|---|---|")
    J["splits"] = {}
    for d in dict.fromkeys([model, "R1"]):
        for t in ("day", "week", "month"):
            r = res[d][t]
            for g, m in list(groups.items())[1:]:
                k = int(m.sum())
                det = r["det"] & m
                dl = np.nanmedian(r["delay"][det]) if det.any() else np.nan
                md.append(f"| {SHORT[d]} | 1 per {t} | {g} | {k} | {pct(det.sum() / max(k, 1), 1)} "
                          f"({ci(ratio_boot(det, m, idx), 1)}) | {pct((r['base_weeks'] * m).sum() / max(k, 1), 1)} | "
                          f"{num(dl, 0)} |")
                J["splits"][f"{d}|{t}|{g}"] = {"n": k, "share": float(det.sum() / max(k, 1)),
                                               "ci": np.nanpercentile(ratio_boot(det, m, idx), [2.5, 97.5]),
                                               "noskill_weeks": float((r["base_weeks"] * m).sum() / max(k, 1)),
                                               "median_delay": float(dl)}
    md.append("")

    # ---- sensitivity to D and lenient measure
    md.append("## Sensitivity: distance D, and the lenient measure\n")
    md.append("| detector | allowed | D = 400 m: detected / in range, share (other weeks) | D = 800 m | D = 1600 m | "
              "lenient, D = 800 m: any flagged step in the window (other weeks) |")
    md.append("|---|---|---|---|---|---|")
    J["sensitivity"] = {}
    for d in dict.fromkeys([model, "R1"]):
        for t in TARGETS:
            cells = []
            for D in D_SENS:
                r = res[d][t] if D == D_MAIN else evs[D].evaluate(S[d], frozen["detectors"][d][t]["th"],
                                                                  frozen["detectors"][d][t]["k"], detail=True)
                cells.append(f"{r['detected']} / {evs[D].nC}, {pct(r['det'].mean(), 1)} "
                             f"({pct(r['base_weeks'].mean(), 1)})")
                J["sensitivity"][f"{d}|{t}|{D}"] = {"n": evs[D].nC, "share": float(r["det"].mean()),
                                                    "noskill_weeks": float(r["base_weeks"].mean())}
            r = res[d][t]
            md.append(f"| {SHORT[d]} | 1 per {t} | " + " | ".join(cells) +
                      f" | {pct(r['lenient'].mean(), 1)} ({pct(r['lenient_weeks'].mean(), 1)}) |")
    md.append("")

    # ---- curves for the figure
    curves = {}
    for d in dets:
        k = frozen["detectors"][d]["week"]["k"]
        rows = []
        for th in frozen["grids"][d]:
            r = ev.evaluate(S[d], th, k, detail=(d == model))
            row = {"th": th, "k": k, "fa_rate": r["fa_rate"], "share": r["share"], "flag_frac": r["flag_frac"]}
            if d == model:
                row["noskill_weeks"] = float(r["base_weeks"].mean())
                row["noskill_uniform"] = float(r["base_uniform"].mean())
            rows.append(row)
        curves[d] = pd.DataFrame(rows)
        curves[d].to_csv(os.path.join(WORK, f"curve_{span}_{d}.csv"), index=False, lineterminator="\n")

    # ---- verdict, by the rule of plan.md section 7
    md.append("## Verdict by the rule fixed in plan.md (section 7)\n")
    md.append("| detector | allowed | W1: at least 50% of the visibly slowed detected | W2: rate obtained at most "
              "1.5 x allowed | W3: at least 2 x no skill (other weeks) and interval of the difference above 0 | "
              "verdict |")
    md.append("|---|---|---|---|---|---|")
    J["verdict"] = {}
    for d in dict.fromkeys([model, "R1", "R2"]):
        for t in ("week", "day"):
            m = J["main"][d][t]
            w1 = m["share_of_visible"] >= 0.5
            w2 = m["fa_rate"] <= 1.5 * TARGETS[t]
            w3 = (m["share"] >= 2 * m["noskill_weeks"]) and (m["diff_weeks_ci"][0] > 0)
            v = "works" if (w1 and w2 and w3) else ("signal, but not a usable detector" if w3 else "does not work")
            yn = lambda x: "yes" if x else "no"
            md.append(f"| {SHORT[d]} | 1 per {t} | {yn(w1)} ({pct(m['share_of_visible'], 1)}) | {yn(w2)} "
                      f"({m['fa_rate']:.3f} vs {TARGETS[t]:.3f}) | {yn(w3)} ({pct(m['share'], 1)} vs "
                      f"{pct(m['noskill_weeks'], 1)}) | **{v}** |")
            J["verdict"][f"{d}|{t}"] = {"W1": bool(w1), "W2": bool(w2), "W3": bool(w3), "verdict": v}
    md.append("")
    if frozen_rl is not None:
        m2, J["rl"], c2 = rl_section(st, span, frozen_rl, ev, idx, didx, vis, S["GB"])
        md.append(m2)
        curves.update(c2)
    return "\n".join(md), J, curves


def figure(curves, J, frozen, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 20, "axes.titlesize": 24, "axes.labelsize": 22, "legend.fontsize": 17,
                         "xtick.labelsize": 19, "ytick.labelsize": 19})
    model = frozen["model"]
    fig, ax = plt.subplots(figsize=(16, 9), dpi=100, facecolor="white")
    ax.set_facecolor("white")

    def cut(c):                       # keep the branch up to the highest false-alarm rate
        c = c.sort_values("th", ascending=False).reset_index(drop=True)
        return c.iloc[:int(c.fa_rate.values.argmax()) + 1]

    style = {model: ("#c62828", "-", 4.0, f"Model ({SHORT[model]})"), "R1": ("#1565c0", "-", 3.0,
             "Rule R1: speed under usual"), "R2": ("#2e7d32", "-", 3.0, "Rule R2: sudden fall")}
    for d, (col, ls, lw, lab) in style.items():
        c = cut(curves[d])
        ax.plot(c.fa_rate, 100 * c.share, color=col, ls=ls, lw=lw, label=lab, zorder=3)
        for t in TARGETS:
            m = J["main"][d][t]
            ax.plot([m["fa_rate"]], [100 * m["share"]], "o", color=col, ms=13, mec="black", mew=1.5, zorder=4)
    if "POLICY" in curves:
        c = cut(curves["GBpers"])
        ax.plot(c.fa_rate, 100 * c.share, color="#ef6c00", ls="--", lw=3, label="GB score + tuned persistence",
                zorder=3)
        c = curves["POLICY"].sort_values("fa_rate")
        ax.plot(c.fa_rate, 100 * c.share, color="#6a1b9a", ls="-", lw=3, marker="D", ms=11,
                label="Learned alarm policy (RL), one point per cost c", zorder=5)
        for t in TARGETS:
            m = J["rl"]["main"]["POLICY"][t]
            ax.plot([m["fa_rate"]], [100 * m["share"]], "*", color="#6a1b9a", ms=26, mec="black", mew=1.5, zorder=6)
    c = cut(curves[model])
    ax.plot(c.fa_rate, 100 * c.noskill_weeks, color="#555555", ls="--", lw=3,
            label="No skill: model's alarms, other weeks", zorder=2)
    ax.plot(c.fa_rate, 100 * c.noskill_uniform, color="#999999", ls=":", lw=3,
            label="No skill: same number of alarms, random times", zorder=2)
    ce = J["ceiling"]["all"]
    ax.axhline(100 * ce["visible"], color="black", lw=2.5, ls="-.", zorder=1)
    ax.text(0.0105, 100 * ce["visible"] + 1.2, f"Ceiling: {100 * ce['visible']:.0f}% of collisions visibly slow "
            f"traffic (other weeks, same place: {100 * ce['visible_other_weeks']:.0f}%)", fontsize=16, va="bottom")
    for t, r in TARGETS.items():
        ax.axvline(r, color="#bbbbbb", lw=1.5, zorder=0)
    ax.set_xscale("log")
    ax.set_xlim(0.01, 12)
    top_ax = ax.secondary_xaxis("top")
    top_ax.set_xticks(list(TARGETS.values()), [f"1 per sensor\nper {t}" for t in TARGETS], fontsize=16)
    top_ax.minorticks_off()
    top = max(100 * ce["visible"] + 12, 100 * max(cut(curves[d]).share.max() for d in style) + 8)
    if "POLICY" in curves:
        top = max(top, 100 * curves["POLICY"].share.max() + 8)
    ax.set_ylim(0, min(100, top))
    ax.set_xlabel("False alarms per sensor per day (log scale)")
    ax.set_ylabel("Collisions detected (%)")
    ax.set_title(title, pad=14)
    ax.grid(True, which="major", color="#e0e0e0", lw=1)
    ax.legend(loc="upper left", frameon=True, facecolor="white", framealpha=1)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
