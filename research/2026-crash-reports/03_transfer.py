"""Stage 2. Transfer check: the frozen 2017 models on NOVEMBER 2026 (plan.md section 6). Never touches December.

  python 03_transfer.py        scores the districts whose November is complete, writes transfer.md / transfer.json"""
import os
import sys
import time

import numpy as np

from c26 import ROOT, WORK, TARGETS, LEAD, SPANS, DAY, write_text, write_json, read_json, span_idx, threshold_grid
from ev26 import Ev, complete_districts, op_summary, pct, ci_txt
from m17 import score_days, load_scores

JUNE17 = {"GB17": {"day": 0.413, "week": 0.234, "month": 0.153}, "PF17": {"day": 0.416, "week": 0.249, "month": 0.150},
          "R1": {"day": 0.305, "week": 0.120, "month": 0.069}}
LABEL = {"GB17": "2017 profile model (GB)", "PF17": "2017 profile-free model (PFff)", "R1": "classic rule R1"}
f1 = read_json(os.path.join(ROOT, "v1", "frozen.json"))["detectors"]
f2 = read_json(os.path.join(ROOT, "v1", "frozen_live.json"))["levels"]
TH17 = {"GB17": f1["GB"], "PF17": f2, "R1": f1["R1"]}

dists = complete_districts("nov")
if len(sys.argv) > 1:
    dists = [d for d in dists if d in [int(x) for x in sys.argv[1:]]]
print("districts with a complete November:", dists, flush=True)
score_days(["GB17", "PF17", "R1"], 0, 30, dists)
J = {"districts": dists, "built_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "a": {}, "b": {}}

# ---- (a) 2017 thresholds as they are, all of November
ev = Ev("nov", dists)
md = ["# Transfer check: the frozen 2017 models on November 2026\n",
      f"Built {J['built_utc']} UTC. Districts with a complete November so far: **{', '.join(map(str, dists))}** "
      f"({int(ev.cols.sum())} mainline stations, {ev.clear_days / 30:.0f} measuring-and-clear station-days per day). "
      "Models, code and thresholds of the first version, unchanged (`v1/`). The profile model gets the rolling "
      "usual speed of `plan.md` section 3 (three other weeks) instead of its four-month 2017 profile. "
      "Stations are scored only where % observed >= 50. December is not touched.\n",
      f"Collisions 1-30 Nov near a mainline station of these districts (800 m, same route, direction when known): "
      f"{ev.n_near}; **in range** (a near station was measuring): **{ev.nC}**.\n",
      "## (a) 2017 thresholds as they are, 1-30 November 2026\n",
      "| detector | level | false alarms per station per day: obtained (interval) / allowed | detected / in range | share "
      "(interval, wider of day and station bootstrap) | June 2017 share | no skill, other weeks | no skill, uniform | "
      "detected minus other weeks (interval) | median delay, min | alarms that detect a recorded collision | verdict |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for name in ("GB17", "PF17", "R1"):
    Sc = load_scores(name, ev.i0, ev.i1, LEAD, ev.cidx)
    J["a"][name] = {}
    for t, target in TARGETS.items():
        r = ev.evaluate(Sc, TH17[name][t]["th"], TH17[name][t]["k"], detail=True)
        o = op_summary(ev, r)
        holds = (o["fa_rate"] <= 1.5 * target) and (o["share_on_those"] >= 2 * o["base_weeks"]) and o["diff_weeks_ci"][0] > 0
        match = holds and o["ci"][1] >= JUNE17[name][t]
        fail = []
        if o["fa_rate"] > 1.5 * target:
            fail.append("false-alarm rate too high")
        if not (o["share_on_those"] >= 2 * o["base_weeks"] and o["diff_weeks_ci"][0] > 0):
            fail.append("not twice no-skill")
        verdict = "holds and matches 2017" if match else ("holds, below 2017" if holds else "does not hold: " + ", ".join(fail))
        o["verdict"] = verdict
        J["a"][name][t] = o
        md.append(f"| {LABEL[name]} | 1 per {t} | {o['fa_rate']:.3f} ({o['fa_ci'][0]:.3f} to {o['fa_ci'][1]:.3f}) / "
                  f"{target:.3f} | {o['detected']} / {o['n']} | **{pct(o['share'])}** ({ci_txt(o['ci'])}) | "
                  f"{pct(JUNE17[name][t])} | {pct(o['base_weeks'])} | {pct(o['base_uniform'])} | {pct(o['diff_weeks'])} "
                  f"({ci_txt(o['diff_weeks_ci'])}) | {o['median_delay']:.0f} | {o['detecting_alarms']} of {o['alarms']} "
                  f"({pct(o['detecting_alarms'] / max(o['alarms'], 1))}) | {verdict} |")
    del Sc

# ---- (b) thresholds set again on 1-21 Nov, applied to 22-30 Nov
evt, evv = Ev("train", dists), Ev("val", dists)
md += ["", "## (b) Same scores, thresholds set again on 1-21 Nov 2026 and applied to 22-30 Nov 2026\n",
       f"This compares the detectors at (nearly) equal false-alarm rates. Collisions in range on 22-30 Nov: {evv.nC}. "
       "Thanksgiving (26-27 Nov) is inside these nine days.\n",
       "| detector | level | rate obtained 22-30 Nov (allowed) | detected / in range | share (interval) | no skill, "
       "other weeks | detected minus other weeks (interval) | median delay, min |", "|---|---|---|---|---|---|---|---|"]
dets = {}
for name in ("GB17", "PF17", "R1"):
    St = load_scores(name, evt.i0, evt.i1, LEAD, evt.cidx)
    ch = Ev.choose(evt.curve(St, grid=threshold_grid(St[LEAD:][evt.meas], n=70)))
    del St
    Sv = load_scores(name, evv.i0, evv.i1, LEAD, evv.cidx)
    J["b"][name] = {}
    for t, target in TARGETS.items():
        r = evv.evaluate(Sv, ch[t]["th"], ch[t]["k"], detail=True)
        o = op_summary(evv, r)
        dets[name, t] = r["det"]
        J["b"][name][t] = o
        md.append(f"| {LABEL[name]} | 1 per {t} | {o['fa_rate']:.3f} ({target:.3f}) | {o['detected']} / {o['n']} | "
                  f"**{pct(o['share'])}** ({ci_txt(o['ci'])}) | {pct(o['base_weeks'])} | {pct(o['diff_weeks'])} "
                  f"({ci_txt(o['diff_weeks_ci'])}) | {o['median_delay']:.0f} |")
    del Sv
md += ["", "Paired difference, 2017 model minus R1, 22-30 Nov (interval): " + "; ".join(
    f"{n} 1 per {t}: {pct(m)} ({ci_txt(w)})" for n in ("GB17", "PF17") for t in TARGETS
    for m, _, _, w in [evv.boot(dets[n, t].astype(float) - dets["R1", t])]) + ".", ""]

# ---- per district, (a)
if len(dists) > 1:
    md += ["## (a) by district of the nearest station, 2017 profile-free model\n",
           "| district | collisions in range | 1 per day | 1 per week | 1 per month |", "|---|---|---|---|---|"]
    Sc = load_scores("PF17", ev.i0, ev.i1, LEAD, ev.cidx)
    rr = {t: ev.evaluate(Sc, TH17["PF17"][t]["th"], TH17["PF17"][t]["k"], detail=True) for t in TARGETS}
    for d in dists:
        sel = ev.district == d
        md.append(f"| {d} | {int(sel.sum())} | " + " | ".join(
            f"{pct(rr[t]['det'][sel].mean())} (other weeks {pct(np.nanmean(rr[t]['base_weeks'][sel]))})" for t in TARGETS) + " |")
    md.append("")
write_json(os.path.join(ROOT, "transfer.json"), J)
write_text(os.path.join(ROOT, "transfer.md"), "\n".join(md))
print("\n".join(md))
