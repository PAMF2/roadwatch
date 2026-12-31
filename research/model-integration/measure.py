"""The 2026 hold-out measurement of plan.md: 1-14 December 2026, CCRS labels, code of ../2026-crash-reports/ev26.py.

  python measure.py            -> measure.json, measure.md
"""
import json
import os
import sys
import time

for _k in ("OMP_NUM_THREADS", "NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "3")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, "../2026-crash-reports")
sys.path.insert(0, "../..")
import numpy as np

import c26
from c26 import DAY, LEAD, TARGETS
from ev26 import Ev

LEVELS = ("day", "week", "month")
MAN = json.load(open("../../model/manifest.json", encoding="utf-8"))
CUR_TH = {t["name"]: t["min_score"] for t in MAN["tiers"]}
SHARES = MAN["budget_share"]["levels"]
FREEZE = json.load(open("../autoresearch-loop/product/freeze.json", encoding="utf-8"))["models"]
FZ = {"XT": FREEZE["e51_days203_big"], "XT40": FREEZE["e01_bar"]}
EDGES = np.linspace(-20.0, 15.0, 7001)                    # the product's drift.py bins
N = c26.n_stations()


def scores(name, lo, hi):
    """float32 [hi-lo, N] for global steps lo..hi-1."""
    if name == "CUR":
        return c26.rd("sc_NEW2", lo, hi, np.float32, N)
    d0 = 21 if name.startswith("XT") else 29
    A = np.load(os.path.join(HERE, f"sc_{name}.npy"), mmap_mode="r")
    assert lo >= d0 * DAY, (name, lo)
    return np.asarray(A[lo - d0 * DAY:hi - d0 * DAY])


def at_rate(ev, Sc, rate, k=1):
    """Lowest threshold (most alarms) whose false-alarm rate does not exceed `rate`; bisection on the threshold."""
    x = Sc[np.isfinite(Sc)]
    lo, hi = float(np.quantile(x, 0.5)), float(x.max()) + 1.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if ev.evaluate(Sc, mid, k)["fa_rate"] <= rate:
            hi = mid
        else:
            lo = mid
    return hi


def tracked(ev, name, shares):
    """Per-day thresholds of the product's budget tracker: the (1 - share) quantile of the scores of the 7 days
    before (stations of the evaluated districts), by the histogram rule of roadwatch/drift.py."""
    d0, d1 = ev.i0 // DAY, ev.i1 // DAY
    H = {}
    for d in range(d0 - 7, d1 - 1):
        x = scores(name, d * DAY, (d + 1) * DAY)[:, ev.cols]
        x = x[np.isfinite(x)]
        H[d] = np.histogram(np.clip(x, EDGES[0], EDGES[-1]), EDGES)[0].astype(np.int64)
    out = {lv: [] for lv in shares}
    for d in range(d0, d1):
        total = sum(H[e] for e in range(d - 7, d))
        above = np.cumsum(total[::-1])[::-1]
        for lv, share in shares.items():
            k = int(np.searchsorted(-above, -share * total.sum(), side="left"))
            out[lv].append(float(EDGES[min(k, len(EDGES) - 1)]))
    return out


def shifted(Sc, ths, ref):
    """Scores moved so that the fixed threshold `ref` stands for each day's tracked threshold."""
    shift = np.repeat(np.asarray(ths, np.float32) - ref, DAY)
    shift = np.concatenate([np.full(LEAD, shift[0], np.float32), shift])
    return Sc - shift[:, None]


def wilson(k, n, z=1.96):
    """95% interval of a share k of n (alarms taken as independent)."""
    if n == 0:
        return [float("nan"), float("nan")]
    p, d = k / n, 1 + z * z / n
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [float((p + z * z / (2 * n) - h) / d), float((p + z * z / (2 * n) + h) / d)]


def at_alarms(ev, Sc, n):
    """Lowest threshold whose number of alarms does not exceed n."""
    x = Sc[np.isfinite(Sc)]
    lo, hi = float(np.quantile(x, 0.99)), float(x.max()) + 1.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if ev.evaluate(Sc, mid, 1)["alarms"] <= n:
            hi = mid
        else:
            lo = mid
    return hi


def pt(ev, r):
    m, cd, cs, _ = ev.boot(r["det"].astype(float))
    return {"th": r["th"], "found": int(r["det"].sum()), "share": m, "ci_day": list(cd), "ci_station": list(cs),
            "alarm_precision_ci": wilson(r["detecting_alarms"], r["alarms"]),
            "fa_rate": r["fa_rate"], "fa_ci_day": list(ev.boot_fa(r)), "alarms": r["alarms"],
            "alarms_detecting": r["detecting_alarms"], "flag_share": r["flag_frac"],
            "median_delay_min": r["median_delay"]}


def run(dists, names):
    ev = Ev("test", dists)
    out = {"districts": list(dists), "collisions_in_range": ev.nC, "collisions_near": ev.n_near,
           "clear_station_days": float(ev.clear_days), "models": {}}
    load = lambda n: np.ascontiguousarray(scores(n, ev.i0 - LEAD, ev.i1)[:, ev.cidx])
    Sc = Sc_cur = load("CUR")
    dets = {}
    cur = {lv: ev.evaluate(Sc, CUR_TH[lv], 1, detail=True) for lv in LEVELS}
    out["models"]["CUR"] = {"frozen": {lv: pt(ev, cur[lv]) for lv in LEVELS},
                            "exact": {lv: pt(ev, ev.evaluate(Sc, at_rate(ev, Sc, TARGETS[lv]), 1, detail=True)) for lv in LEVELS}}
    tr = tracked(ev, "CUR", SHARES)
    out["models"]["CUR"]["tracker"] = {lv: dict(pt(ev, ev.evaluate(shifted(Sc, tr[lv], CUR_TH[lv]), CUR_TH[lv], 1, detail=True)),
                                               thresholds=[min(tr[lv]), max(tr[lv])]) for lv in LEVELS}
    tier = [t for t in MAN["tiers"] if t["name"] == "confirmed"][0]
    out["models"]["CUR"]["strict_score_only"] = pt(ev, ev.evaluate(Sc, tier["min_score"], 1, detail=True))
    for name in names:
        if not os.path.exists(os.path.join(HERE, f"sc_{name}.npy")):
            continue
        Sc = load(name)
        e = {"equal_rate": {}, "exact": {}}
        diffs = []
        for lv in LEVELS:
            th = at_rate(ev, Sc, cur[lv]["fa_rate"])
            r = ev.evaluate(Sc, th, 1, detail=True)
            d = r["det"].astype(float) - cur[lv]["det"]
            diffs.append(d)
            dets[name, lv] = r["det"].astype(float)
            m, cd, cs, _ = ev.boot(d)
            e["equal_rate"][lv] = dict(pt(ev, r), diff=m, diff_ci_day=list(cd), diff_ci_station=list(cs))
            e["exact"][lv] = pt(ev, ev.evaluate(Sc, at_rate(ev, Sc, TARGETS[lv]), 1, detail=True))
        m, cd, cs, _ = ev.boot(np.mean(diffs, 0))
        e["M_diff"] = {"diff": m, "ci_day": list(cd), "ci_station": list(cs)}
        if name in FZ:
            lv_ = FZ[name]["levels"]
            e["freeze_json"] = {lv: dict(pt(ev, ev.evaluate(Sc, lv_[lv]["th"], lv_[lv]["k"], detail=True)), k=lv_[lv]["k"],
                                         raw_share=float((Sc[LEAD:][ev.meas] >= lv_[lv]["th"]).mean()))
                                for lv in LEVELS}
            tr = tracked(ev, name, SHARES)
            e["tracker"] = {}
            for lv in LEVELS:
                ref = lv_[lv]["th"]
                e["tracker"][lv] = dict(pt(ev, ev.evaluate(shifted(Sc, tr[lv], ref), ref, 1, detail=True)),
                                        thresholds=[min(tr[lv]), max(tr[lv])])
            e["strict"] = {p: pt(ev, ev.evaluate(Sc, FZ[name]["P"][p]["th"], 1, detail=True)) for p in ("5", "20")}
            # the current model at the threshold that gives it no more alarms than this booster's strictest level
            e["strict_cur_same_alarms"] = {p: pt(ev, ev.evaluate(Sc_cur, at_alarms(ev, Sc_cur, e["strict"][p]["alarms"]), 1, detail=True))
                                           for p in ("5", "20")}
        out["models"][name] = e
        print("evaluated", name, len(dists), "districts", flush=True)
    out["pairs"] = {}
    for a, b in (("XT", "XT40"), ("REFIT", "REFIT_DAYS"), ("REFIT", "BIG21"), ("XT", "REFIT")):       # both at CUR's rates
        if (a, "day") in dets and (b, "day") in dets:
            e = {}
            for lv in LEVELS:
                m, cd, _, _ = ev.boot(dets[a, lv] - dets[b, lv])
                e[lv] = {"diff": m, "ci_day": list(cd)}
            m, cd, _, _ = ev.boot(np.mean([dets[a, lv] - dets[b, lv] for lv in LEVELS], 0))
            e["M_diff"] = {"diff": m, "ci_day": list(cd)}
            out["pairs"][f"{a} minus {b}"] = e
    return out


def pc(x, d=1):
    return f"{100 * x:.{d}f}"


def md(R):
    L = ["# 2026 hold-out: 1 to 14 December 2026, crash reports (CCRS) as truth\n",
         f"Built {R['built_utc']} UTC by `measure.py` (rule and candidates fixed before in `plan.md`). Found = an alarm on a "
         "measuring station within 800 m on the same route, from 5 minutes before to 30 minutes after the reported time. "
         "False alarm = no reported crash within 3 km and 90 minutes; rate per measuring station per day. Intervals: 95%, "
         "resampling the 14 days (2,000 resamples).\n",
         "CUR = the product's model at its frozen thresholds. XT = the research booster trained on XTraffic 2024 (203 "
         "days, larger). XT40 = the 40-day booster of the same study. REFIT = the product's model type refitted on 1-30 "
         "November with 600 trees and 63 leaves; REFIT_DAYS = 30 days, old size; BIG21 = old 21 days, larger size.\n"]
    for key, title in (("nine", "All nine districts (primary)"), ("six", "Six districts of the product's own test (3, 5, 6, 8, 10, 11)")):
        r = R[key]
        c = r["models"]["CUR"]
        L += [f"## {title}: {r['collisions_in_range']} collisions in range\n",
              "### At the current model's own false-alarm rates (candidate may not exceed them)\n",
              "| model | daily level | weekly level | monthly level | mean of the three differences |", "|---|---|---|---|---|",
              "| CUR, frozen thresholds | " + " | ".join(
                  f"{pc(c['frozen'][lv]['share'])}% ({pc(c['frozen'][lv]['ci_day'][0])} to {pc(c['frozen'][lv]['ci_day'][1])}) at {c['frozen'][lv]['fa_rate']:.3f}/day"
                  for lv in LEVELS) + " | |"]
        for n, e in r["models"].items():
            if n == "CUR":
                continue
            q = e["equal_rate"]
            L.append(f"| {n} | " + " | ".join(
                f"{pc(q[lv]['share'])}% at {q[lv]['fa_rate']:.3f}/day; difference {100 * q[lv]['diff']:+.1f} ({100 * q[lv]['diff_ci_day'][0]:+.1f} to {100 * q[lv]['diff_ci_day'][1]:+.1f})"
                for lv in LEVELS) + f" | {100 * e['M_diff']['diff']:+.2f} ({100 * e['M_diff']['ci_day'][0]:+.2f} to {100 * e['M_diff']['ci_day'][1]:+.2f}) |")
        if r.get("pairs"):
            L += ["", "### Between candidates, both at the current model's false-alarm rates (difference in points, day-bootstrap interval)\n",
                  "| pair | day | week | month | mean of the three |", "|---|---|---|---|---|"]
            for k, e in r["pairs"].items():
                f = lambda q: f"{100 * q['diff']:+.1f} ({100 * q['ci_day'][0]:+.1f} to {100 * q['ci_day'][1]:+.1f})"
                L.append(f"| {k} | " + " | ".join(f(e[lv]) for lv in LEVELS) + f" | {f(e['M_diff'])} |")
        L += ["", "### Each model read at exactly 1 false alarm per station per day / week / month on these days (description)\n",
              "| model | day | week | month |", "|---|---|---|---|"]
        for n, e in r["models"].items():
            L.append(f"| {n} | " + " | ".join(f"{pc(e['exact'][lv]['share'])}% ({pc(e['exact'][lv]['ci_day'][0])} to {pc(e['exact'][lv]['ci_day'][1])})" for lv in LEVELS) + " |")
        L += ["", "### Thresholds as shipped, and with the budget tracker (7 days before, the current model's flagged shares)\n",
              "| model, thresholds | day: found, false alarms per station per day (allowed 1.000) | week (0.143) | month (0.033) |", "|---|---|---|---|"]
        rows = [("CUR, fixed (manifest)", c["frozen"]), ("CUR, budget tracker", c["tracker"])]
        for n in ("XT", "XT40"):
            if n in r["models"]:
                rows += [(f"{n}, fixed (freeze.json, set on November 2024)", r["models"][n]["freeze_json"]),
                         (f"{n}, budget tracker", r["models"][n]["tracker"])]
        for label, q in rows:
            L.append(f"| {label} | " + " | ".join(f"{pc(q[lv]['share'])}%, {q[lv]['fa_rate']:.3f} ({q[lv]['fa_ci_day'][0]:.3f} to {q[lv]['fa_ci_day'][1]:.3f})" for lv in LEVELS) + " |")
        L += ["", "### Strictest thresholds, score only (alarms, not merged events; an alarm counts when it finds a reported crash within 800 m; "
              "interval of that share: Wilson, alarms taken as independent)\n",
              "| model, threshold | alarms in 14 days | alarms that found a crash | collisions found | false alarms per station per day |", "|---|---|---|---|---|"]
        s = c["strict_score_only"]
        rows = [(f"CUR, score at least {s['th']:.2f} (its confirmed tier without the extra rules)", s)]
        for n in ("XT", "XT40"):
            if n in r["models"]:
                for p, q in r["models"][n]["strict"].items():
                    c2 = r["models"][n]["strict_cur_same_alarms"][p]
                    rows += [(f"{n}, score at least {q['th']:.2f} (about {p} events a day on November 2024)", q),
                             (f"CUR at the threshold with as many alarms ({c2['th']:.2f})", c2)]
        for label, q in rows:
            ci = q["alarm_precision_ci"]
            sh = f"{q['alarms_detecting']} ({pc(q['alarms_detecting'] / q['alarms'])}%, {pc(ci[0])} to {pc(ci[1])})" if q["alarms"] else "0"
            L.append(f"| {label} | {q['alarms']} | {sh} | {q['found']} of {r['collisions_in_range']} ({pc(q['share'])}%) | {q['fa_rate']:.4f} |")
        L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    names = ["XT", "XT40", "REFIT", "REFIT_DAYS", "BIG21"]
    R = {"built_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
         "nine": run(c26.DISTRICTS, names), "six": run((3, 5, 6, 8, 10, 11), names)}
    c26.write_json(os.path.join(HERE, "measure.json"), R)
    c26.write_text(os.path.join(HERE, "measure.md"), md(R))
    print(md(R))
