"""Write results.md from runs.json (20_fit.py, 40_topheavy.py), drift.json, drift2.json and feat_time_*.json.
No scoring here.      python 50_report.py"""
import glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = {"day": 1.0, "week": 1.0 / 7.0, "month": 1.0 / 30.4}
LV = ("day", "week", "month")


def jl(name):
    p = os.path.join(HERE, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


R, D, D2 = jl("runs.json"), jl("drift.json"), jl("drift2.json")
cpu, steps = {}, 0
for p in glob.glob(os.path.join(HERE, "feat_time_d*.json")):
    j = json.load(open(p))
    steps += j["station_steps"]
    for k, v in j["cpu_seconds"].items():
        cpu[k] = cpu.get(k, 0) + v
us = {k: 1e6 * v / steps for k, v in cpu.items()} if steps else {}
DESC = {"BASE": "base booster refit (groups A B C E F, 188 inputs)", "Q": "+ Q fundamental diagram", "H": "+ H change point",
        "S": "+ S shock wave", "R": "+ R recurrent part removed", "ALLX": "+ Q H S R together",
        "LGB_LL": "LightGBM, log loss, base inputs", "LGB_TPa": "LightGBM, soft top-push lam 1.0 (trees 101-200)",
        "LGB_TPb": "LightGBM, soft top-push lam 0.5 (trees 101-200)"}


def cost(name):
    if name in ("Q", "H", "S", "R"):
        return f"{us.get(name, float('nan')):.2f}"
    if name == "ALLX":
        return f"{sum(us.get(k, 0) for k in 'QHSR'):.2f}"
    return ""


def pc(x):
    return f"{100 * x:.1f}"


def diff(e, key):
    if key not in e:
        return ["", "", ""]
    out = []
    for lv in LV:
        d = e[key].get(lv)
        if d is None:
            out.append("")
            continue
        star = " **above 0**" if d["ci"][0] > 0 else (" **below 0**" if d["ci"][1] < 0 else "")
        out.append(f"{100 * d['diff']:+.1f} ({100 * d['ci'][0]:+.1f} to {100 * d['ci'][1]:+.1f}){star}")
    return out


L = ["# Results on validation (22-30 Nov 2026, districts 4, 7, 12)", "",
     "Written by `50_report.py` from `runs.json`, `drift.json`, `drift2.json`, `feat_time_d*.json`. No December row was read.",
     "Share = collisions in range with an alarm on a near station in the window, at the threshold chosen on the same nine",
     "days by the base's rule (most collisions with false-alarm rate <= target). Paired difference = candidate minus",
     "reference per collision, each at its own threshold; interval = wider of the bootstrap by day and by station",
     "(2000 resamples). The false-alarm rate obtained is in brackets (per station per day).", ""]
if R:
    n = next(iter(R.values()))
    L += [f"Train rows {R.get('BASE', n).get('rows', '?')} (positive {R.get('BASE', n).get('positives', '?')}); 522 collisions in range.", "",
          "## 1. New input groups added to the base booster", "",
          "| variant | inputs | 1 per day | 1 per week | 1 per month | minus base: day | week | month | CPU microseconds per station-step |",
          "|---|---|---|---|---|---|---|---|---|"]
    for name in ("BASE", "Q", "H", "S", "R", "ALLX"):
        if name not in R:
            L.append(f"| `{name}` {DESC[name]} | not run | | | | | | | |")
            continue
        e = R[name]
        sh = [f"{pc(e['levels'][lv]['share'])}% ({e['levels'][lv]['fa_rate']:.3f})" if lv in e["levels"] else "n/a" for lv in LV]
        d = diff(e, "minus_BASE")
        L.append(f"| `{name}` {DESC[name]} | {e['inputs']} | {sh[0]} | {sh[1]} | {sh[2]} | {d[0]} | {d[1]} | {d[2]} | {cost(name)} |")
    extra = [k for k in R if k not in DESC]
    for name in extra:
        e = R[name]
        sh = [f"{pc(e['levels'][lv]['share'])}% ({e['levels'][lv]['fa_rate']:.3f})" if lv in e["levels"] else "n/a" for lv in LV]
        d = diff(e, "minus_BASE")
        L.append(f"| `{name}` {e.get('note', '')} | {e.get('inputs', '')} | {sh[0]} | {sh[1]} | {sh[2]} | {d[0]} | {d[1]} | {d[2]} | |")
    L += ["", f"Station constants (once per station, from train traffic): {us.get('const', float('nan')):.2f} microseconds per station-step of the span they are fitted on.",
          "CPU = process time of the feature code on one thread / (stations x steps), November, all three districts.", ""]
    if any(k.startswith("LGB") for k in R):
        L += ["## 2. Top-heavy training loss (LightGBM, same rows and inputs as the base)", "",
              "| variant | 1 per day | 1 per week | 1 per month | minus LightGBM log loss: day | week | month | minus base (HistGradientBoosting): day | week | month |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for name in ("LGB_LL", "LGB_TPa", "LGB_TPb"):
            if name not in R:
                continue
            e = R[name]
            sh = [f"{pc(e['levels'][lv]['share'])}% ({e['levels'][lv]['fa_rate']:.3f})" if lv in e["levels"] else "n/a" for lv in LV]
            a, b = diff(e, "minus_LGB_LL"), diff(e, "minus_BASE")
            L.append(f"| `{name}` {DESC[name]} | {sh[0]} | {sh[1]} | {sh[2]} | {a[0]} | {a[1]} | {a[2]} | {b[0]} | {b[1]} | {b[2]} |")
        L.append("")
if D:
    L += ["## 3. Threshold drift inside November (label-free, causal score transforms)", "",
          "Thresholds chosen on the calibration span by the base's rule, applied unchanged to the other spans.",
          "Cell = false-alarm rate obtained / target (1.00 = the budget is kept), then the share detected in brackets.",
          "Spans: `calA` 8-14 Nov, `mid` 15-21 Nov, `hol` 22-30 Nov (Thanksgiving 26 Nov). Detectors not fitted on November.",
          "`none` = raw score; `state_rank` = rank within traffic state over the 7 days before; `budget_tracker` = daily threshold",
          "that flags the calibration share of steps over the 7 days before; `budget_tracker_state` = the same, matched to the",
          "traffic-state mix of the last 24 hours.", ""]
    exps = [("calA", ["mid", "hol"], "A. thresholds from 8-14 Nov (normal week) applied forward"),
            ("hol", ["mid", "calA"], "B. thresholds from 22-30 Nov (holiday week) applied to normal weeks (the December failure, replayed backwards)")]
    for cal, tg, title in exps:
        L += [f"### {title}", "", "| detector | transform | level | on the calibration span | " + " | ".join(f"on `{t}`" for t in tg) + " |",
              "|---|---|---|---|" + "---|" * len(tg)]
        for det in ("R1", "GB17", "PF17"):
            for vn in ("none", "state_rank", "budget_tracker", "budget_tracker_state"):
                for lv in LV:
                    row = (D2 if vn == "budget_tracker_state" else D).get(f"{det}|{cal}|{vn}|{lv}")
                    if row is None:
                        continue
                    cells = [f"{row[s]['fa_rate'] / TARGET[lv]:.2f} ({pc(row[s]['share'])}%)" for s in ["cal"] + tg]
                    L.append(f"| {det} | {vn} | {lv} | " + " | ".join(cells) + " |")
        L.append("")
    # summary: mean absolute log ratio over detectors, levels and target spans
    import math
    L += ["### Summary: how far from the budget (geometric mean of max(ratio, 1/ratio) over 3 detectors x 3 levels x 2 spans; 1.00 = perfect)", "",
          "| transform | A (normal -> later weeks) | B (holiday week -> normal weeks) | worst single ratio A | worst single ratio B |", "|---|---|---|---|---|"]
    for vn in ("none", "state_rank", "budget_tracker", "budget_tracker_state"):
        cells, worst = [], []
        for cal, tg, _ in exps:
            v = []
            for det in ("R1", "GB17", "PF17"):
                for lv in LV:
                    row = (D2 if vn == "budget_tracker_state" else D).get(f"{det}|{cal}|{vn}|{lv}")
                    if row:
                        v += [row[s]["fa_rate"] / TARGET[lv] for s in tg]
            v = [x for x in v if x > 0]
            cells.append(f"{math.exp(sum(abs(math.log(x)) for x in v) / len(v)):.2f}" if v else "not run")
            worst.append(f"{max(v, key=lambda x: abs(math.log(x))):.2f}" if v else "")
        L.append(f"| {vn} | {cells[0]} | {cells[1]} | {worst[0]} | {worst[1]} |")
    L.append("")
    c = [D.get(f"{d}|cpu") for d in ("R1", "GB17", "PF17") if D.get(f"{d}|cpu")]
    if c:
        L.append(f"CPU: state_rank {sum(x['state_rank_us_per_station_step'] for x in c) / len(c):.3f}, budget_tracker "
                 f"{sum(x['budget_tracker_us_per_station_step'] for x in c) / len(c):.3f} microseconds per station-step"
                 + (f", budget_tracker_state {sum(v['us_per_station_step'] for v in D2.values()) / len(D2):.3f}" if D2 else "") + ".")
        L.append("")
notes = os.path.join(HERE, "results_notes.md")
if os.path.exists(notes):
    L.append(open(notes, encoding="utf-8").read())
with open(os.path.join(HERE, "results.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(L) + "\n")
print("results.md written", len(L), "lines")
