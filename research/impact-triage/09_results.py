"""Assemble results.md from the json files of the steps and the hand-written parts work/summary.md, work/notmeasured.md.

  python 09_results.py"""
import os

import numpy as np
import pandas as pd

import meas
import tr

RK = (("L", "L, log only"), ("P", "P, log + place and clock"), ("Q", "Q, delay already measured"), ("S", "S, P + loops up to t0"),
      ("hindsight", "hindsight (ceiling)"))
F = ("1%", "5%", "10%")


def f3(t, nd=1, pct=True):
    return "-" if t[0] is None or not np.isfinite(t[0]) else meas.fmt(t[0], t[1], t[2], nd, pct)


def rank_md(r, unit="day"):
    L = ["| ranking | top 1% | top 5% | top 10% | incidents a " + unit + " for 50% of delay | for 80% |", "|---|---|---|---|---|---|"]
    for k, lab in RK:
        n = r[k]["per_day_for"]
        L.append(f"| {lab} | " + " | ".join(f3(r[k]["top"][f]) for f in F) + f" | {f3(n['50%'], 1, False)} | {f3(n['80%'], 1, False)} |")
    L.append("")
    L.append("| paired difference (points of all future delay) | top 1% | top 5% | top 10% |")
    L.append("|---|---|---|---|")
    for k in ("L", "P", "Q"):
        L.append(f"| S - {k} | " + " | ".join(f3(r[f'S_minus_{k}'][f]) for f in F) + " |")
    return "\n".join(L)


def class_md(c, thr, unit="day"):
    L = [f"| inputs | precision asked (on CHOOSE) | flagged | precision | recall | flagged a {unit} | share of all future delay |", "|---|---|---|---|---|---|---|"]
    for X in ("L", "P", "S"):
        for lvl in ("0.9", "0.8"):
            v = c[X].get(lvl)
            if v is None:
                L.append(f"| {X} | {int(float(lvl) * 100)}% | not reached on CHOOSE | | | | |")
            else:
                L.append(f"| {X} | {int(float(lvl) * 100)}% | {v['flagged']:.0f} | {f3(v['precision'])} | {f3(v['recall'])} | {f3(v['per_day'], 2, False)} | {f3(v['share_of_delay'])} |")
    return "\n".join(L)


def coverage_md():
    fl = tr.read_json(f"{tr.WORK}/funnel_log.json")
    L = []
    for name, lab in (("COL", "Logged collisions"), ("ALL", "All incident types")):
        O = pd.read_parquet(f"{tr.WORK}/out_{name}.parquet", columns=["district", "elig", "day", "n_st"])
        f = fl[name]
        ent, inc = f["entries_by_district_22Mar_31Dec"], f["incidents_by_district_22Mar_31Dec"]
        L.append(f"**{lab}, 22 Mar-31 Dec 2024** ({f['entries_22Mar_31Dec']:,} entries; {f['entries_with_route_direction_postmile_22Mar_31Dec']:,} "
                 f"with route, direction and postmile; {f['incidents_after_grouping_22Mar_31Dec']:,} incidents after grouping)\n")
        L.append("| district | entries | incidents | on a route and direction with sensors | a station on the stretch | has the sensors at t0 | share of incidents |")
        L.append("|---|---|---|---|---|---|---|")
        tot = [0, 0, 0, 0, 0]
        for d in sorted(int(k) for k in inc):
            m = O.district.values == d
            row = [ent.get(str(d), 0), inc[str(d)], int(m.sum()), int((m & (O.n_st.values >= 1)).sum()), int((m & O.elig.values).sum())]
            tot = [a + b for a, b in zip(tot, row)]
            dl = {0: "no sensor within 15 km", 11: "11 (no 2024 sensor data)"}.get(d, str(d))
            L.append(f"| {dl} | " + " | ".join(f"{v:,}" for v in row) + f" | {100 * row[4] / max(row[1], 1):.0f}% |")
        L.append("| all | " + " | ".join(f"{v:,}" for v in tot) + f" | {100 * tot[4] / tot[1]:.0f}% |")
        e8 = sum(v for k, v in inc.items() if int(k) not in (0, 11))
        L.append(f"\nOf the incidents of the eight districts that have 2024 sensor data: {100 * tot[4] / e8:.0f}%.\n")
    return "\n".join(L)


def choose_md(fz):
    L = []
    for name, lab in (("COL", "Collisions"), ("ALL", "All incident types")):
        s = fz["sets"][name]
        h = s["h"]["10"]
        L.append(f"**{lab}**: FIT {h['n_fit']:,} incidents, CHOOSE {h['n_choose']:,}; major cut {s['major_cut_vehicle_hours']['10']:.0f} vehicle-hours of future "
                 f"delay (major on CHOOSE: {100 * h['major_share_choose']:.1f}%); persistence uses the last {s['chosen']['Q_m']} known step(s).\n")
        L.append("| inputs | regression (leaves / smallest leaf / trees) | classifier | average precision on CHOOSE |")
        L.append("|---|---|---|---|")
        for X in ("L", "P", "S"):
            a, b = s["chosen"][f"{X}_reg"], s["chosen"][f"{X}_clf"]
            L.append(f"| {X} | {a['leaves']} / {a['min_leaf']} / {a['trees']} | {b['leaves']} / {b['min_leaf']} / {b['trees']} | {h['choose'][f'{X}_average_precision']:.3f} |")
        L.append("")
        L.append("| CHOOSE (1 Sep-31 Oct), share of future delay held | top 1% | top 5% | top 10% |")
        L.append("|---|---|---|---|")
        for k, lb in RK:
            L.append(f"| {lb} | " + " | ".join(f3(h["choose"][k]["top"][f]) for f in F) + " |")
        L.append("")
        L.append("| thresholds fixed on CHOOSE | precision asked | score | flagged on CHOOSE | precision | recall |")
        L.append("|---|---|---|---|---|---|")
        for X in ("L", "P", "S"):
            for lvl in ("0.9", "0.8"):
                t = h["thresholds"][X][lvl]
                L.append(f"| {X} | {int(float(lvl) * 100)}% | " + ("not reached | | | |" if t is None else
                         f"{t['threshold']:.3f} | {t['flagged_on_choose']} | {100 * t['precision_on_choose']:.0f}% | {100 * t['recall_on_choose']:.1f}% |"))
        L.append("")
    return "\n".join(L)


def calib_md(c):
    L = ["| predicted probability of major | incidents | mean predicted | observed major |", "|---|---|---|---|"]
    for b in c["probability_bins"]:
        L.append(f"| {b['bin'][0]:.2f}-{b['bin'][1]:.2f} | {b['n']:,} | {100 * b['mean_predicted']:.1f}% | {100 * b['observed']:.1f}% |")
    L.append(f"\nBrier score {c['brier']:.4f} (always saying the base rate: {c['brier_of_the_base_rate']:.4f}).\n")
    L.append("| tenth of the regression score | incidents | exp(predicted log) - 1 | observed mean future delay | observed median |")
    L.append("|---|---|---|---|---|")
    for i, d in enumerate(c["regression_tenths"], 1):
        L.append(f"| {i} | {d['n']:,} | {d['predicted_exp_mean_log']:.0f} | {d['observed_mean']:.0f} | {d['observed_median']:.0f} |")
    return "\n".join(L)


def splits_md(sp):
    L = ["| part of TEST | incidents | share of delay | share of major | L top 5% | P top 5% | Q top 5% | S top 5% | hindsight | S - P | S - Q |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in sp.items():
        r = v["rank"]
        L.append(f"| {k} | {r['n']:,} | {f3(v['share_of_delay'])} | {100 * v['share_of_major']:.0f}% | " +
                 " | ".join(f3(r[x]["top"]["5%"]) for x in ("L", "P", "Q", "S", "hindsight")) +
                 f" | {f3(r['S_minus_P']['5%'])} | {f3(r['S_minus_Q']['5%'])} |")
    L.append("")
    L.append("Shares are taken inside each part (top 5% of the part's incidents, share of the part's delay).\n")
    L.append("| part of TEST | major a day | S at 90%: flagged a day | precision | recall | S at 80%: flagged a day | precision | recall |")
    L.append("|---|---|---|---|---|---|---|---|")
    for k, v in sp.items():
        c = v["class"]
        cells = []
        for lvl in ("0.9", "0.8"):
            x = c["S"].get(lvl)
            cells += ["-", "-", "-"] if x is None else [f3(x["per_day"], 2, False), f3(x["precision"]), f3(x["recall"])]
        L.append(f"| {k} | {c['major_per_day']:.1f} | " + " | ".join(cells) + " |")
    return "\n".join(L)


def new_md(n):
    L = [f"Major incidents on TEST: {n['major']:,}; with no queue visible at t0: {n['major_without_visible_queue']:,} "
         f"({100 * n['major_without_visible_queue'] / n['major']:.0f}%).\n",
         "| share of the major incidents that are inside the ranking's top 5% | queue visible at t0 | no queue visible at t0 | all |", "|---|---|---|---|"]
    for X in ("L", "P", "Q", "S"):
        L.append(f"| {X} | " + " | ".join(f3(n[f"{X}_top5_finds_major_{k}"]) for k in ("with_queue", "without_queue", "all")) + " |")
    return "\n".join(L)


def placebo_md(p):
    L = [f"{p['placebo_moments']:,} placebo moments with sensors (the TEST collisions, 14 days earlier, same place and clock). Mean future delay "
         f"{p['placebo_mean_future_delay']:.0f} vehicle-hours against {p['true_mean_future_delay']:.0f} at the logged collisions; "
         f"'major' by the frozen cut: {f3(p['placebo_major_share'])}% of placebo moments against {100 * p['true_major_share']:.1f}% of collisions.\n",
         "| ranking | share of placebo moments scoring above the cut that holds the top 5% of true collisions | major among those (placebo) | major among the true top 5% |",
         "|---|---|---|---|"]
    for X in ("L", "P", "Q", "S"):
        a = p["above_true_top5_cut"][X]
        pm = "-" if a["placebo_major_among_those"] is None else f"{100 * a['placebo_major_among_those']:.0f}%"
        L.append(f"| {X} | {f3(a['placebo_share'])} | {pm} | {100 * a['true_major_among_those']:.0f}% |")
    L.append("")
    for lvl, v in p["flags"].items():
        pp = "-" if v["placebo_precision"] is None else f"{100 * v['placebo_precision']:.0f}%"
        L.append(f"- S classifier at the {int(float(lvl) * 100)}% threshold: flags {f3(v['placebo_flagged_share'], 2)}% of placebo moments "
                 f"({v['placebo_flagged']} moments, of which major: {pp}) against {100 * v['true_flagged_share']:.2f}% of the logged collisions.")
    return "\n".join(L)


def h_md(R):
    L = ["| decision time | newest known step | L top 5% | P top 5% | Q top 5% | S top 5% | hindsight | S - P | S - Q | S at 90%: flagged a day, recall | S at 80%: flagged a day, recall |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for h, kn in (("5", "the one before the log minute"), ("10", "the one holding the log minute"), ("20", "two after it")):
        r, c = R[h]["rank"], R[h]["class"]["S"]
        cells = []
        for lvl in ("0.9", "0.8"):
            x = c.get(lvl)
            cells.append("not reached" if x is None else f"{f3(x['per_day'], 2, False)}; {f3(x['recall'])}")
        L.append(f"| log + {h} min | {kn} | " + " | ".join(f3(r[x]["top"]["5%"]) for x in ("L", "P", "Q", "S", "hindsight")) +
                 f" | {f3(r['S_minus_P']['5%'])} | {f3(r['S_minus_Q']['5%'])} | " + " | ".join(cells) + " |")
    return "\n".join(L)


def y26_md():
    p = f"{tr.WORK}/y26/test26.json"
    if not os.path.exists(p):
        return "(not run)"
    R = tr.read_json(p)
    i = R["info"]
    L = ["| stage | count |", "|---|---|"]
    for k in ("log_entries", "collision_entries", "collision_entries_with_route_and_direction_in_the_road_text", "placed_on_the_route_by_coordinates",
              "incidents_after_grouping", "incidents_on_a_chain_with_sensors", "incidents_logged_where_the_state_has_step_K_and_the_three_hours_after",
              "incidents_that_have_the_sensors_at_t0"):
        L.append(f"| {k.replace('_', ' ')} | {i[k]:,} |")
    q = i["first_seen_minus_logged_minutes_p25_p50_p75_p90"]
    L.append(f"\nLog first seen {i['log_first_seen_from_to'][0]} to {i['log_first_seen_from_to'][1]}; sensor state: {i['sensor_days_in_the_product_state']} day files, "
             f"{i['hours_with_sensor_data']:.0f} hours with data. Minutes from the logged minute to the collector first seeing the entry (collisions seen "
             f"from 30 Dec): 25% {q[0]:.0f}, median {q[1]:.0f}, 75% {q[2]:.0f}, 90% {q[3]:.0f}; seen within 10 minutes: "
             f"{100 * i['share_first_seen_within_10_min_of_logged']:.0f}%.\n")
    for lab in ("nine districts", "the eight districts of 2024"):
        r = R[lab]
        x = r["extra"]
        L.append(f"**{lab}**: {r['incidents']} incidents with sensors, logged in {R['hours_with_evaluable_incidents']} different hours (by district: "
                 + ", ".join(f"{k}: {v}" for k, v in r["by_district"].items()) + f"); major by the frozen 2024 cut "
                 f"({R['major_cut_vehicle_hours']:.0f} vehicle-hours): {r['major']}; queue visible at t0: {100 * r['queue_visible_share']:.0f}%; "
                 f"first seen by log + 10 min: {100 * r['share_seen_by_t_plus_10']:.0f}%. Future net delay: {x['total']:,.0f} vehicle-hours in all "
                 f"(mean {f3(x['mean_all'], 0, False)} per incident), positive part {x['positive_total']:,.0f}.\n")
        L.append("| ranking | mean future delay of its top 5% (vehicle-hours) | of its top 10% | share of the positive delay in its top 5% | in its top 10% | places of the major incidents in the ranking |")
        L.append("|---|---|---|---|---|---|")
        for k, lb in RK:
            e = x[k]
            L.append(f"| {lb} | {f3(e['mean_top_5%'], 0, False)} | {f3(e['mean_top_10%'], 0, False)} | {f3(e['positive_share_top_5%'])} | "
                     f"{f3(e['positive_share_top_10%'])} | {', '.join(str(v) for v in e['rank_of_the_major_incidents'])} of {r['incidents']} |")
        c = r["class"]["S"].get("0.8")
        L.append(f"\nS classifier at the 80% threshold: {0 if c is None else int(c['flagged'])} flagged. Top 5% = {x['S']['n_top_5%']} incidents, "
                 f"top 10% = {x['S']['n_top_10%']}.\n")
    return "\n".join(L)


def main():
    fz = tr.read_json(f"{tr.WORK}/frozen.json")
    T = tr.read_json(f"{tr.WORK}/test.json")
    op = tr.read_json(f"{tr.WORK}/test_opened.json")
    rd = lambda p: open(p, encoding="utf-8").read() if os.path.exists(p) else "(missing)\n"
    c10, a10 = T["COL"]["10"], T["ALL"]["10"]
    P = [rd(f"{tr.WORK}/summary.md"),
         "## 1. Coverage: who has the sensors for this\n", coverage_md(),
         "## 2. The outcome and its hindsight concentration (step 1)\n",
         "Definitions: plan.md section 2. D = net vehicle-hours on the stretch from 0.5 mile downstream to 5 miles upstream, three hours from the log "
         "step, other weeks subtracted, shared station-steps split. Intervals: 2,000 resamples of days.\n",
         rd(f"{tr.WORK}/step1_FIT_CHOOSE.md"), rd(f"{tr.WORK}/step1_TEST.md"),
         f"## 3. What was chosen on CHOOSE and frozen ({fz['frozen_at']} machine clock; TEST opened {op['opened']})\n", choose_md(fz),
         "## 4. TEST, 1 Nov-31 Dec 2024, logged collisions, decision at log + 10 minutes\n",
         f"{c10['incidents']:,} incidents with sensors on {c10['days']} days ({c10['per_day']:.0f} a day); future net delay "
         f"{f3(c10['rank']['delay_per_day'], 0, False)} vehicle-hours a day; major (frozen cut): {100 * c10['class']['major_share']:.1f}% "
         f"({c10['class']['major_per_day']:.1f} a day).\n",
         "### 4.1 Share of all future delay held by the top of each ranking\n", rank_md(c10["rank"]),
         "\n![share of delay against share of incidents](figure.png)\n",
         "### 4.2 Class target: major, at the thresholds fixed on CHOOSE\n", class_md(c10["class"], None),
         "\n### 4.3 Calibration of S\n", calib_md(c10["calibration"]),
         "\n### 4.4 Splits\n", splits_md(c10["splits"]),
         "\n### 4.5 What is persistence and what is new\n", new_md(c10["new"]),
         "\n### 4.6 The same rankings at placebo moments (plan change 3)\n", placebo_md(c10["placebo"]),
         "\n### 4.7 Other decision times (description)\n", h_md(T["COL"]),
         "\n## 5. All incident types, TEST, decision at log + 10 minutes\n",
         f"{a10['incidents']:,} incidents with sensors ({a10['per_day']:.0f} a day); future net delay {f3(a10['rank']['delay_per_day'], 0, False)} "
         f"vehicle-hours a day; major (own frozen cut): {100 * a10['class']['major_share']:.1f}% ({a10['class']['major_per_day']:.1f} a day).\n",
         rank_md(a10["rank"]), "", class_md(a10["class"], None), "", h_md(T["ALL"]),
         "\n## 6. 2026: the frozen models on the product's own days\n", y26_md(),
         rd(f"{tr.WORK}/notmeasured.md").replace("S_DESCRIBE", rd(f"{tr.WORK}/describe_choose.md"))]
    tr.write_text(f"{tr.HERE}/results.md", "\n".join(P))
    print("results.md written", sum(len(x) for x in P), "characters")


if __name__ == "__main__":
    main()
