"""Section "GPU round" of results.md from the files the Colab run produced (colab/out_gpu/). No number is computed
here; all are read from results_sealed.json, freeze.json and, when present, results_queue10.json."""
import json
import os

from common import ROOT, write_text

G = os.path.join(ROOT, "colab", "out_gpu")
R = json.load(open(os.path.join(G, "results_sealed.json"), encoding="utf-8"))
F = json.load(open(os.path.join(G, "freeze.json"), encoding="utf-8"))
LV = ("day", "week", "month")
pc = lambda x, d=1: f"{100 * x:.{d}f}%"
n = R["n"]
L = ["## GPU round: sealed July 2024 (`colab/xt_gpu.py`, run on a Colab T4 by the main agent; files in `colab/out_gpu/`)\n",
     f"Frozen on November at {F['frozen_at_utc']} UTC (`freeze.json`), July opened once at {R['opened_at_utc']} UTC; "
     f"run time {R['minutes']:.0f} minutes. July 2024: {n['collisions_logged']} collisions logged, "
     f"**{n['collisions_in_range']} in range**, {n['sensor_days']:.0f} sensor-days. Same preparation, split and "
     f"definitions as above. Booster = XGBoost on the same inputs (the December model was LightGBM). Network = "
     f"temporal convolution over 9 stations x 90 minutes, multiple-instance bags, focal loss, hard-negative mining; "
     f"round {F['network_round']} of 3 was kept (November weekly level after rounds 1/2/3: see the log; the second "
     f"mining round collapsed). Stack = {1 - F['stack']['w_network']:.2f} x booster + {F['stack']['w_network']:.2f} x "
     f"network (standardized scores), weight chosen on November. November weekly shares: "
     + ", ".join(f"{k} {pc(v)}" for k, v in F["val_weekly_share"].items()) + ".\n",
     "| model | 1 per sensor per day | per week | per month | week: no skill a2 | week minus booster, paired (interval) |",
     "|---|---|---|---|---|---|"]
for m, t in R["levels"].items():
    cells = [f"{pc(t[l]['col']['share'])} ({100 * t[l]['col']['ci_day'][0]:.1f}-{100 * t[l]['col']['ci_day'][1]:.1f}); "
             f"false {t[l]['rates']['fa_rate']:.3f}, strict {t[l]['rates']['strict_rate']:.3f}" for l in LV]
    mb = t["week"].get("minus_booster")
    L.append(f"| {m} | {cells[0]} | {cells[1]} | {cells[2]} | {pc(t['week']['col']['a2'])} | "
             + ("" if not mb else f"{100 * mb[0]:+.1f} ({100 * mb[1]:.1f} to {100 * mb[2]:.1f})") + " |")
L.append("")
L.append("Share found = in-range collisions with an alarm from 15 min before to 30 min after the log (interval by "
         "day); false = alarms with no incident within 3 km and 90 min per sensor per day; strict = alarms with no "
         "collision within 800 m and 30 min.\n")
L.append("**High-precision tiers on July** (settings frozen on November; \"not reached\" = no November setting with "
         "100 events reached the target, the highest-precision setting was frozen instead). `queue10` of this run is "
         "void (pairing bug) and is not shown.\n")
L.append("| model | tier | reached on November (November precision) | July events (per day) | July precision (interval) | chance | logged collisions matched | delay quartiles, min |")
L.append("|---|---|---|---|---|---|---|---|")
for m, t in R["tiers"].items():
    seen = set()
    for tn, e in t.items():
        d = tn.rsplit("_", 1)[0]
        if d == "queue10":
            continue
        o, st = e["july"], e["setting"]
        key = (d, st["th"], st["k"])
        tag = tn if key not in seen else tn + " (same setting as above)"
        seen.add(key)
        dq = o.get(f"delay_{d}")
        L.append(f"| {m} | {tag} | {'yes' if st['reached'] else '**no**'} ({pc(st['val_prec'])}) | {o['events']} "
                 f"({o['events_per_day']:.1f}) | **{pc(o['prec_' + d])}** ({100 * o['ci_' + d][0]:.0f}-{100 * o['ci_' + d][1]:.0f}) | "
                 f"{pc(o['chance_' + d])} | {pc(o['found_col_' + d], 2)} | "
                 + (f"{dq[0]:.0f} / {dq[1]:.0f} / {dq[2]:.0f}" if dq else "n/a") + " |")
L.append("")
qp = os.path.join(G, "results_queue10.json")
if os.path.exists(qp):
    Q = json.load(open(qp, encoding="utf-8"))
    L.append("**Repaired `queue10` tier** (`colab/xt_gpu2.py`; thresholds chosen again on November; a second look at "
             "July for this tier only):\n")
    L.append("| model | tier | reached on November (November precision) | July events (per day) | July precision (interval) | chance | logged incidents matched |")
    L.append("|---|---|---|---|---|---|---|")
    for m, t in Q["tiers"].items():
        for tn, e in t.items():
            o, st = e["july"], e["setting"]
            L.append(f"| {m} | {tn} | {'yes' if st['reached'] else '**no**'} ({pc(st['val_prec'])}) | {o['events']} "
                     f"({o['events_per_day']:.1f}) | **{pc(o['prec_queue10'])}** ({100 * o['ci_queue10'][0]:.0f}-"
                     f"{100 * o['ci_queue10'][1]:.0f}) | {pc(o['chance_queue10'])} | {pc(o['found_inc_queue10'], 2)} |")
    L.append("")
else:
    L.append("The repaired `queue10` tier (`colab/xt_gpu2.py`) had not reached this folder when this was written.\n")
w, b = R["levels"]["stack"], R["levels"]["booster"]
L.append("**Reading.**")
L.append(f"- The booster repeats on a second sealed month: July {pc(b['day']['col']['share'])} / {pc(b['week']['col']['share'])} / "
         f"{pc(b['month']['col']['share'])} against December 31.4% / 22.5% / 14.9% (other software, same inputs).")
L.append(f"- The corridor network alone does not beat the booster (weekly {pc(R['levels']['network']['week']['col']['share'])}); "
         f"the **stack does, by a little and reliably**: {pc(w['day']['col']['share'])} / {pc(w['week']['col']['share'])} / "
         f"{pc(w['month']['col']['share'])}, weekly +{100 * w['week']['minus_booster'][0]:.1f} points "
         f"(interval {100 * w['week']['minus_booster'][1]:.1f} to {100 * w['week']['minus_booster'][2]:.1f}).")
L.append("- High precision is unchanged in kind: 90% is still not reached; the best tier is the stack's "
         f"{pc(R['tiers']['stack']['any_90']['july']['prec_any'])} (any incident) at "
         f"{R['tiers']['stack']['any_90']['july']['events_per_day']:.1f} events per day, "
         f"{pc(R['tiers']['stack']['any_90']['july']['found_col_any'], 2)} of the logged collisions. The `strict` "
         "definition (a collision within 800 m, same direction, within 30 min) stays under 40% at any setting.")
L.append("- A changed network (more months, bigger corridor, stable mining, three seeds) is a new candidate with its "
         "own sealed month, May 2024: `colab/xt_gpu3.py`. It has no result in this file unless a section says so.\n")
write_text(os.path.join(ROOT, "gpu_notes.md"), "\n".join(L) + "\n")
print("gpu_notes.md written")
