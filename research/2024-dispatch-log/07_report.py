"""results.md and figure.png from results.json (sealed December 2024). No choice is made here."""
import json
import os

import numpy as np

from common import ROOT, WORK, TARGETS, write_text

R = json.load(open(os.path.join(ROOT, "results.json"), encoding="utf-8"))
FZ = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
OP = json.load(open(os.path.join(ROOT, "test_opened.json"), encoding="utf-8"))
EXTRA_PATH = os.path.join(ROOT, "results_next.json")
M = R["model"]
D = R["detectors"]
LV = list(TARGETS)
LVN = {"day": "1 per sensor per day", "week": "1 per sensor per week", "month": "1 per sensor per month"}
NAMES = {"GB": "GB (boosting, with usual-value profile)", "GBnf": "GB-nf (boosting, profile-free)",
         "R1": "R1 speed under usual", "R2": "R2 sudden fall (10 min)", "CA": "CA California algorithm"}
# first version, sealed June 2017, 325 Bay Area sensors, crash-report labels (its results.md, read 2026-12-30)
V1 = {"day": (41.3, 30.5, 15.9, 0.81, 2.2), "week": (23.4, 12.0, 3.4, 0.142, 5.9), "month": (15.3, 6.9, 1.3, 0.031, 12.7)}


def pc(x, d=1):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def civ(c):
    return f"{100 * c[0]:.1f}-{100 * c[1]:.1f}"


def cell(o, key="col"):
    s = o[key]
    return f"{pc(s['share'])} ({civ(s['ci_day'])})" if "ci_day" in s else pc(s["share"])


L = []
n = R["n"]
ce = R["ceiling"]
L.append("# Incident detection from PeMS 5-minute sensors, trained on CHP logs (XTraffic 2024): sealed result\n")
L.append(f"Sealed month: **December 2024**, opened once ({OP['opened_at']} machine time) with the model and thresholds "
         f"frozen on November ({FZ['frozen_at']}; `frozen.json`, hash in `test_opened.json`). Train 22 Sep-31 Oct, "
         f"validation November. Definitions and the success rule: `plan.md`. Data: XTraffic, CC BY-NC 4.0, research "
         f"use only. Every number below comes from `06_test.py` -> `results.json` -> `07_report.py`.\n")
L.append(f"- Sensors: {n['sensors_reporting']} mainline sensors with values, 8 districts, {n['days']} days, "
         f"{n['sensor_days']:.0f} sensor-days; {100 * n['clear_sensor_days'] / n['sensor_days']:.0f}% of that time "
         f"has no incident of any type within 3 km and 90 minutes (\"clear\").")
L.append(f"- Collisions logged by CHP in December: {n['collisions_logged']}; with a mainline sensor within 800 m on "
         f"the same route and direction: {n['collisions_with_near_sensor']}; **in range** (that sensor reporting): "
         f"**{n['collisions_in_range']}**. Second-label incidents in range: {n['l2_in_range']}.\n")

w = D[M]["week"]
d_ = D[M]["day"]
vis_w, vis_d = w["visible"]["share"], d_["visible"]["share"]
W1 = vis_w >= 0.5
W2 = w["rates"]["fa_rate"] <= 1.5 / 7
W3 = (w["col"]["share"] >= 2 * w["col"]["a2"]) and (w["col"]["ci_minus_a2_day"][0] > 0)
verdict = "works" if (W1 and W2 and W3) else ("signal, not a usable detector" if W3 else "does not work")
W1d = vis_d >= 0.5
W2d = d_["rates"]["fa_rate"] <= 1.5
W3d = (d_["col"]["share"] >= 2 * d_["col"]["a2"]) and (d_["col"]["ci_minus_a2_day"][0] > 0)
verdict_d = "works" if (W1d and W2d and W3d) else ("signal, not a usable detector" if W3d else "does not work")
L.append("## The short answer\n")
L.append(f"**Verdict by the rule fixed in the plan, at 1 false alarm per sensor per week: {verdict}.** "
         f"(W1 at least half of the visibly slowed collisions found: {pc(vis_w)} -> {'yes' if W1 else 'no'}; "
         f"W2 December rate at most 1.5 per week: {w['rates']['fa_rate'] * 7:.2f} per week -> {'yes' if W2 else 'no'}; "
         f"W3 at least twice no-skill and interval of the difference above 0: {pc(w['col']['share'])} against "
         f"{pc(w['col']['a2'])}, difference interval {civ(w['col']['ci_minus_a2_day'])} points -> "
         f"{'yes' if W3 else 'no'}.)")
L.append(f"At 1 per sensor per day: **{verdict_d}** (W1 {pc(vis_d)}, W2 {d_['rates']['fa_rate']:.2f} per day, W3 "
         f"{pc(d_['col']['share'])} against {pc(d_['col']['a2'])}).\n")
L.append(f"The model is **{NAMES.get(M, M)}**. Wide window = alarm from 15 minutes before to 30 minutes after the "
         f"logged minute; narrow = 0 to 30 minutes after.\n")

L.append("## Main table (December 2024, collisions in range, wide window; 95% interval by day in brackets)\n")
L.append("| | " + " | ".join(f"**{LVN[l]}**" for l in LV) + " |")
L.append("|---|---|---|---|")


def row(label, f):
    L.append(f"| {label} | " + " | ".join(f(l) for l in LV) + " |")


for name in D:
    dn = D[name]
    row(f"**{NAMES.get(name, name)}**: share found", lambda l: cell(dn[l]) if l in dn else "no setting")
    if name == M or name not in ("R1", "R2", "CA"):
        row("- narrow window (0 to +30 min)", lambda l: f"{pc(dn[l]['col']['share0'])} ({civ(dn[l]['col']['ci0_day'])})" if l in dn else "")
        row("- interval by sensor (wide)", lambda l: civ(dn[l]["col"]["ci_sensor"]) if l in dn else "")
    row("- no skill: other weeks (a2) / random times (a1)",
        lambda l: f"{pc(dn[l]['col']['a2'])} / {pc(dn[l]['col']['a1'])}" if l in dn else "")
    row("- false alarms per sensor per day obtained, main definition (interval)",
        lambda l: f"{dn[l]['rates']['fa_rate']:.3f} ({dn[l]['rates']['fa_ci'][0]:.3f}-{dn[l]['rates']['fa_ci'][1]:.3f}); allowed {TARGETS[l]:.3f}" if l in dn else "")
    row("- strict: alarms with no collision within 800 m and 30 min, per sensor per day",
        lambda l: f"{dn[l]['rates']['strict_rate']:.3f}" if l in dn else "")
    row("- alarms; share that matched a near collision",
        lambda l: f"{dn[l]['rates']['alarms']}; {pc(dn[l]['rates']['match_share'])}" if l in dn else "")
    if name == M or name not in ("R1", "R2", "CA"):
        row("- share of the visibly slowed collisions found", lambda l: cell(dn[l], "visible") if l in dn else "")
        row("- second label (any blocking incident in range), same alarms; a2",
            lambda l: f"{cell(dn[l], 'l2')}; {pc(dn[l]['l2']['a2'])}" if l in dn else "")
        row("- minus a2, points (interval by day)",
            lambda l: f"{100 * (dn[l]['col']['share'] - dn[l]['col']['a2']):+.1f} ({civ(dn[l]['col']['ci_minus_a2_day'])})" if l in dn else "")
        for cl in ("R1", "R2", "CA"):
            if f"minus_{cl}" in dn.get("week", {}):
                row(f"- minus {cl}, paired, points (interval)",
                    lambda l: f"{100 * dn[l]['minus_' + cl][0]:+.1f} ({100 * dn[l]['minus_' + cl][1]:.1f} to {100 * dn[l]['minus_' + cl][2]:.1f})" if l in dn and 'minus_' + cl in dn[l] else "")
row("*First version* (June 2017, 325 sensors, crash reports, window -5 to +30): model / rule R1 / a2",
    lambda l: f"{V1[l][0]}% / {V1[l][1]}% / {V1[l][2]}%")
row("*First version*: false alarms per sensor per day (no collision within 3 km and 90 min); alarms matched",
    lambda l: f"{V1[l][3]}; {V1[l][4]}%")
L.append("")
L.append("The two false-alarm definitions differ a lot: the main one forgives any alarm with any logged incident "
         "within 3 km and 90 minutes; the strict one counts every alarm without a collision at that sensor. "
         "The first version's rate sits between the two (collisions only, but 3 km and 90 minutes), and its window "
         "started 5 minutes before the recorded time, not 15: the rows are not like for like.\n")

L.append("## Delay (model, alarm time minus logged minute; alarm time = end of the 5-minute interval)\n")
L.append("| level | found (wide) | quartiles 25 / 50 / 75 min | before the log | -15..-10 | -10..-5 | -5..0 | 0..5 | 5..10 | 10..15 | 15..20 | 20..25 | 25..30 |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for l in LV:
    s = D[M][l]["col"]
    if "delay_q" in s:
        h = s["delay_hist"]
        h = h[:8] + [h[8] + h[9]] if len(h) == 10 else h
        L.append(f"| {l} | {s['det']} | {s['delay_q'][0]:.0f} / {s['delay_q'][1]:.0f} / {s['delay_q'][2]:.0f} | "
                 f"{pc(s['before_log'])} | " + " | ".join(str(x) for x in h) + " |")
L.append("\nLive, a file is public about 8-10 minutes after the end of its interval (seen by the first version); "
         "add that to every delay.\n")

L.append("## Ceiling: how many collisions leave a mark at all\n")
L.append("| mark at a near sensor in the wide window | collisions | same places and clock, other weeks | started in the window | other weeks, started |")
L.append("|---|---|---|---|---|")
for k, lab in (("speed", "speed 20% under usual"), ("any", "speed, occupancy or flow away from usual")):
    c = ce[k]
    L.append(f"| {lab} | {pc(c['visible'])} ({civ(c['visible_ci'])}) | {pc(c['other_weeks_visible'])} | "
             f"{pc(c['started'])} ({civ(c['started_ci'])}) | {pc(c['other_weeks_started'])} |")
L.append("")

L.append("## Apart: rush hour, other hours, day, night (model, wide window; a2 in brackets)\n")
L.append("| group | collisions | " + " | ".join(LV) + " |")
L.append("|---|---|---|---|---|")
for g, lab in (("rush", "rush hour (Mon-Fri 06-10, 15-19)"), ("other_hours", "other hours"), ("day", "day"),
               ("night", "night")):
    L.append(f"| {lab} | {D[M]['week'][g]['n']} | " +
             " | ".join(f"{pc(D[M][l][g]['share'])} ({pc(D[M][l][g]['a2'])})" for l in LV) + " |")
L.append("")
# ---- high-precision level
PP = os.path.join(ROOT, "results_precision.json")
RP = json.load(open(PP, encoding="utf-8")) if os.path.exists(PP) else None
if RP:
    FP = json.load(open(os.path.join(ROOT, "frozen_precision.json"), encoding="utf-8"))
    L.append("## High-precision level (plan addition 3; settings frozen on November, `frozen_precision.json`)\n")
    L.append("Alarm event = alarms on the same route and direction, at most 3 km and 15 minutes apart, merged. "
             "Matched = the highway patrol logged (a) a collision, (b) any incident, on the same route within 3 km, "
             "from 30 minutes before to 60 minutes after the event. Chance = the same events against the log moved "
             "by whole weeks. \"Coverable\" = with a measuring mainline sensor of the route within 3 km.\n")
    any_d = next(iter(RP["settings"].values()))["december"]
    L.append(f"December: {any_d['n_col_logged']} collisions logged in the 8 districts, {any_d['n_col_coverable']} "
             f"coverable; {any_d['n_inc_logged']} incidents of any type, {any_d['n_inc_coverable']} coverable.\n")
    L.append("| setting (score, target) | reached on November? | threshold, k, confirmation | November: events, "
             "precision a / b | **December: alarm events (per day, interval)** | **precision b** (interval); chance | "
             "**precision a** (interval); chance | collisions found: coverable / all logged | incidents found: "
             "coverable / all logged | collisions found, main measure (800 m, -15..+30) | delay to the collision "
             "log, quartiles min (share before the log) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, e in RP["settings"].items():
        st, nv, d = e["setting"], e["november"], e["december"]
        dq = d.get("delay_col_q")
        L.append(f"| {st['score']}, {st['kind']} >= {int(100 * st['target'])}% | "
                 f"{'yes' if st['reached'] else '**no** (highest precision kept)'} | {st['th']:.2f}, {st['k']}, "
                 f"{st['conf']} | {nv['events']}, {pc(nv['prec_a'])} / {pc(nv['prec_b'])} | {d['events']} "
                 f"({d['events_per_day']:.1f}; {d['events_per_day_ci'][0]:.1f}-{d['events_per_day_ci'][1]:.1f}) | "
                 f"**{pc(d['prec_b'])}** ({civ(d['prec_b_ci'])}); {pc(d['chance_b'])} | **{pc(d['prec_a'])}** "
                 f"({civ(d['prec_a_ci'])}); {pc(d['chance_a'])} | {pc(d['found_col_coverable'], 2)} / "
                 f"{pc(d['found_col_all'], 2)} | {pc(d['found_inc_coverable'], 2)} / {pc(d['found_inc_all'], 2)} | "
                 f"{pc(d['main_share'], 2)} | "
                 + (f"{dq[0]:.0f} / {dq[1]:.0f} / {dq[2]:.0f} ({pc(d['delay_col_before_log'], 0)})" if dq else "n/a") + " |")
    L.append("")
    if "false_tally" in RP:
        L.append("False events of the strictest GB level in December, 30 drawn with a fixed seed, mechanical first "
                 "class (each one is printed in `false_events.md`):\n")
        L.append("| class | events of 30 |")
        L.append("|---|---|")
        for k, v in sorted(RP["false_tally"].items(), key=lambda kv: -kv[1]):
            L.append(f"| {k} | {v} |")
        L.append("")
    cvp = RP["curves"].get("GB_plain", [])
    if cvp:
        L.append("Precision against recall, GB, plain threshold (k = 1, no confirmation), December:\n")
        L.append("| threshold | alarm events per day | precision b | chance b | precision a | chance a | collisions "
                 "found (coverable) | incidents found (coverable) |")
        L.append("|---|---|---|---|---|---|---|---|")
        for r in cvp:
            L.append(f"| {r['th']:.2f} | {r['events_per_day']:.1f} | {pc(r['prec_b'])} | {pc(r['chance_b'])} | "
                     f"{pc(r['prec_a'])} | {pc(r['chance_a'])} | {pc(r['found_col_coverable'], 2)} | "
                     f"{pc(r['found_inc_coverable'], 2)} |")
        L.append("")
write_text(os.path.join(WORK, "results_auto.md"), "\n".join(L) + "\n")

# ---- figure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, (ax, ax2) = plt.subplots(1, 2, figsize=(17, 6.4), dpi=120)
colors = {"GB": "#c0392b", "GBnf": "#e67e22", "R1": "#2980b9", "R2": "#27ae60", "CA": "#8e44ad"}
for name, cv in R["curves"].items():
    cv = np.array(cv)
    cv = cv[np.argsort(cv[:, 1])]
    ok = cv[:, 1] > 0
    ax.plot(cv[ok, 1], 100 * cv[ok, 3], "-" if name != "CA" else "o-", ms=3, color=colors.get(name), lw=2 if name == M else 1.3,
            label=NAMES.get(name, name))
    if name == M:
        ax.plot(cv[ok, 1], 100 * cv[ok, 5], "--", color="#555555", lw=1.2, label="no skill: model alarms, other weeks (a2)")
        ax.plot(cv[ok, 1], 100 * cv[ok, 6], ":", color="#555555", lw=1.2, label="no skill: random times (a1)")
        ax.plot(cv[ok, 1], 100 * cv[ok, 4], "-", color=colors.get(name), lw=0.9, alpha=0.5, label="model, narrow window (0 to +30 min)")
for l in LV:
    ax.axvline(TARGETS[l], color="#bbbbbb", lw=0.8)
    ax.text(TARGETS[l], 0.985, " " + l, transform=ax.get_xaxis_transform(), ha="left", va="top", fontsize=8, color="#666666")
    if l in D[M]:
        ax.plot(D[M][l]["rates"]["fa_rate"], 100 * D[M][l]["col"]["share"], "s", color=colors.get(M), ms=7, mec="k")
ax.axhline(100 * ce["speed"]["visible"], color="#999999", lw=0.8, ls="-.")
ax.text(ax.get_xlim()[0] if False else 2e-3, 100 * ce["speed"]["visible"] + 0.8, "collisions with speed 20% under usual (ceiling i)", fontsize=8, color="#666666")
ax.set_xscale("log")
ax.set_xlim(1e-3, 5)
ax.set_xlabel("false alarms per sensor per day (no incident of any type within 3 km and 90 min), December 2024")
ax.set_ylabel("share of in-range collisions found, -15 to +30 min of the CHP log (%)")
ax.set_title("Sealed December 2024, XTraffic: collisions found against false alarms (squares = frozen thresholds)", fontsize=10)
ax.grid(alpha=0.3, which="both")
ax.legend(fontsize=8, loc="upper left")
if RP and RP["curves"].get("GB_plain"):
    for key, ls, lab in (("GB_plain", "-", "GB, plain threshold"), ("GB_family", "--", "GB, with the confirmation of the 80% setting"),
                         ("GBnf_plain", ":", "GB-nf (profile-free), plain threshold")):
        pts = RP["curves"].get(key)
        if not pts:
            continue
        x = [100 * r["found_col_coverable"] for r in pts]
        ax2.plot(x, [100 * r["prec_b"] for r in pts], ls, color="#c0392b", lw=1.8, label=f"{lab}: any incident (b)")
        ax2.plot(x, [100 * r["prec_a"] for r in pts], ls, color="#2980b9", lw=1.8, label=f"{lab}: collision (a)")
        if key == "GB_plain":
            ax2.plot(x, [100 * r["chance_b"] for r in pts], "-", color="#999999", lw=1, label="chance (log moved by whole weeks): any incident")
            ax2.plot(x, [100 * r["chance_a"] for r in pts], "-", color="#cccccc", lw=1, label="chance: collision")
    for name, e in RP["settings"].items():
        if e["setting"]["score"] == "GB" and e["setting"]["kind"] == "b":
            d = e["december"]
            ax2.plot(100 * d["found_col_coverable"], 100 * d["prec_b"], "s", color="#c0392b", mec="k", ms=7)
            ax2.annotate(f"{int(100 * e['setting']['target'])}%", (100 * d["found_col_coverable"], 100 * d["prec_b"]),
                         textcoords="offset points", xytext=(5, 5), fontsize=8)
    for y in (70, 80, 90):
        ax2.axhline(y, color="#dddddd", lw=0.8)
    ax2.set_xscale("log")
    ax2.set_ylim(0, 100)
    ax2.set_xlabel("share of coverable collisions matched by an alarm event (%), log scale")
    ax2.set_ylabel("precision: share of alarm events with a logged incident (same route, 3 km, -30..+60 min) (%)")
    ax2.set_title("Precision against recall, December 2024 (squares = settings frozen for 90 / 80 / 70% under b)", fontsize=10)
    ax2.grid(alpha=0.3, which="both")
    ax2.legend(fontsize=7, loc="lower left")
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "figure.png"))
print("\n".join(L))
