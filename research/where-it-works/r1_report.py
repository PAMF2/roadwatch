"""Builds tables.md (one table per hypothesis), summary_auto.md (verdicts, domains, fixes), verdicts.json, figure.png and
results.md (results_head.md + summary_auto.md + results_tail.md when those exist)."""
import json
import os

import numpy as np

import hl
from hl import ROOT, W

J = lambda n: json.load(open(os.path.join(ROOT, n), encoding="utf-8"))
Td, Tc = J("tables_disc.json"), J("tables_conf.json")
HS = sorted(Tc, key=lambda x: int(x[1:]))
PRIMARY = {"H1": "B", "H2": "B", "H3": "B", "H4": "A", "H5": "B", "H6": "B", "H7": "A", "H8": "A", "H9": "A", "H10": "A", "H11": "B", "H12": "B",
           "H13": "A", "H14": "B", "H15": "B", "H16": "B", "H17": "B", "H18": "B", "H19": "A", "H20": "B", "H21": "A", "H22": "A"}
BN = {"A": "2026", "B": "2024"}
nan = float("nan")
# sign as predicted, refuted, meets the predicted size, predicted text
SPEC = {
    "H1": (lambda e: e > 0, lambda e, l, h: h < 0.05, lambda e: e >= 0.10, ">= +10 pts"),
    "H2": (lambda e: e > 0, lambda e, l, h: h < 0.02, lambda e: e >= 0.05, ">= +5 pts"),
    "H3": (lambda e: e < 0, lambda e, l, h: l > -0.0025, lambda e: e <= -0.005, "about -1 pt per 100 m"),
    "H4": (lambda e: e > 0, lambda e, l, h: h < 0.02, lambda e: e >= 0.05, ">= +5 pts"),
    "H5": (lambda e: e > 0, lambda e, l, h: h < 0.02, lambda e: e >= 0.05, ">= +5 pts"),
    "H6": (lambda e: e > 1, lambda e, l, h: h < 1.2, lambda e: e >= 1.5, ">= x1.5"),
    "H7": (lambda e: e > 0, lambda e, l, h: h < 0.02, lambda e: e >= 0.05, ">= +5 pts"),
    "H8": (lambda e: e > 0, lambda e, l, h: h < 0 or (l > -0.01 and h < 0.01), lambda e: e > 0, "> 0"),
    "H9": (lambda e: e > 0.05, lambda e, l, h: h < 0.15, lambda e: e >= 0.25, ">= 25%"),
    "H10": (lambda e: e > 1, lambda e, l, h: h < 1.5, lambda e: e >= 3, ">= x3"),
    "H11": (lambda e: e > 1, lambda e, l, h: h < 1.3, lambda e: e >= 2, ">= x2"),
    "H12": (lambda e: e > 1, lambda e, l, h: h < 1 or (l > 0.77 and h < 1.3), lambda e: e >= 1.3, ">= x1.3"),
    "H13": (lambda e: e > 1, lambda e, l, h: h < 1.3, lambda e: e >= 2, ">= x2"),
    "H14": (lambda e: e > 1, lambda e, l, h: h < 1.2, lambda e: e > 1.5, "> x1.5"),
    "H15": (lambda e: e > 1, lambda e, l, h: h < 1.2, lambda e: e > 1.5, "> x1.5"),
    "H16": (lambda e: e > 0, lambda e, l, h: h < 0.10, lambda e: e >= 0.15, "rho >= 0.15"),
    "H17": (lambda e: e > 0, lambda e, l, h: h < 0.02, lambda e: e >= 0.05, ">= +5 pts"),
    "H18": (lambda e: e > 0.5, lambda e, l, h: h < 0.5, lambda e: e >= 0.6, ">= 60%"),
    "H19": (lambda e: e > 0, lambda e, l, h: e < 0.3, lambda e: e >= 0.7, "rho >= 0.7"),
    "H20": (lambda e: e > 0, lambda e, l, h: h < 0.02, lambda e: e >= 0.05, ">= +5 pts"),
    "H21": (lambda e: e > 1, lambda e, l, h: h < 1.2, lambda e: e >= 1.5, ">= x1.5"),
    "H22": (lambda e: e > 0, lambda e, l, h: e <= 0 and h < 0, lambda e: e > 0, "> 0"),
}


def fmt(v, unit, sign=False):
    if v is None or not np.isfinite(v):
        return "n/a"
    if unit == "pts":
        return f"{100 * v:+.1f}" if sign else f"{100 * v:.1f}"
    if unit == "share per 100 m":
        return f"{100 * v:+.2f}"
    if unit == "ratio":
        return f"x{v:.2f}"
    if unit == "share":
        return f"{100 * v:.1f}%"
    if unit == "rho":
        return f"{v:.2f}"
    return f"{v:.3g}"


def est_txt(p):
    if not p:
        return "n/a"
    u = p.get("unit", "")
    s = fmt(p["est"], u, True)
    if np.isfinite(p.get("lo", nan)) and np.isfinite(p.get("hi", nan)):
        s += f" ({fmt(p['lo'], u, True)} to {fmt(p['hi'], u, True)})"
    return s + {"pts": " pts", "share per 100 m": " pts per 100 m"}.get(u, "")


def ptxt(p):
    return "n/a" if p is None or not np.isfinite(p) else ("< 0.0001" if p < 1e-4 else f"{p:.4f}" if p < 0.01 else f"{p:.3f}")


rows = []
for h in HS:
    b = PRIMARY[h]
    pc = Tc[h][b]["primary"]
    pd_ = Td[h][b]["primary"] if h in Td and b in Td[h] else None
    rows.append((h, b, pd_, pc))
adj = hl.holm([r[3]["p"] if r[3] else nan for r in rows])
V = {}
for (h, b, pd_, pc), pa in zip(rows, adj):
    sign, refute, meets, pred = SPEC[h]
    if not pc or not np.isfinite(pc["est"]):
        v = "not run"
    elif refute(pc["est"], pc.get("lo", nan), pc.get("hi", nan)):
        v = "**refuted**" + (" (opposite direction)" if not sign(pc["est"]) and pa < 0.05 else "")
    elif sign(pc["est"]) and pa < 0.05:
        v = "**supported**" + ("" if meets(pc["est"]) else ", smaller than predicted")
    else:
        v = "undecided"
    V[h] = {"base": b, "title": Tc[h][b]["title"], "label": pc["label"] if pc else None, "disc": pd_, "conf": pc, "p": pc["p"] if pc else nan,
            "p_holm": float(pa), "verdict": v, "pred": pred}
hl.wj(os.path.join(ROOT, "verdicts.json"), V)

L = ["## Verdicts on the confirmation periods (22 primary contrasts, Holm-adjusted)", "",
     "Found shares are at the weekly level (1 false alarm per station per week). pts = percentage points; x = ratio of rates. Interval: bootstrap over days.",
     "", "| # | primary contrast (base) | predicted | discovery | **confirmation** (95% interval) | raw p | Holm p | verdict |", "|---|---|---|---|---|---|---|---|"]
for h in HS:
    v = V[h]
    L.append(f"| {h} | {v['label']} ({BN[v['base']]}) | {v['pred']} | {est_txt(v['disc']).split(' (')[0] if v['disc'] else 'n/a'} | **{est_txt(v['conf'])}** | "
             f"{ptxt(v['p'])} | {ptxt(v['p_holm'])} | {v['verdict']} |")
L.append("")

# ---------------- per-hypothesis tables
TB = ["# One table per hypothesis", "",
      "Confirmation = 1-14 Dec 2026 (base 2026, 14 days) and December 2024 (base 2024, 31 days); both periods were opened before for other purposes. "
      "Discovery = 22-30 Nov 2026 and November 2024. Found share at the weekly level unless said. Intervals: bootstrap over days. "
      "Groups with n < 100 carry no claim.", ""]
for h in HS:
    for b in sorted(Tc[h], key=lambda x: x != PRIMARY[h]):
        tc, td = Tc[h][b], Td.get(h, {}).get(b, {"groups": [], "primary": None, "secondary": []})
        role = "primary" if b == PRIMARY[h] else "secondary"
        TB += [f"## {h} {tc['title']} - base {BN[b]} ({role})", ""]
        dg = {g["group"]: g for g in td["groups"]}
        if tc["groups"]:
            TB += ["| group | n | confirmation (interval) | discovery | more |", "|---|---|---|---|---|"]
            for g in tc["groups"]:
                iv = f" ({100 * g['lo']:.1f} to {100 * g['hi']:.1f})" if np.isfinite(g.get("lo", nan)) and np.isfinite(g.get("hi", nan)) else ""
                big = g["share"] > 1.5
                val = f"{g['share']:.1f}" if big else f"{100 * g['share']:.1f}%"
                if big and iv:
                    iv = f" ({g['lo']:.0f} to {g['hi']:.0f})"
                d0 = dg.get(g["group"])
                dv = "" if d0 is None else (f"{d0['share']:.1f}" if d0["share"] > 1.5 else f"{100 * d0['share']:.1f}%")
                if g["group"].startswith("same-period concentration"):
                    val, iv = f"top 1%: {100 * g['lo']:.1f}%; top 5%: {100 * g['share']:.1f}%; top 10%: {100 * g['hi']:.1f}%", ""
                    dv = "" if d0 is None else f"top 5%: {100 * d0['share']:.1f}%"
                elif h in ("H11", "H12") and "found share" not in g["group"]:
                    val, iv = f"{g['share']:.3f} per station-day", ""
                    dv = "" if d0 is None else f"{d0['share']:.3f}"
                more = []
                if "no_skill" in g:
                    more.append(f"no skill (other weeks) {100 * g['no_skill']:.1f}%")
                if "found_day" in g:
                    more.append(f"daily level {100 * g['found_day']:.1f}%, monthly {100 * g['found_month']:.1f}%")
                if g.get("extra"):
                    more.append(str(g["extra"]))
                flag = " (n < 100)" if g["n"] < 100 and "found" in tc["groups"][0].get("group", "") + "found" else ""
                TB.append(f"| {g['group']} | {g['n']}{' (n < 100: no claim)' if g['n'] < 100 else ''} | {val}{iv} | {dv} | {'; '.join(more)} |")
            TB.append("")
        cs = ([tc["primary"]] if tc["primary"] else []) + tc["secondary"]
        dsec = {s["label"]: s for s in ([td["primary"]] if td.get("primary") else []) + td.get("secondary", [])}
        if cs:
            TB += ["| contrast | confirmation (interval) | raw p | discovery |", "|---|---|---|---|"]
            for i, s in enumerate(cs):
                d0 = dsec.get(s["label"])
                tag = ""
                if i == 0 and tc["primary"] and role == "primary":
                    tag = f" **[primary; Holm p {ptxt(V[h]['p_holm'])}; {V[h]['verdict']}]**"
                if s.get("unit") == "min":
                    q = (lambda z: (z["lo"], z["est"], z["hi"])) if "quartiles" in s["label"] else (lambda z: (z["est"], z["lo"], z["hi"]))
                    TB.append(f"| {s['label']} | {'%.0f / %.0f / %.0f' % q(s)} min | | {'' if d0 is None else '%.0f / %.0f / %.0f' % q(d0)} |")
                else:
                    TB.append(f"| {s['label']}{tag} | {est_txt(s)} | {ptxt(s.get('p'))} | {est_txt(d0).split(' (')[0] if d0 else ''} |")
            TB.append("")
        if tc.get("note"):
            TB += [f"Note: {tc['note']}", ""]
if os.path.exists(os.path.join(ROOT, "live_closures.json")):
    lc = J("live_closures.json")
    TB += ["## H11 live day (30 Dec 2026), planned lane closures of `closures.json` - description only", "",
           f"Closures in the file: {lc['closures']}; active during the alarm span ({lc['alarm_span'][0]} to {lc['alarm_span'][1]}): {lc['closures_active_in_alarm_span']}.", "",
           "| alarms | n | within 3 km of an active closure of the same route | share of stations near one at the same hours | ratio |", "|---|---|---|---|---|"]
    for k, v in lc["levels"].items():
        TB.append(f"| {k} | {v['alarms']} | {v['near_active_closure']} ({100 * v['share']:.1f}%) | {100 * v['share_of_stations_near_a_closure_at_the_same_hours']:.1f}% | "
                  f"{'n/a' if v['ratio'] is None else 'x%.2f' % v['ratio']} |")
    TB.append("")
hl.wt(os.path.join(ROOT, "tables.md"), "\n".join(TB) + "\n")

# ---------------- domains and fixes
pc = lambda v: "n/a" if v is None or not np.isfinite(v) else f"{100 * v:.1f}%"


def at_rate(cv, r):
    """Found share of a curve [threshold, rate, share] at false-alarm rate r. Only the part of the curve above the threshold
    of its highest rate is used (below it, runs merge and the number of alarms falls again); NaN if r is not reached."""
    cv = np.asarray(cv, float)
    cv = cv[np.argsort(cv[:, 0])]
    cv = cv[int(np.argmax(cv[:, 1])):]
    if r > cv[:, 1].max() or r < cv[:, 1].min():
        return nan
    o = np.argsort(cv[:, 1])
    return float(np.interp(np.log(r), np.log(np.maximum(cv[o, 1], 1e-9)), cv[o, 2]))
ci = lambda t: f"{pc(t[0])} ({pc(t[1])} to {pc(t[2])})" if t and np.isfinite(t[0]) else "n/a"
for b in ("A", "B"):
    if not os.path.exists(os.path.join(ROOT, f"domain_{b}_conf.json")):
        continue
    Rc, Rd, DOM = J(f"domain_{b}_conf.json"), J(f"domain_{b}_disc.json"), J(f"domain_{b}.json")
    for f in Rc["fixes"]:
        f["frozen_curve_at_same_rate"] = at_rate(Rc["curve_all"], f["fa_rate"][0])
        f["gain_vs_curve"] = f["found"][0] - f["frozen_curve_at_same_rate"]
    for tag in ("X", "X2"):
        for k_, r_ in (("day", 1.0), ("week", 1 / 7.0), ("month", 1 / 30.4)):
            Rc[tag][f"outside_at_{k_}_rate"] = at_rate(Rc[tag]["outside_curve"], r_)
        Rc[tag]["outside_at_inside_rates"] = {lev: at_rate(Rc[tag]["outside_curve"], Rc[tag]["reset"][lev]["fa_rate"][0]) for lev in Rc[tag]["reset"]}
    hl.wj(os.path.join(ROOT, f"domain_{b}_conf_read.json"), {"fixes": Rc["fixes"], "X": {k: v for k, v in Rc["X"].items() if k.startswith("outside_at")},
                                                             "X2": {k: v for k, v in Rc["X2"].items() if k.startswith("outside_at")}})
    L += [f"## Domains, base {BN[b]} (frozen on discovery, read on confirmation: {Rc['collisions']} collisions in range, {Rc['severe']} "
          f"{'with injury or death' if b == 'A' else 'with an ambulance en route'})", "",
          f"- **X (rule of the plan)**: {'; '.join(DOM['X_text'])}.",
          f"- **X2 (traffic domain, amended rule; can gate alarms)**: {'; '.join(DOM['X2_text'])}.",
          f"- **X3 (which collisions; cannot gate)**: {'; '.join(DOM['X3_text'])}.",
          f"- **Z (do not trust)**: {'; '.join(DOM['Z_text'])}.", "",
          "| domain | level | collisions (share of all / of severe) | found, alarms of the domain (interval) | found, discovery | false alarms per station-day inside (interval) | event precision (interval), events per day |",
          "|---|---|---|---|---|---|---|"]
    for lev in ("day", "week", "month"):
        a = Rc["all"][lev]
        L.append(f"| everywhere | {lev} | {a['collisions']} | {ci(a['found'])} | {pc(Rd['all'][lev]['found'][0])} | {a['fa_rate'][0]:.3f} ({a['fa_rate'][1]:.3f} to {a['fa_rate'][2]:.3f}) | "
                 f"{ci([a['events']['precision'], a['events']['lo'], a['events']['hi']])}, {a['events']['per_day']:.0f} |")
    for tag in ("X", "X2"):
        for kind, name in (("global", "frozen thresholds"), ("reset", "thresholds re-set inside on discovery")):
            for lev in ("day", "week", "month"):
                if lev not in Rc[tag][kind]:
                    continue
                a, d0 = Rc[tag][kind][lev], Rd[tag][kind].get(lev)
                L.append(f"| {tag}, {name} | {lev} | {a['collisions']} ({pc(a['share_of_collisions'])} / {pc(a['share_of_severe'])}) | {ci(a['found'])} | "
                         f"{pc(d0['found'][0]) if d0 else 'n/a'} | {a['fa_rate'][0]:.3f} ({a['fa_rate'][1]:.3f} to {a['fa_rate'][2]:.3f}) | "
                         f"{ci([a['events']['precision'], a['events']['lo'], a['events']['hi']])}, {a['events']['per_day']:.0f} |")
        for lev in ("day", "week", "month"):
            a = Rc[tag]["outside"][lev]
            L.append(f"| outside {tag}, frozen thresholds (any alarm) | {lev} | {a['collisions']} ({pc(a['share_of_collisions'])} / {pc(a['share_of_severe'])}) | {ci(a['found_any_alarm'])} | "
                     f"{pc(Rd[tag]['outside'][lev]['found_any_alarm'][0])} | {a['fa_rate'][0]:.3f} | {pc(a['events']['precision'])}, {a['events']['per_day']:.0f} |")
        if tag == "X":
            L.append(f"| outside X, its own confirmation curve read at exactly 1 per day / week / month (description) | | | "
                     f"{pc(Rc[tag]['outside_at_day_rate'])} / {pc(Rc[tag]['outside_at_week_rate'])} / {pc(Rc[tag]['outside_at_month_rate'])} | | | |")
            oi = Rc[tag]["outside_at_inside_rates"]
            L.append(f"| outside X, read at the rates obtained inside with the re-set thresholds (day / week / month; description) | | | "
                     f"{' / '.join(pc(oi.get(k_)) for k_ in ('day', 'week', 'month'))} | | | |")
        continue_marker = 0
        L.append(f"| DROP | | | "
                 f"{pc(Rc[tag]['outside_at_day_rate'])} / {pc(Rc[tag]['outside_at_week_rate'])} / {pc(Rc[tag]['outside_at_month_rate'])} | | | |")
        L.append("| DROP |")
        for lev in ("week", "month"):
            a = Rc[tag]["corr"][lev]
            L.append(f"| {tag} + a neighbour also over the weekly threshold | {lev} | | {ci(a['found'])} | {pc(Rd[tag]['corr'][lev]['found'][0])} | {a['fa_rate']:.3f} | "
                     f"{ci([a['events']['precision'], a['events']['lo'], a['events']['hi']])}, {a['events']['per_day']:.0f} |")
        if "hp" in Rc[tag]:
            a, st = Rc[tag]["hp"], Rc[tag]["hp"]["setting"]
            L.append(f"| {tag}, highest-precision setting of discovery (score >= {st['th']:.2f}, {st['rule']}; discovery precision {pc(st['precision'])} on {st['events']} events) | | | "
                     f"{ci(a['found_all'])} of all collisions | | | {ci([a['events']['precision'], a['events']['lo'], a['events']['hi']])}, {a['events']['per_day']:.1f} ({a['events']['events']} events) |")
    for lev in ("day", "week", "month"):
        a = Rc["Z"][lev]
        L.append(f"| Z do not trust (any alarm) | {lev} | {a['collisions']} ({pc(a['share_of_collisions'])} / {pc(a['share_of_severe'])}) | {ci(a['found_any_alarm'])} | "
                 f"{pc(Rd['Z'][lev]['found_any_alarm'][0])} | {a['fa_rate'][0]:.3f} | {pc(a['events']['precision'])}, {a['events']['per_day']:.0f} |")
    x3, x3d = Rc["X3"], Rd["X3"]
    for lev in ("day", "week", "month"):
        L.append(f"| X3 (any alarm) | {lev} | {x3['n']} ({pc(x3['share_of_collisions'])}) | {ci(x3['found'][lev])} | {pc(x3d['found'][lev][0])} | | rest of the collisions: {ci(x3['found_rest'][lev])} |")
    L += ["", f"### Fixes, base {BN[b]}, confirmation (weekly level)", "",
          "\"Frozen curve at the same rate\" = what the unchanged detector finds when its single threshold is moved to give the same false-alarm rate "
          "(read from its confirmation curve). A fix is worth having only if it finds more than that.", "",
          "| fix (defined on discovery) | found (interval) | change, pts (interval) | false alarms per station-day (change) | frozen curve at the same rate | fix minus curve, pts | event precision, events per day | severe found |",
          "|---|---|---|---|---|---|---|---|"]
    for f in Rc["fixes"]:
        L.append(f"| {f['name']} | {ci(f['found'])} | {100 * f['d_found'][0]:+.1f} ({100 * f['d_found'][1]:+.1f} to {100 * f['d_found'][2]:+.1f}) | "
                 f"{f['fa_rate'][0]:.3f} ({100 * f['d_rate_rel']:+.0f}%) | {pc(f['frozen_curve_at_same_rate'])} | {100 * f['gain_vs_curve']:+.1f} | "
                 f"{pc(f['event_precision'])}, {f['events_per_day']:.0f} | {pc(f['found_severe'][0])} |")
    L += ["", f"### Score as a severity rank, base {BN[b]}, confirmation: collisions in range by the highest score in their window", ""]
    if b == "A":
        L += ["| score band | collisions | injured or killed | tow away | minutes slow at the nearest station in the next 90 |", "|---|---|---|---|---|"]
        for r in Rc["severity_bands"]:
            L.append(f"| {r['band']} | {r['n']} | {pc(r['severe'])} | {pc(r['tow'])} | {r['slow_after90_min']:.0f} |")
    else:
        L += ["| score band | collisions | ambulance en route | median logged duration, min | open 60 min or more | minutes slow 30-120 min after, per station | minutes slow at the nearest station in the next 90 |",
              "|---|---|---|---|---|---|---|"]
        for r in Rc["severity_bands"]:
            L.append(f"| {r['band']} | {r['n']} | {pc(r['severe'])} | {r['median_duration']:.0f} | {pc(r['dur60'])} | {r['queue_after']:.0f} | {r['slow_after90_min']:.0f} |")
    L += ["", f"### Event precision against the score, base {BN[b]}, confirmation", "",
          "| score threshold | everywhere: events per day | precision | found | inside X2: events per day | precision | found (of all collisions) |", "|---|---|---|---|---|---|---|"]
    for a, x in zip(Rc["precision_curve_all"], Rc["X2"]["precision_curve"]):
        L.append(f"| {a['th']:.2f} | {a['events_per_day']:.1f} | {ci([a['precision'], a['lo'], a['hi']])} | {pc(a['found_all'])} | {x['events_per_day']:.1f} | "
                 f"{ci([x['precision'], x['lo'], x['hi']])} | {pc(x['found_all'])} |")
    L.append("")
L = [x for x in L if not x.startswith("| DROP")]
hl.wt(os.path.join(ROOT, "summary_auto.md"), "\n".join(L) + "\n")
# results.md keeps the verdicts, the 2026 domain table, both fixes tables and both severity tables;
# the 2024 domain table and the precision curves stay in domains.md
txt = "\n".join(L)
i_dom = txt.index("## Domains, base 2026")
hl.wt(os.path.join(ROOT, "domains.md"), "# Domains, fixes, severity rank and precision curves (both bases)\n\n" + txt[i_dom:] + "\n")
keep, skip = [], False
for blk in ("\n" + txt[i_dom:]).split("\n##"):
    if not blk.strip():
        continue
    head = blk.split("\n")[0]
    if "Event precision against the score" in head or "Domains, base 2024" in head:
        if "Domains, base 2024" in head:
            keep.append("## Base 2024 (dispatch log): domain table in `domains.md`\n\n" + "\n".join(x for x in blk.split("\n")[1:] if x.startswith("- **")) + "\n")
        continue
    keep.append("##" + blk.rstrip() + "\n")
rd = lambda n: open(os.path.join(ROOT, n), encoding="utf-8").read() if os.path.exists(os.path.join(ROOT, n)) else ""
if rd("results_head.md"):
    hl.wt(os.path.join(ROOT, "results.md"), rd("results_head.md").rstrip() + "\n\n" + txt[:i_dom] + "\n".join(keep) + rd("results_tail.md"))

# ---------------- figure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(1, 3, figsize=(17, 5.2))
col = {"A": "#c0392b", "B": "#2c6fbb"}
lab = {"A": "1-14 Dec 2026 (live model, crash reports)", "B": "Dec 2024 (dispatch log)"}
for j, b in enumerate(("B", "A")):
    g = Tc["H1"][b]["groups"]
    x = np.arange(4) + (j - 0.5) * 0.38
    y = np.array([q["share"] for q in g]) * 100
    ax[0].bar(x, y, 0.36, color=col[b], label=lab[b], yerr=[y - [100 * q["lo"] for q in g], [100 * q["hi"] for q in g] - y], capsize=3)
    ax[0].plot(x, [100 * q["no_skill"] for q in g], "k_", ms=14, mew=2, label="no skill (same alarms, other weeks)" if j == 0 else None)
    for xi, q in zip(x, g):
        ax[0].text(xi, 1, f"n={q['n']}", rotation=90, ha="center", va="bottom", fontsize=7, color="white")
ax[0].set_xticks(np.arange(4))
ax[0].set_xticklabels(["sparse\n(>=50 mph, occ <3%)", "free\n(occ 3-7%)", "dense flowing\n(>=50 mph, occ >=7%)", "already congested\n(<50 mph)"], fontsize=9)
ax[0].set_ylabel("collisions found, % (1 false alarm per station-week)")
ax[0].set_title("Found share by traffic state in the 30 min before")
ax[0].legend(fontsize=8, loc="upper left")
for b in ("B", "A"):
    g = Tc["H3"][b]["groups"]
    xs = [100, 300, 500, 700, 1150, 2250][:len(g)]
    y = np.array([q["share"] for q in g]) * 100
    ax[1].errorbar(xs, y, yerr=[y - [100 * q["lo"] for q in g], [100 * q["hi"] for q in g] - y], fmt="o-", color=col[b], capsize=3, label=lab[b])
ax[1].axvline(800, color="gray", ls=":")
ax[1].text(820, ax[1].get_ylim()[1] * 0.93, "beyond the 800 m rule\n(2026 only)", fontsize=8, color="gray")
ax[1].set_xlabel("distance from the collision to the nearest measuring station, m (bin centres)")
ax[1].set_ylabel("collisions found, %")
ax[1].set_title("Found share by distance to the station")
ax[1].legend(fontsize=8)
for b in ("B", "A"):
    p = os.path.join(W, f"{b}_conc.npz")
    if os.path.exists(p):
        z = np.load(p)
        ax[2].plot(np.linspace(0, 100, len(z["same"])), 100 * z["same"], color=col[b], ls="-", label=f"{lab[b]}: stations ranked in the same period")
        ax[2].plot(np.linspace(0, 100, len(z["oos"])), 100 * z["oos"], color=col[b], ls="--", label="ranked by their discovery month (out of sample)")
ax[2].plot([0, 100], [0, 100], color="gray", lw=0.8)
ax[2].axvline(5, color="gray", ls=":")
ax[2].set_xlim(0, 60)
ax[2].set_xlabel("stations, % (worst first)")
ax[2].set_ylabel("false alarms, cumulative %")
ax[2].set_title("False-alarm concentration (weekly level)")
ax[2].legend(fontsize=7.5, loc="lower right")
fig.suptitle("Collision detector on freeway loop sensors: where it finds collisions and where its false alarms come from "
             "(confirmation periods, opened before; intervals = bootstrap over days)", fontsize=10)
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "figure.png"), dpi=130)
print("report written")
