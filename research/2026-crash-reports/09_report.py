"""Stage 4c. results.md and figure.png from results.json (written once by 08_test.py), frozen.json, validation.json.
  python 09_report.py"""
import os

import numpy as np

from c26 import ROOT, WORK, TARGETS, read_json, write_text
from ev26 import pct, ci_txt

V17 = {"GB17": {"day": 0.413, "week": 0.234, "month": 0.153}, "PF17": {"day": 0.416, "week": 0.249, "month": 0.150}}
SHORT = {"NEW": "**New model (2026)**", "NEWLIVE": "New model without lane inputs (the one that runs live)", "R1": "Classic rule R1 (speed under usual)",
         "R2": "Classic rule R2 (10-min fall, downstream not falling)", "CA": "California algorithm (occupancy up/down)",
         "GB17": "2017 profile model, thresholds re-set on Nov 2026", "PF17": "2017 profile-free model, thresholds re-set on Nov 2026",
         "GB17@2017": "2017 profile model, 2017 thresholds as they are", "PF17@2017": "2017 profile-free model, 2017 thresholds as they are"}


def verdicts(R):
    """Success rule of plan.md section 10, per level."""
    out = {}
    for t, target in TARGETS.items():
        new = R["det"]["NEW"]["levels"][t]
        p = R["paired"][t]
        s1 = all(p[n]["ci"][0] > 0 for n in ("R1", "R2", "CA") if n in p)
        s2 = all(p[n]["ci"][0] > 0 for n in ("GB17", "PF17") if n in p)
        s3 = new["fa_rate"] <= 1.5 * target
        s4 = (new["share_on_those"] >= 2 * new["base_weeks"]) and new["diff_weeks_ci"][0] > 0
        out[t] = {"S1": s1, "S2": s2, "S3": s3, "S4": s4, "all": s1 and s2 and s3 and s4}
    return out


def rising(c):
    """The part of a curve from the highest threshold down to the largest false-alarm rate (below that threshold
    runs merge and the number of alarms falls again)."""
    x, y = np.array(c["fa_rate"]), np.array(c["share"])
    m = int(np.argmax(x)) + 1
    return x[:m], y[:m]


def at_rate(c, target):
    """Share read from the curve at exactly this false-alarm rate (interpolated in log rate)."""
    x, y = rising(c)
    o = np.argsort(x)
    x, y = x[o], y[o]
    if target < x[0] or target > x[-1]:
        return np.nan
    return float(np.interp(np.log(target), np.log(np.maximum(x, 1e-9)), y))


def figure(R, suf=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if "hp" in R:
        fig, (ax, ax2) = plt.subplots(1, 2, figsize=(15, 6), gridspec_kw={"width_ratios": [3, 2]})
        cv = [c for c in R["hp"]["curve"] if c["events"]]
        ax2.plot([100 * c["share_found"] for c in cv], [100 * c["precision"] for c in cv], color="#c0392b", lw=2,
                 label="strict: collision within 800 m, -5..+30 min")
        ax2.plot([100 * c["share_found"] for c in cv], [100 * c["precision_wide"] for c in cv], color="#e67e22", lw=1.5, ls="--",
                 label="wide: any crash within 3 km, -30..+60 min")
        for key, d in R["hp"]["levels"].items():
            x = d.get("with_rules")
            if x and x["events"]:
                ax2.plot(100 * x["share_found"], 100 * x["precision"], "o", color="k", ms=7)
                ax2.annotate(f"frozen for {key[1:]}%", (100 * x["share_found"], 100 * x["precision"]), fontsize=8,
                             xytext=(5, 4), textcoords="offset points")
        ax2.axhspan(75, 80, color="#dddddd", alpha=0.6, zorder=0)
        ax2.text(0.3, 77.5, "most the crash file allows (75-80% complete)", fontsize=8, va="center")
        ax2.set_xlabel("Collisions found, % of collisions in range")
        ax2.set_ylabel("Precision of alarm events, %")
        ax2.set_ylim(0, 100)
        ax2.set_title("Precision against share found, score only (line), frozen settings (dots)", fontsize=10)
        ax2.legend(fontsize=8, loc="upper right")
        ax2.grid(alpha=0.25)
    else:
        fig, ax = plt.subplots(figsize=(9, 6))
    style = {"NEW": ("#c0392b", 2.6, "-", "New model (2026 data)"), "GB17": ("#2c3e50", 1.8, "-", "2017 profile model"),
             "PF17": ("#7f8c8d", 1.8, "--", "2017 profile-free model"), "R1": ("#2980b9", 1.3, "-", "Rule R1: speed under usual"),
             "R2": ("#27ae60", 1.3, "-", "Rule R2: sudden fall"), "CA": ("#8e44ad", 1.3, "-", "California algorithm")}
    for n, (c, w, ls, lab) in style.items():
        if n in R["curves"]:
            x, y = rising(R["curves"][n])
            o = np.argsort(x)
            ax.plot(x[o], 100 * y[o], color=c, lw=w, ls=ls, label=lab)
    for i, t in enumerate(TARGETS):
        o = R["det"]["NEW"]["levels"][t]
        ax.plot(o["fa_rate"], 100 * o["share"], "o", color="#c0392b", ms=8, zorder=5)
        ax.plot(o["fa_rate"], 100 * o["base_weeks"], "x", color="k", ms=8, zorder=5,
                label="No skill: new model's alarms on other weeks" if i == 0 else None)
        ax.plot(o["fa_rate"], 100 * o["base_uniform"], "+", color="k", ms=9, zorder=5,
                label="No skill: same number of alarms at random times" if i == 0 else None)
        g = R["det"]["GB17"]["levels"].get(t)
        if g:
            ax.plot(g["fa_rate"], 100 * g["share"], "s", color="#2c3e50", ms=6, zorder=5)
    for t, target in TARGETS.items():
        ax.axvline(target, color="#bbbbbb", lw=0.8, zorder=0)
        ax.text(target, 1.0, f" 1 per {t}", color="#888888", fontsize=8, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(0.01, 5)
    ax.set_ylim(0, None)
    ax.set_xlabel("False alarms per station per day (log scale)")
    ax.set_ylabel("Collisions detected within 30 min, % of collisions in range")
    ax.set_title(f"Sealed test, 1-14 Dec 2026, districts {', '.join(map(str, R['districts']))}: "
                 f"{R['collisions_in_range']} collisions in range\nDots = frozen thresholds (set on 22-30 Nov)", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(ROOT, f"figure{suf}.png"), dpi=140)


def main(suf=""):
    rp = os.path.join(ROOT, f"results{suf}.json")
    if not os.path.exists(rp):
        print("no results json yet")
        return
    R = read_json(rp)
    F = read_json(os.path.join(ROOT, f"frozen{suf}.json"))
    Vd = verdicts(R)
    op = read_json(os.path.join(ROOT, f"test_opened{suf}.json"))
    if suf:
        SHORT["NEW"] = f"**Round-two model ({F['new']['variant']})**"
        SHORT["NEWLIVE"] = "Round-one design (no lanes) refitted on nine districts"
        for n in ("GB17", "PF17"):
            SHORT[n] = SHORT[n].replace("thresholds re-set on Nov 2026", "thresholds re-set on 22-25, 30 Nov 2026")
    L = list(TARGETS)
    new = R["det"]["NEW"]["levels"]
    md = ["# Statewide collision detector, PeMS 5-minute data: sealed test 1-14 December 2026\n" if not suf else
          "# Round two: sealed test, 1-14 December 2026, six districts whose December had not been scored\n",
          f"Opened **once** ({op['opened_utc']}) with the model and thresholds of `frozen{suf}.json` (frozen "
          f"{F['frozen_utc']} UTC). Districts: **{', '.join(map(str, R['districts']))}** ({R['stations']} mainline stations, "
          f"about {R['measuring_station_days_per_day']:.0f} measuring per day). Collisions near a mainline station: "
          f"{R['collisions_near']}; **in range** (a near station was measuring): **{R['collisions_in_range']}**. "
          "Definitions and the rule: `plan.md`. Every number below is written by `08_test.py` / `09_report.py`.\n"]
    allok = all(v["all"] for v in Vd.values())
    some = [t for t, v in Vd.items() if v["all"]]
    verdict = "**Clearly better** (S1-S4 hold at all three levels)" if allok else (
        f"**Better at some levels** (S1-S4 hold at: {', '.join('1 per ' + t for t in some)})" if some
        else "**Not shown to be better** (S1-S4 hold at no level)")
    md += ["## Verdict under the rule fixed in advance (plan section 10)\n", verdict + ".\n",
           "| level | S1 beats every classic rule | S2 beats both 2017 models (thresholds re-set) | S3 false-alarm rate <= 1.5 x target | S4 at least twice no-skill | all |",
           "|---|---|---|---|---|---|"]
    yn = lambda b: "yes" if b else "no"
    for t in L:
        v = Vd[t]
        md.append(f"| 1 per {t} | {yn(v['S1'])} | {yn(v['S2'])} | {yn(v['S3'])} ({new[t]['fa_rate']:.3f} vs "
                  f"{TARGETS[t]:.3f}) | {yn(v['S4'])} ({pct(new[t]['share_on_those'])} vs {pct(new[t]['base_weeks'])}) | **{yn(v['all'])}** |")
    wk = new["week"]
    vd = wk["visible_detected"]
    md += ["", f"Usable collision alarm at the weekly level (at least half of the collisions that visibly change traffic "
           f"are detected): **{yn(vd[0] >= 0.5)}** ({pct(vd[0])}, interval {ci_txt(vd[1])}).\n"]

    md += ["## Main table: share of collisions detected within 30 minutes\n",
           "Intervals: wider of two bootstraps (resampling days; resampling stations), 2000 resamples.\n",
           "| detector | 1 false alarm per station per **day** | per **week** | per **month** |", "|---|---|---|---|"]
    for n in ("NEW", "NEWLIVE", "GB17", "PF17", "R1", "R2", "CA", "GB17@2017", "PF17@2017"):
        if n not in R["det"]:
            continue
        lv = R["det"][n]["levels"]
        md.append(f"| {SHORT[n]} | " + " | ".join(
            (f"{'**' if n == 'NEW' else ''}{pct(lv[t]['share'])}{'**' if n == 'NEW' else ''} ({ci_txt(lv[t]['ci'])}) at "
             f"{lv[t]['fa_rate']:.3f}/day") if t in lv else "n/a" for t in L) + " |")
    md.append("| No skill: the new model's alarms on other weeks (same place and clock) | " + " | ".join(pct(new[t]["base_weeks"]) for t in L) + " |")
    md.append("| No skill: same number of alarms at random times | " + " | ".join(pct(new[t]["base_uniform"]) for t in L) + " |")
    md.append("| New model, false alarms per station per day obtained (interval by day) / allowed | " + " | ".join(
        f"{new[t]['fa_rate']:.3f} ({new[t]['fa_ci'][0]:.3f} to {new[t]['fa_ci'][1]:.3f}) / {TARGETS[t]:.3f}" for t in L) + " |")
    md.append("| New model, median delay after the recorded time, min | " + " | ".join(f"{new[t]['median_delay']:.0f}" for t in L) + " |")
    md.append("| New model, alarms that detect a recorded collision | " + " | ".join(
        f"{new[t]['detecting_alarms']} of {new[t]['alarms']} ({pct(new[t]['detecting_alarms'] / max(new[t]['alarms'], 1))})" for t in L) + " |")
    md.append("| New model, strict rate (every non-detecting alarm per measuring station-day) | " + " | ".join(f"{new[t]['strict_fa_rate']:.3f}" for t in L) + " |")
    md.append("| New model, share of the visibly changed collisions detected | " + " | ".join(
        f"{pct(new[t]['visible_detected'][0])} ({ci_txt(new[t]['visible_detected'][1])})" for t in L) + " |")
    md.append("| First version on June 2017 (325 Bay Area sensors), for reference | 41.3% | 23.4% | 15.3% |")
    md += ["", "## New model minus each comparator (paired over collisions; interval = wider of day and station bootstrap)\n",
           "| comparator | 1 per day | 1 per week | 1 per month |", "|---|---|---|---|"]
    for n in ("R1", "R2", "CA", "GB17", "PF17", "GB17@2017", "PF17@2017", "NEWLIVE"):
        if n not in R["paired"]["week"]:
            continue
        md.append(f"| {SHORT[n]} | " + " | ".join(
            f"{100 * R['paired'][t][n]['diff']:+.1f} ({ci_txt(R['paired'][t][n]['ci'])})" if n in R["paired"][t] else "n/a" for t in L) + " |")
    md += ["", "## Read from the test curves at exactly the allowed rate (not frozen operating points)\n",
           "The frozen thresholds do not give exactly the allowed rates, so the table above compares detectors at "
           "slightly different rates. Here each detector's own test curve (one step over the threshold) is read at "
           "exactly 1 per day / week / month. This uses the test days to place the threshold, so it is a description, "
           "not a result under the rule.\n",
           "| detector | 1 per day | 1 per week | 1 per month |", "|---|---|---|---|"]
    for n in ("NEW", "NEWLIVE", "GB17", "PF17", "R1", "R2", "CA"):
        if n in R["curves"]:
            md.append(f"| {SHORT[n]} | " + " | ".join(pct(at_rate(R["curves"][n], TARGETS[t])) for t in L) + " |")
    md += ["", "The 2017 thresholds as they are gave these false-alarm rates in December 2026 (allowed 1.000 / 0.143 / 0.033): " +
           "; ".join(f"{SHORT[n].split(',')[0]}: " + " / ".join(f"{R['det'][n]['levels'][t]['fa_rate']:.3f}" for t in L)
                     for n in ("GB17@2017", "PF17@2017")) + ".\n"]

    md += ["## Ceiling: collisions that visibly change traffic (window: 5 min before to 30 min after)\n",
           "Signs: speed <= 0.8 x usual; occupancy >= 1.5 x usual and 0.03 above; flow <= 0.7 x usual. 'Other weeks' = "
           "same place and clock, 7 days earlier or later.\n",
           "| where | sign | collisions with the sign (interval) | other weeks | sign started in the window | other weeks |", "|---|---|---|---|---|---|"]
    for key, c in R["ceiling"].items():
        s, k = key.split("|")
        md.append(f"| {s.replace('_', ' ')} | {k} | {pct(c['now'])} ({ci_txt(c['ci'])}) | {pct(c['other_weeks'])} | "
                  f"{pct(c['started'])} | {pct(c['started_other_weeks'])} |")
    c = R["ceiling"]["nearest|any"]
    md += ["", "Any sign at the nearest station, by group (other weeks): " + "; ".join(
        f"{g} {pct(c[g][0])} ({pct(c[g][1])})" for g in ("rush", "other", "day", "night")) + ".\n"]

    md += ["## New model by time of day (no skill, other weeks, in brackets)\n",
           f"Collisions: rush hour {R['groups']['rush']}, other hours {R['groups']['other']}, day {R['groups']['day']}, night {R['groups']['night']}.\n",
           "| group | 1 per day | 1 per week | 1 per month |", "|---|---|---|---|"]
    for g in ("rush", "other", "day", "night"):
        md.append(f"| {g} | " + " | ".join(
            f"{pct(new[t]['groups'][g]['share'])} ({ci_txt(new[t]['groups'][g]['ci'])}) [{pct(new[t]['groups'][g]['base_weeks'])}]" for t in L) + " |")
    md += ["", "## By district (district of the nearest station)\n",
           "| district | collisions in range | 1 per day: share [other weeks] at rate | 1 per week | 1 per month | 2017 profile model (re-set), 1 per week |", "|---|---|---|---|---|---|"]
    for d in R["districts"]:
        cells = []
        for t in L:
            x = new[t]["districts"][str(d)]
            cells.append(f"{pct(x['share'])} [{pct(x['base_weeks'])}] at {x['fa_rate']:.3f}")
        g = R["det"]["GB17"]["levels"]["week"]["districts"][str(d)]
        md.append(f"| {d} | {new['week']['districts'][str(d)]['n']} | " + " | ".join(cells) + f" | {pct(g['share'])} at {g['fa_rate']:.3f} |")
    md += ["", "## Validation against test (new model)\n", "| level | validation 22-30 Nov: share at rate | test 1-14 Dec: share at rate |", "|---|---|---|"]
    for t in L:
        md.append(f"| 1 per {t} | {pct(new[t]['val_share'])} at {new[t]['val_fa_rate']:.3f} | {pct(new[t]['share'])} at {new[t]['fa_rate']:.3f} |")
    if "hp" in R:
        md += ["", "## High-precision (\"confirmed\") level: alarm events on the six test districts\n",
               "An event = confirmed alarms on the same route and direction within 2 miles and 15 minutes. Strict: a recorded "
               "freeway collision within 800 m, alarm from 5 min before to 30 min after its recorded time. Wide: any recorded "
               "crash within 3 km, alarm from 30 min before to 60 min after. Thresholds and rules were set on 22-25 and 30 Nov "
               "(`hp_validation.md`). Intervals: wider of exact binomial and bootstrap over days.\n",
               "| target (validation) | setting | events (per day) | strict precision (interval) | wide precision (interval) | share of in-range collisions found (interval) | median delay, min |",
               "|---|---|---|---|---|---|---|"]
        for key, d in R["hp"]["levels"].items():
            for tag, lab in (("with_rules", "with confirmation rules"), ("score_only", "score only")):
                x = d.get(tag)
                if not x:
                    md.append(f"| {key[1:]}% | {lab}: **not reached on validation, nothing frozen** | | | | | |")
                    continue
                st = x["setting"]
                rl = ", ".join(f"{a}={b}" for a, b in st["rule"].items() if b is not None) or "none"
                if x["events"] == 0:
                    md.append(f"| {key[1:]}% | {lab}: score >= {st['th']:.2f}, k={st['k']}, rules {rl} | 0 | n/a | n/a | 0% | |")
                    continue
                md.append(f"| {key[1:]}% (validation {pct(st['val_precision'], 0)}, {st['val_events']} events) | {lab}: score >= {st['th']:.2f}, k={st['k']}, rules {rl} | "
                          f"{x['events']} ({x['events_per_day']:.1f}) | **{pct(x['precision'], 0)}** ({ci_txt(x['precision_ci'], 0)}) | "
                          f"{pct(x['precision_wide'], 0)} ({ci_txt(x['precision_wide_ci'], 0)}) | {pct(x['share_found'])} "
                          f"({ci_txt(x['share_found_ci'])}) | {x['median_delay']:.0f} |")
        md += ["", "Score only, one step, over thresholds (the curve of the figure's right panel):\n",
               "| threshold | events per day | strict precision | wide precision | share of collisions found |", "|---|---|---|---|---|"]
        for c in R["hp"]["curve"][::4]:
            if c["events"]:
                md.append(f"| {c['th']:.2f} | {c['events_per_day']:.1f} | {pct(c['precision'], 0)} | {pct(c['precision_wide'], 0)} | {pct(c['share_found'])} |")
    if "all_nine" in R:
        a9 = R["all_nine"]
        md += ["", f"## All nine districts together (partly seen: districts 4, 7, 12 were opened in round one), {a9['collisions_in_range']} collisions in range\n",
               "| detector | 1 per day | 1 per week | 1 per month |", "|---|---|---|---|"]
        for n, lv in a9["det"].items():
            md.append(f"| {SHORT.get(n, n)} | " + " | ".join(f"{pct(lv[t]['share'])} ({ci_txt(lv[t]['ci'])}) at {lv[t]['fa_rate']:.3f}/day" for t in L) + " |")
    extra = os.path.join(ROOT, f"results{suf}_notes.md")
    if os.path.exists(extra):
        md += ["", open(extra, encoding="utf-8").read()]
    write_text(os.path.join(ROOT, f"results{suf}.md"), "\n".join(md) + "\n")
    figure(R, suf)
    print("\n".join(md[:40]))


if __name__ == "__main__":
    import sys
    main("2" if "--r2" in sys.argv else "")
