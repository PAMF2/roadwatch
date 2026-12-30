"""results.md and figure.png from work/val.json, frozen.json, results.json, work/throughput.json and notes.json.
  python 95_report.py
No number is typed by hand: every figure in the tables is read from those files. Text conclusions that depend on
the numbers are chosen by the rules of plan.md sections 3 and 5 in this script."""
import os
import sys
import time

import numpy as np

import nx
from nx import ROOT, WORK, BWORK, LEVELS, read_json, write_text, paired

V = read_json(nx.VJ)
F = read_json(os.path.join(ROOT, "frozen.json")) if os.path.exists(os.path.join(ROOT, "frozen.json")) else None
R = read_json(os.path.join(ROOT, "results.json")) if os.path.exists(os.path.join(ROOT, "results.json")) else None
TP = read_json(os.path.join(WORK, "throughput.json")) if os.path.exists(os.path.join(WORK, "throughput.json")) else {}
NOTES = read_json(os.path.join(ROOT, "notes.json")) if os.path.exists(os.path.join(ROOT, "notes.json")) else {}
pc = lambda x, d=1: "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"
pp = lambda x, d=1: "n/a" if x is None or not np.isfinite(x) else f"{100 * x:+.{d}f}"

# (name in val.json, label, control, technique group)
ROWS = [
    ("base_ALL", "Base booster `ALL` (fitted by the base agent on districts 04+07+12; its saved scores)", None, "bar"),
    ("base_R1", "Rule R1: 1 - speed / usual", None, "bar"),
    ("net_bal", "T2a corridor conv network, plain label, class-balanced", "base_ALL", "T2"),
    ("net_bal_s1", "T2a the same, second random seed (noise between two fits)", "net_bal", "T2"),
    ("net_focal", "T2b focal loss (gamma 2), 2x negatives", "net_bal", "T2"),
    ("net_bal_hard", "T2c hard-negative mining", "net_bal", "T2"),
    ("net_patch", "T2d patch transformer on the same window", "net_bal", "T2"),
    ("net_milw", "T1 MIL, bag = -5..+30 min", "net_bal", "T1"),
    ("net_mil60", "T1 MIL, bag = -30..+30 min", "net_bal", "T1"),
    ("net_onsetA", "T1 onset relabel (first strong drop), plain label if no drop", "net_bal", "T1"),
    ("net_onsetB", "T1 onset relabel, bags with no drop left out", "net_bal", "T1"),
    ("net_milw_hard", "T1+T2c MIL-W with hard negatives", "net_milw", "T1"),
    ("net_bal_ft", "T3a pretrained by forecasting, then fine-tuned", "net_bal", "T3"),
    ("net_bal_hard_ft", "T3a pretrained + hard negatives", "net_bal_hard", "T3"),
    ("net_milw_ft", "T3a pretrained + MIL-W", "net_milw", "T3"),
    ("fc_anom", "T3b forecast error alone (1-step, last 2 steps)", "base_R1", "T3"),
    ("fc_anom3", "T3b forecast error alone (forecast made 15 min earlier)", "base_R1", "T3"),
    ("gb_ref", "Booster recipe refitted here on district 04 only (control for the 3 rows below)", "base_ALL", "T3"),
    ("gb_fc", "T3c booster + 6 forecast-error inputs", "gb_ref", "T3"),
    ("gb_pu_en", "T5a booster, Elkan-Noto positive-unlabelled weights", "gb_ref", "T5"),
    ("gb_pu_drop", "T5a booster, top 1% out-of-fold negatives dropped", "gb_ref", "T5"),
    ("net_bal_hardpu", "T5b network, hard negatives without their top 0.05%", "net_bal_hard", "T5"),
    ("chr2_bal", "T4 Chronos-Bolt tiny second stage (fitted) on top 2% of `net_bal`", "net_bal", "T4"),
    ("chr1_bal", "T4 Chronos speed surprise alone ranks the candidates", "net_bal", "T4"),
]
SUF_B = "@040712"
for k in sorted(V):
    kk = k[:-len(SUF_B)] if k.endswith(SUF_B) else k
    if kk.startswith("cal") and not any(r[0] == kk for r in ROWS):
        ROWS.append((kk, f"T5c per-station conformal rank, weight {int(kk[3:].split('_')[0]) / 100:g}", "net_" + kk.split("_", 1)[1], "T5"))
    if kk.startswith("stack_") and not any(r[0] == kk for r in ROWS):
        _, bv, rest = kk.split("_", 2)
        nn_, w = rest.rsplit("_w", 1)
        ROWS.append((kk, f"T6 stack: {int(w) / 100:g} x network `{nn_}` + {1 - int(w) / 100:g} x base booster", "base_" + bv, "T6"))


def val_table(suf="", dists=(4,)):
    L = ["| technique | day | week | month | mean | week minus control (interval) | control | verdict |", "|---|---|---|---|---|---|---|---|"]
    verdicts = {}
    for name, label, ctrl, grp in ROWS:
        if suf:
            if name.endswith(suf):
                continue
            name = name + suf
            ctrl = ctrl + suf if ctrl else None
            label = label.replace("districts 04+07+12; its saved scores", "its saved scores").replace("on district 04 only", "")
        elif "@" in name:
            continue
        if name not in V:
            continue
        lv = V[name]["levels"]
        sh = [lv[x]["share"] if lv[x] else np.nan for x in LEVELS]
        cell = [f"{pc(lv[x]['share'])} ({lv[x]['fa_rate']:.2f}, k{lv[x]['k']})" if lv[x] else "n/a" for x in LEVELS]
        d, verdict = "", ""
        if ctrl and ctrl in V and os.path.exists(os.path.join(WORK, f"valdet_{ctrl}.npz")):
            m, ci = paired(name, ctrl, dists=dists)
            d = f"{pp(m)} ({pp(ci[0])} to {pp(ci[1])})"
            cs = [V[ctrl]["levels"][x]["share"] for x in LEVELS]
            wk, cwk = sh[1], cs[1]
            base_name = name[:-len(suf)] if suf else name
            if grp != "bar" and base_name != "gb_ref" and not base_name.endswith("_s1"):
                if wk > cwk + 0.003 or (abs(wk - cwk) <= 0.003 and np.mean(sh) > np.mean(cs)):
                    verdict = "kept" if ci[0] > 0 else "kept, not settled"
                else:
                    verdict = "not kept (worse, settled)" if ci[1] < 0 else "not kept (not settled)"
            verdicts[name] = verdict
        L.append(f"| {label} `{name}` | {cell[0]} | {cell[1]} | {cell[2]} | {pc(np.nanmean(sh))} | {d} | {('`' + ctrl + '`') if ctrl else ''} | {verdict} |")
    return "\n".join(L), verdicts


TNAMES = {"final": "**NEXT (frozen)**", "gb_same_method": "Base booster score, same threshold method as NEXT",
          "gb_base_thresholds": "Base booster, its own frozen thresholds (reproduces the base's sealed run)",
          "final_fixed": "NEXT's score with fixed validation thresholds", "net_same_method": "Corridor network alone, same method",
          "r1_fixed": "Rule R1, fixed validation thresholds"}


def test_table():
    out = []
    for lv in LEVELS:
        L = [f"**1 false alarm per station per {lv}** (target {nx.TARGETS[lv]:.3f} per station-day)", "",
             "| detector | thresholds | detected | share (interval) | no skill, other weeks | false alarms per station-day (interval) | obtained / target | median delay, min | validation share (rate) | NEXT minus it (interval) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
        for key, lab in TNAMES.items():
            if key not in R["detectors"]:
                continue
            o = R["detectors"][key][lv]
            d = ""
            if key != "final":
                p = R["paired_final_minus"][key][lv]
                d = f"{pp(p['diff'])} ({pp(p['ci'][0])} to {pp(p['ci'][1])})"
            L.append(f"| {lab} | {R['detectors'][key]['method']} | {o['detected']} of {o['n']} | {pc(o['share'])} ({pc(o['ci'][0])} to {pc(o['ci'][1])}) | "
                     f"{pc(o['base_weeks'])} | {o['fa_rate']:.3f} ({o['fa_ci'][0]:.3f} to {o['fa_ci'][1]:.3f}) | {o['fa_over_target']:.2f} | "
                     f"{o['median_delay']:.0f} | {pc(o['val_share'])} ({o['val_fa_rate']:.3f}) | {d} |")
        out.append("\n".join(L))
    return "\n\n".join(out)


def verdict_test():
    """plan.md section 5 as amended in section 11."""
    per, lines = {}, []
    for lv in LEVELS:
        o, p = R["detectors"]["final"][lv], R["paired_final_minus"]["gb_same_method"][lv]
        b = R["detectors"]["gb_base_thresholds"][lv]
        per[lv] = {"above": p["ci"][0] > 0, "below": p["ci"][1] < 0, "fa_ok": o["fa_over_target"] <= 1.5,
                   "skill_ok": o["share"] >= 2 * o["base_weeks"], "ratio": o["fa_over_target"], "ratio_base": b["fa_over_target"]}
    better = [lv for lv in LEVELS if per[lv]["above"] and per[lv]["fa_ok"] and per[lv]["skill_ok"]]
    worse = [lv for lv in LEVELS if per[lv]["below"]]
    if "week" in better and not worse:
        v = "**Detection: clearly better than the boosting baseline** (rule of plan.md sections 5 and 11)."
    elif better:
        v = f"**Detection: better than the boosting baseline at: {', '.join(better)}** only; not 'clearly better' by the rule."
    elif worse:
        v = f"**Detection: worse than the boosting baseline at: {', '.join(worse)}** (same threshold method on both)."
    else:
        v = ("**Detection: not shown to be better than the boosting baseline**: with the same threshold method on both, "
             "the paired interval contains 0 at every level.")
    hold = [lv for lv in LEVELS if per[lv]["fa_ok"]]
    hold_b = [lv for lv in LEVELS if per[lv]["ratio_base"] <= 1.5]
    t = ("**Thresholds: NEXT's false-alarm rate stayed within 1.5 x the target at "
         + (f"{len(hold)} of 3 levels" + (f" ({', '.join(hold)})" if hold and len(hold) < 3 else "")) + "** (obtained / target: "
         + ", ".join(f"{lv} {per[lv]['ratio']:.2f}" for lv in LEVELS) + "); the base booster with its fixed thresholds: "
         + f"{len(hold_b)} of 3 levels (" + ", ".join(f"{lv} {per[lv]['ratio_base']:.2f}" for lv in LEVELS) + ").")
    return v + "\n\n" + t, per


def transfer_table():
    p = os.path.join(WORK, "transfer_partial@040712.json")      # finished (detector, method) blocks of 47_transfer.py
    if not os.path.exists(p):
        return ""
    cases = read_json(p)
    lab = {"fixed": "fixed threshold (the base's way)", "RM7": "RM-7: rate-matched on the 7 days before",
           "RM3": "RM-3: rate-matched on the 3 days before", "SN7": "SN-7: station-normalised score, then RM-7"}
    L = ["Detectors not fitted on 2026 (the base's saved scores), districts 04+07+12. Thresholds (or the rate r) set on one of "
         "8-14 Nov, 15-21 Nov, 22-30 Nov and applied to another: 6 ordered pairs x 3 levels = 18 cases per detector and method. "
         "Ratio = false-alarm rate obtained / target. A method 'holds' inside 1/1.5 .. 1.5.", "",
         "| detector | threshold method | cases | mean abs ln(ratio) | by level: day / week / month | lowest ratio | highest ratio | within 1/1.5..1.5 | over 1.5 | under 1/1.5 | mean share detected |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for det in sorted({c["detector"] for c in cases}):
        for m in lab:
            cs = [c for c in cases if c["detector"] == det and c["mode"] == m]
            if not cs:
                continue
            rr = np.array([c["ratio"] for c in cs])
            bl = [float(np.abs(np.log([c["ratio"] for c in cs if c["level"] == lv])).mean()) for lv in LEVELS]
            L.append(f"| {det} | {lab[m]} | {len(cs)} | {np.abs(np.log(rr)).mean():.3f} | {bl[0]:.2f} / {bl[1]:.2f} / {bl[2]:.2f} | {rr.min():.2f} | "
                     f"{rr.max():.2f} | {int(((rr <= 1.5) & (rr >= 1 / 1.5)).sum())} | {int((rr > 1.5).sum())} | {int((rr < 1 / 1.5).sum())} | "
                     f"{pc(float(np.mean([c['share'] for c in cs])))} |")
    return "\n".join(L)


def figure(verd):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    fig, ax = plt.subplots(1, 3, figsize=(21, 6.6), gridspec_kw={"width_ratios": [1.25, 1, 0.8]})
    rows = [(n, l) for n, l, c, g in ROWS if n in V and V[n]["levels"]["week"]]
    rows += [(n, n) for n in sorted(V) if n.startswith("B_") and V[n]["levels"]["week"]]
    y = np.arange(len(rows))[::-1]
    sh = np.array([V[n]["levels"]["week"]["share"] for n, _ in rows])
    lo = np.array([V[n]["levels"]["week"]["ci"][0] for n, _ in rows])
    hi = np.array([V[n]["levels"]["week"]["ci"][1] for n, _ in rows])
    col = ["#e67e22" if n.startswith("B_") else "#444444" if n.startswith("base") else "#c0392b" if n.startswith("stack") else "#2e86c1"
           for n, _ in rows]
    ax[0].barh(y, 100 * sh, xerr=[100 * (sh - lo), 100 * (hi - sh)], color=col, ecolor="#999999", height=0.7)
    ax[0].set_yticks(y)
    ax[0].set_yticklabels([n for n, _ in rows], fontsize=6.5)
    nB = [V[k]["collisions_in_range"] for k in V if k.startswith("B_")]
    ax[0].set_xlabel("collisions detected, % at 1 false alarm per station per week (validation 22-30 Nov)\n"
                     f"blue/grey/red: district 04 screening (n = {V['net_bal']['collisions_in_range']}); "
                     f"orange B_: districts 04+07+12 (n = {nB[0] if nB else 0})")
    ax[0].set_title("Validation: every technique scored (bars = 95% interval)", fontsize=10)
    if R:
        lab = {"final": ("NEXT score", "#c0392b"), "gb": ("base booster score", "#444444"), "net": ("network alone", "#2e86c1"),
               "r1": ("rule R1", "#27ae60")}
        for key, (l, c) in lab.items():
            p = os.path.join(WORK, f"testcurve_{key}.csv")
            if not os.path.exists(p):
                continue
            cv = pd.read_csv(p)
            cv = cv[cv.k.astype(str) == "1"].sort_values("fa_rate")
            ax[1].plot(cv.fa_rate, 100 * cv.share, color=c, lw=1.4, label=l + " (fixed threshold swept, k = 1)")
        pts = {"final": ("NEXT, frozen (" + R["detectors"]["final"]["method"] + ")", "#c0392b", "o"),
               "gb_base_thresholds": ("base booster, its frozen thresholds", "#444444", "s"),
               "gb_same_method": ("base booster, NEXT's threshold method", "#444444", "^")}
        for key, (l, c, mk) in pts.items():
            xs = [R["detectors"][key][lv]["fa_rate"] for lv in LEVELS]
            ys = [100 * R["detectors"][key][lv]["share"] for lv in LEVELS]
            ax[1].plot(xs, ys, mk, color=c, ms=8, mec="k", ls="none", label=l)
        for lv in LEVELS:
            ax[1].axvline(nx.TARGETS[lv], color="#bbbbbb", ls=":", lw=1)
            ax[1].text(nx.TARGETS[lv], 1, f" 1 per {lv}", fontsize=8, color="#777777")
        ax[1].set_xscale("log")
        ax[1].set_xlim(0.01, 4)
        ax[1].set_xlabel("false alarms per station per day obtained (sealed test, 1-14 Dec)")
        ax[1].set_ylabel("collisions detected, %")
        ax[1].set_title(f"Sealed test, districts {R['districts']}: n = {R['collisions_in_range']} collisions", fontsize=10)
        ax[1].legend(fontsize=7, loc="upper left")
        keys = [k for k in ("final", "gb_same_method", "gb_base_thresholds", "final_fixed", "r1_fixed") if k in R["detectors"]]
        w = 0.8 / len(keys)
        cols = {"final": "#c0392b", "gb_same_method": "#888888", "gb_base_thresholds": "#444444", "final_fixed": "#e6b0aa", "r1_fixed": "#27ae60"}
        for i, k in enumerate(keys):
            ax[2].bar(np.arange(3) + i * w, [R["detectors"][k][lv]["fa_over_target"] for lv in LEVELS], w, color=cols[k],
                      label=f"{k} ({R['detectors'][k]['method']})")
        ax[2].axhline(1.0, color="k", lw=1)
        ax[2].axhline(1.5, color="k", lw=1, ls="--")
        ax[2].set_xticks(np.arange(3) + 0.4 - w / 2)
        ax[2].set_xticklabels([f"1 per {lv}" for lv in LEVELS])
        ax[2].set_ylabel("false-alarm rate obtained / target, 1-14 Dec")
        ax[2].set_title("Do the thresholds hold in December? (dashed = 1.5 x)", fontsize=10)
        ax[2].legend(fontsize=7)
    else:
        ax[1].text(0.5, 0.5, "sealed test not opened", ha="center")
    fig.tight_layout()
    fig.savefig(os.path.join(ROOT, "figure.png"), dpi=120)


def b_table():
    names = [k for k in V if k.startswith("B_")]
    if not names:
        return ""
    L = ["| detector | thresholds | day | week | month |", "|---|---|---|---|---|"]
    for k in sorted(names, key=lambda x: ("~" in x, x)):
        lv = V[k]["levels"]
        cell = [f"{pc(lv[x]['share'])} ({lv[x]['fa_rate']:.2f}, k{lv[x]['k']})" if lv[x] else "n/a" for x in LEVELS]
        L.append(f"| `{k}` | {V[k].get('threshold_method', 'fixed')} | {cell[0]} | {cell[1]} | {cell[2]} |")
    return "\n".join(L)


vt, verd = val_table()
VAL_ONLY = "--val" in sys.argv
if VAL_ONLY:
    # validation.md: every variant scored so far, kept or not; no test number
    M = ["# Validation numbers so far (candidate NEXT)", "",
         f"Written {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC by `95_report.py --val` from `work/val.json`. "
         "Nothing here touches 1-14 Dec.", "", NOTES.get("val_head", ""), "",
         "## District 04, 22-30 Nov 2026", "",
         f"{V['net_bal']['collisions_in_range']} collisions in range. Cells: share detected (false-alarm rate obtained per station-day, k) at "
         "1 false alarm per station per day / week / month. Thresholds are set on the same nine days (optimistic). 'kept' follows "
         "plan.md section 3 (week level against the technique's own control); 'not settled' = the paired interval contains 0. "
         "No-skill (other weeks) at the thresholds of `net_bal`: "
         + " / ".join(pc(V["net_bal"]["levels"][x]["base_weeks"]) for x in LEVELS) + ".", "", vt, ""]
    if b_table():
        nb_ = [V[k]["collisions_in_range"] for k in V if k.startswith("B_")][0]
        M += ["## Districts 04+07+12 (stage B)", "", f"{nb_} collisions in range. `gb` = the base's frozen booster; thresholds "
              "'fixed' = one threshold chosen on these days; RM / SN = period-following (plan.md section 11), r chosen on these days.", "",
              b_table(), "", NOTES.get("valb_note", ""), ""]
    if transfer_table():
        M += ["## Do thresholds hold in another period of November? (T5c)", "", transfer_table(), "", NOTES.get("transfer_note", ""), ""]
    M.append(NOTES.get("val_note", ""))
    write_text(os.path.join(ROOT, "validation.md"), "\n".join(M) + "\n")
    print("\n".join(M))
    raise SystemExit
figure(verd)
M = ["# Recent techniques against the boosting baseline: results (candidate NEXT)", ""]
M.append(NOTES.get("head", ""))
if R:
    v, per = verdict_test()
    M += ["## Verdict (sealed test, plan.md section 5)", "", v, ""]
    M.append(NOTES.get("verdict_note", ""))
    M += ["", f"## Sealed test, 1-14 Dec 2026, districts {R['districts']}: {R['collisions_in_range']} collisions in range "
          f"({R['collisions_near']} near a station), {R['clear_measuring_station_days']:.0f} clear measuring station-days", "",
          f"Opened {R['opened']['opened_utc']} UTC (starts of the scoring: {R['opened'].get('starts', 1)}; a start that died before "
          f"saving its scores produced no number); model and thresholds frozen {R['frozen_utc']} UTC (`frozen.json`). "
          "Settings are the validation ones. Intervals: bootstrap by day and by station, the wider one (base's `Ev.boot`).", "",
          test_table(), ""]
    M.append(NOTES.get("test_note", ""))
    mp = os.path.join(WORK, "mechanism.json")
    if os.path.exists(mp):
        MJ = read_json(mp)
        M += ["", "### Why the rolling thresholds did not hold (`97_mechanism.py`, measured without labels)", "",
              "RM-7 aims at a fixed rate r of the detector's own alarms per scored station-day, read on the 7 days before. "
              "The table gives the rate it actually produced on the days it was applied to, divided by r.", "",
              "| score | span | day level: all-alarm rate obtained / r aimed (r) | week level | month level |", "|---|---|---|---|---|"]
        for key, lab in (("final", "NEXT"), ("gb_same_method", "base booster score")):
            for span, v in MJ[key].items():
                M.append(f"| {lab} | {span} | " + " | ".join(f"{v[lv]['obtained_over_aimed']:.2f} ({v[lv]['r_aimed']:.3f})" for lv in LEVELS) + " |")
        M += ["", NOTES.get("mechanism_note", "")]
M += ["", "## Validation, 22-30 Nov 2026, district 04: screening of every technique", "",
      f"{V['net_bal']['collisions_in_range']} collisions in range. Cells: share detected (false-alarm rate obtained per station-day, k). "
      "Thresholds are set on the same nine days, so these numbers are optimistic. 'kept' follows plan.md section 3 (week level, "
      "against the technique's own control); 'not settled' = the paired interval contains 0.", "", vt, ""]
M.append(NOTES.get("val_note", ""))
if b_table():
    nb_ = [V[k]["collisions_in_range"] for k in V if k.startswith("B_")][0]
    M += ["", "## Validation, 22-30 Nov 2026, districts 04+07+12 (stage B)", "",
          f"{nb_} collisions in range. `gb` = the base's frozen booster; thresholds 'fixed' = one threshold chosen on these days; "
          "RM / SN = period-following (plan.md section 11), r chosen on these days.", "", b_table(), "", NOTES.get("valb_note", ""), ""]
if transfer_table():
    M += ["", "## Do thresholds hold in another period of November? (T5c, `47_transfer.py`)", "", transfer_table(), "",
          NOTES.get("transfer_note", ""), ""]
if TP:
    M += ["", "## Throughput on this CPU", "", "| what | value |", "|---|---|"] + [f"| {k.replace('_', ' ')} | {v} |" for k, v in TP.items()]
M.append("")
M.append(NOTES.get("tail", ""))
write_text(os.path.join(ROOT, "results.md"), "\n".join(M) + "\n")
print("\n".join(M)[:6000])
