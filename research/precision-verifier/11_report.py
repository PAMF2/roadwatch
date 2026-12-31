"""results.md and figure.png from the stored results (no number is typed by hand).

  python 11_report.py"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pc import ROOT, WORK, write_text
from pe import Ctx, RECALL_PTS, fmt_pct

I5 = RECALL_PTS.index(0.05)


def J(name, root=WORK):
    p = os.path.join(root, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def curve(span, name, num="la"):
    p = os.path.join(WORK, f"curve_{span}_{name}.npz")
    if not os.path.exists(p):
        return None
    z = np.load(p)
    den = DEN[span]
    n = z["n"].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        pr = z[num].sum(1) / n
    rec = z["found_col"].sum(1) / den
    ok = n >= 20
    return rec[ok], pr[ok]


def row(name, o, nov=None):
    r = "yes" if o.get("reached_on_november", True) else "**no** (highest kept)"
    novp = "" if nov is None else f"{fmt_pct(nov['prec_a'])} / {fmt_pct(nov['prec_b'])} / {fmt_pct(nov['prec_a_or_d'])}; {nov['events_per_day']:.1f} per day"
    return (f"| {name} | {r} | {novp} | {o['events_per_day']:.1f} [{o['events_per_day_ci'][0]:.1f}-{o['events_per_day_ci'][1]:.1f}] | "
            f"{fmt_pct(o['prec_a'], o['prec_a_ci'])} | {fmt_pct(o['chance_a'])} | {fmt_pct(o['prec_b'], o['prec_b_ci'])} | "
            f"{fmt_pct(o['chance_b'])} | {fmt_pct(o['prec_c'], o['prec_c_ci'])} | {fmt_pct(o['prec_d'], o['prec_d_ci'])} | "
            f"{fmt_pct(o['prec_a_or_d'], o['prec_a_or_d_ci'])} | {fmt_pct(o['chance_ad'])} | "
            f"{fmt_pct(o['found_col_cov'], o['found_col_cov_ci'], 2)} / {fmt_pct(o['found_col_all'], d=2)} | "
            f"{fmt_pct(o['found_l2_cov'], o['found_l2_cov_ci'], 2)} | {fmt_pct(o['found_any_cov'], o['found_any_cov_ci'], 2)} | "
            f"{o['delay_q'][0]:.0f} / {o['delay_q'][1]:.0f} / {o['delay_q'][2]:.0f} | {fmt_pct(o['before_log_b'])} | "
            f"{fmt_pct(o['logged_before_fire'])} |")


HEAD = ("| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | "
        "(a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | "
        "collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | "
        "delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |\n"
        "|" + "---|" * 18)


def dd(x, i=I5):
    if x is None or not np.isfinite(x["diff"][i]):
        return "-"
    return f"{100 * x['diff'][i]:+.1f} [{100 * x['lo'][i]:+.1f}, {100 * x['hi'][i]:+.1f}]"


def fixed_line(name, f, keys=("la", "lb", "lad")):
    return f"| {name} | " + " | ".join(" / ".join(fmt_pct(v) for v in f[k]) for k in keys) + " |"


T = J("test_aug.json")
F = J("frozen.json", ROOT)
S1 = J("stage1_val.json")
V = J("verifier.json")
SY = J("synth.json")
PO = J("policy.json")
FA = J("false_verifier_aug.json")
NCJ = J("nocontext.json")
JUL = J("july.json")
MAINJ = J("main.json")
LCV = J("learning_curve.json")
CHV = J("chance_val.json")
CHA = J("chance_aug.json")
MAIN = F["main"]
OTHER = "nc" if MAIN == "ctx" else "ctx"
FT = F["variants"][MAIN]["thresholds"]
VNAME = {"ctx": "all sensor inputs", "nc": "no clock or place inputs"}
JS = "_j" if JUL else ""
SFX = {"ctx": "" + JS, "nc": "_nc" + JS}
FS = J("false_stage1.json")
FV = J("false_verifier.json")
OP = J("test_opened.json", ROOT)
AL = J("alive.json")
# denominators (coverable collisions) from the stored contexts
DEN = {sp: float(Ctx(sp).den["col_cov"].sum()) for sp in ("val", "aug")}

# ------------------------------------------------------------------ figure
fig, ax = plt.subplots(1, 3, figsize=(18, 5.6))
stages = [("stage1", "first stage (DetectorXT score)", "k", "-"), ("mine0", "verifier, mining round 0", "#9ecae1", "-"),
          ("mine1", "verifier, mining round 1 (hardest tenth added)", "#3182bd", "-"),
          ("allneg", "verifier, all negatives (40 days)", "#d62728", ":"), ("ver_a_nc", "verifier without context inputs (40 days)", "#8c564b", ":"),
          ("ver_a" + SFX[MAIN], f"verifier + July ({VNAME[MAIN]}) = frozen", "#d62728", "-"),
          ("ver_a_syn", "verifier + July + synthetic", "#2ca02c", "-"),
          ("rule_k2", "2 steps in a row", "#ff7f0e", ":"), ("policy", "stopping policy", "#9467bd", "--")]
for name, lab, col, ls in stages:
    c = curve("val", name)
    if c is not None:
        ax[0].plot(100 * c[0], 100 * c[1], ls, color=col, label=lab, lw=1.6)
ax[0].set_title("November 2024 (validation): precision (a), all stages")
for a_, num, ttl in ((ax[1], "la", "August 2024 (sealed): precision (a) any incident"), (ax[2], "lb", "August 2024 (sealed): precision (b) collision")):
    for name, lab, col in (("stage1", "first stage", "k"), (f"final_{MAIN}_a", "verifier head (a)", "#d62728"),
                           (f"final_{MAIN}_b", "verifier head (b)", "#1f77b4"), (f"final_{MAIN}_ad", "verifier head (a or d)", "#2ca02c"),
                           (f"final_{OTHER}_a" if num == "la" else f"final_{OTHER}_b", f"second variant ({VNAME[OTHER]})", "#8c564b")):
        c = curve("aug", name, num)
        if c is not None:
            a_.plot(100 * c[0], 100 * c[1], color=col, label=lab, lw=1.6)
    c = curve("aug", f"final_{MAIN}_ad", "lad")
    if c is not None and num == "la":
        a_.plot(100 * c[0], 100 * c[1], "--", color="#2ca02c", label="head (a or d): precision (a) or (d)", lw=1.4)
    c = curve("aug", "stage1", "lad")
    if c is not None and num == "la":
        a_.plot(100 * c[0], 100 * c[1], "--", color="k", label="first stage: precision (a) or (d)", lw=1.0)
    a_.set_title(ttl)
for a_ in ax:
    for y in (90, 80, 70, 50):
        a_.axhline(y, color="0.8", lw=0.8)
    a_.set_xscale("log")
    a_.set_xlim(0.2, 50)
    a_.set_ylim(20, 100)
    a_.set_xlabel("coverable collisions found, % (log scale)")
    a_.set_ylabel("precision of alarm events, %")
    a_.legend(fontsize=8, loc="lower left")
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "figure.png"), dpi=130)

# ------------------------------------------------------------------ results.md
lg = T["logged"]
L = ["# Precision of the freeway incident detector: verifier, mining, synthetic incidents, stopping rule\n",
     f"Sealed month: **August 2024**, opened once ({OP['opened_at']}) with `frozen.json` (thresholds set on November 2024). "
     f"Train 22 September - 31 October 2024; validation November 2024. 8 districts, 8,601 mainline sensors "
     f"({AL['aug']['alive']:,} measuring at least half of August). Truth: the complete highway patrol dispatch log. "
     "Definitions: `plan.md` section 2 and addition 1. Every number here is written by `11_report.py` from the stored results.\n",
     f"August: {lg['col_all']:.0f} collisions logged ({lg['col_cov']:.0f} coverable = a measuring sensor of the route within 3 km), "
     f"{lg['l2_all']:.0f} traffic-affecting incidents ({lg['l2_cov']:.0f} coverable), {lg['any_all']:.0f} incidents of any type "
     f"({lg['any_cov']:.0f} coverable). Candidate steps (first-stage score >= 1.0): {T['candidate_steps']:,}; all of them as events: "
     f"{T['all_candidates']['events_per_day']:.0f} per day, precision (a) {fmt_pct(T['all_candidates']['prec_a'])}, (b) "
     f"{fmt_pct(T['all_candidates']['prec_b'])}; they find {fmt_pct(T['all_candidates']['found_col_cov'])} of the coverable collisions "
     "(the ceiling of the pipeline).\n",
     "(a) = any logged incident on the route within 3 km, 30 min before to 60 after the event; (b) = a collision, same window; "
     "(c) = a collision within 800 m, event 5 min before to 30 after its log; (d) = an incident up to 10 km downstream of the head "
     "of the queue, 120 min before to 60 after. Chance = the same events against the log moved by whole weeks. Intervals: "
     "bootstrap over days, 95%.\n"]
names = {"a": "verifier head (a)", "b": "verifier head (b)", "ad": "verifier head (a or d)"}
L += [f"Frozen pipeline: first-stage score >= {F['candidate_cut']} -> verifier ({VNAME[MAIN]}; fitted on 22 September - 31 October"
      + (" and July" if JUL else "") + " 2024) -> fire at score >= threshold -> alarm -> event. "
      f"Second line: the verifier with {VNAME[OTHER]}.\n"]
L.append("## In short (August, sealed; main variant)\n")
PK = {"a": "prec_a", "b": "prec_b", "ad": "prec_a_or_d"}
CK = {"a": "chance_a", "b": "chance_b", "ad": "chance_ad"}
for h in ("a", "b", "ad"):
    lab = "a or d" if h == "ad" else h
    for t in ("90", "80", "70", "50"):
        o = T["heads"][h]["targets"].get(t)
        if o is None:
            continue
        p, ci = o[PK[h]], o[PK[h] + "_ci"]
        s1o = T["stage1"]["targets"].get(f"l{h}_{t}")
        bar = "" if s1o is None else (f" First stage alone at its own November threshold: {fmt_pct(s1o[PK[h]], s1o[PK[h] + '_ci'])}, "
                                      f"{s1o['events_per_day']:.1f} events per day, {fmt_pct(s1o['found_col_cov'], d=2)} of coverable collisions.")
        tg = int(t) / 100
        st = ("above the target, interval too" if ci[0] >= tg else "at the target, but the interval reaches below it" if p >= tg
              else "below the target, which is inside the interval" if ci[1] >= tg else "below the target")
        L.append(f"- **{t}% under ({lab})**: on November {'reached' if o['reached_on_november'] else 'not reached (highest setting kept)'}; "
                 f"on August {fmt_pct(p, ci)} ({st}; chance {fmt_pct(o[CK[h]])}), "
                 f"{o['events_per_day']:.1f} events per day in the 8 districts, finding {fmt_pct(o['found_col_cov'], d=2)} of the coverable "
                 f"collisions ({fmt_pct(o['found_col_all'], d=2)} of all logged), {fmt_pct(o['found_l2_cov'], d=2)} of the coverable "
                 f"traffic-affecting incidents and {fmt_pct(o['found_any_cov'], d=2)} of the coverable incidents of any type.{bar}")
L.append("")
o80, o90 = T["heads"]["a"]["targets"]["80"], T["heads"]["a"]["targets"]["90"]
L += [f"**When it fires.** At the 80% level under (a) the event comes {o80['delay_q'][1]:.0f} minutes (median; quartiles "
      f"{o80['delay_q'][0]:.0f}-{o80['delay_q'][2]:.0f}) after the logged minute of the matched collision; {fmt_pct(o80['before_log_b'])} of the "
      f"matched events fire before that minute, and {fmt_pct(o80['logged_before_fire'])} of the events true by (a) already had an incident "
      f"in the log when they fired (at the strictest level: {fmt_pct(o90['logged_before_fire'])}). So at high precision the events mostly "
      "confirm, from the traffic, what the dispatch log already holds; they rarely come first.\n"]
for h in ("a", "b", "ad"):
    lab = "a or d" if h == "ad" else h
    L += [f"## August, sealed: targets under ({lab}), {names[h]}\n", HEAD]
    for t in ("90", "80", "70", "50"):
        if t in T["heads"][h]["targets"]:
            L.append(row(f"{t}% under ({lab})", T["heads"][h]["targets"][t], FT[h][t]["november"]))
    L.append("")
L += [f"## August, sealed: second variant ({VNAME[OTHER]}), same rule\n", HEAD]
for h in ("a", "b", "ad"):
    lab = "a or d" if h == "ad" else h
    for t in ("90", "80", "70", "50"):
        if t in T["variants"][OTHER][h]["targets"]:
            L.append(row(f"{t}% under ({lab})", T["variants"][OTHER][h]["targets"][t], F["variants"][OTHER]["thresholds"][h][t]["november"]))
L.append("")
L += ["## August, sealed: the first stage alone at its own November thresholds (the bar)\n", HEAD]
for k, o in T["stage1"]["targets"].items():
    kind, t = k.split("_")
    L.append(row(f"{t}% under ({'a or d' if kind == 'lad' else kind[1]})", o, S1["targets"][k]))
L += ["", "## Precision at fixed found shares of coverable collisions (1% / 2% / 5% / 10%)\n",
      "| | (a) | (b) | (a) or (d) |", "|---|---|---|---|",
      fixed_line("November, first stage", S1["fixed"])]
if CHV:
    for h in ("a", "b", "ad"):
        c = CHV.get(f"verifier head ({h}{'' if MAIN == 'ctx' else '_nc'})")
        if c:
            L.append(fixed_line(f"November, {names[h]} (frozen)", c))
L.append(fixed_line("August, first stage", T["stage1"]["fixed"]))
for h in ("a", "b", "ad"):
    L.append(fixed_line(f"August, {names[h]}", T["heads"][h]["fixed"]))
L += ["", "August, verifier minus first stage at 5% found (points, paired day-bootstrap): head (a) under (a) "
      f"{dd(T['heads']['a']['vs_stage1']['la'])}; head (b) under (b) {dd(T['heads']['b']['vs_stage1']['lb'])}; head (a or d) under "
      f"(a or d) {dd(T['heads']['ad']['vs_stage1']['lad'])}. At 2% found: {dd(T['heads']['a']['vs_stage1']['la'], 1)}; "
      f"{dd(T['heads']['b']['vs_stage1']['lb'], 1)}; {dd(T['heads']['ad']['vs_stage1']['lad'], 1)}.\n"]
L += ["## What each technique added (November, precision at 5% of coverable collisions found, points)\n",
      "| technique | compared with | (a) | (b) | kept |", "|---|---|---|---|---|"]
if V:
    L.append(f"| second-stage verifier, all inputs, 40 training days | first stage | {dd(V['verifier_vs_stage1']['la'])} | "
             f"{dd(V['head_b']['vs_stage1']['lb'])} (head b) | {'yes' if MAIN == 'ctx' else 'second line'} |")
if NCJ:
    L.append(f"| second-stage verifier without clock and place inputs, 40 days | first stage | {dd(NCJ['a']['vs_stage1'])} | "
             f"{dd(NCJ['b']['vs_stage1'])} (head b) | {'yes' if MAIN == 'nc' else 'second line'} |")
if JUL:
    ja, jb = JUL["heads"][f"{MAIN}_a"], JUL["heads"][f"{MAIN}_b"]
    L.append(f"| July added to the training rows (71 days instead of 40) | the same verifier on 40 days | {dd(ja['vs_without_july'])} | "
             f"{dd(jb['vs_without_july'])} (head b) | yes (rule of addition 2) |")
    L.append(f"| **frozen verifier** (main variant, 71 days) | first stage | {dd(ja['vs_stage1'])} | {dd(jb['vs_stage1'])} (head b) | yes |")
if V:
    for r in V["rounds"][1:]:
        L.append(f"| hard-negative mining, round {r['round']} (the highest-scored negatives added, {r['negatives']:,} in all) | round 0 "
                 f"(a random tenth of the negatives) | {dd(r['vs_round0']['la'])} | {dd(r['vs_round0']['lb'])} | no (rounds stopped) |")
    L.append(f"| round 0 of the mining (a random tenth of the negatives) | all negatives at once | {dd(V['mined_vs_all']['la'])} | "
             f"{dd(V['mined_vs_all']['lb'])} | {'yes' if V['recipe'] == 'mined' else 'no: all negatives kept'} |")
if SY:
    b = SY["variants"][SY["best_variant"]]["vs_real_only"]
    L.append(f"| synthetic incidents (best of 3 variants: {SY['best_variant']}) | verifier on real steps only | {dd(b['la'])} | {dd(b['lb'])} | "
             f"{'yes' if SY['helps'] else 'no'} |")
if PO:
    L.append(f"| stopping policy (fitted Q iteration) | best simple rule (k = {PO['best_k']}) on the same episodes | "
             f"{dd(PO['policy_vs_best_k']['la'])} | {dd(PO['policy_vs_best_k']['lb'])} | {'yes' if PO['policy_kept'] else 'no'} |")
    L.append(f"| 2 steps in a row | 1 step, same episodes | {dd(PO['k_vs_k1']['k2'])} | | {'yes' if PO['k_kept'] == 2 else 'no'} |")
    L.append(f"| 3 steps in a row | 1 step, same episodes | {dd(PO['k_vs_k1']['k3'])} | | {'yes' if PO['k_kept'] == 3 else 'no'} |")
L.append("")
if V:
    L += ["Mining rounds (November): " + "; ".join(
        f"round {r['round']} ({r['negatives']:,} negatives) (a) at 5% found {fmt_pct(r['fixed']['la'][I5])}" for r in V["rounds"]) +
        f"; all {V['rows_train'] - V['pos_a']:,} negatives at once {fmt_pct(V['all']['fixed']['la'][I5])}. Details: `verifier.md`.\n"]
if SY:
    rl = SY["realism"]
    L += ["Synthetic incidents: " + "; ".join(f"generator version {v}: a classifier tells synthetic from real positive steps with AUC {r['auc']:.3f}"
                                              for v, r in rl.items()) +
          f". {SY['labels']['sites_with_positive']:,} of {SY['generator']['sites']:,} drawn sites gave a positive candidate step. "
          "Details: `synth.md`.\n"]
if MAINJ:
    sk = MAINJ["skill_a_at_5pct_found"]
    L += [f"Choice of the main variant (November, skill (a) = (precision - chance) / (1 - chance) at 5% found): all inputs "
          f"{fmt_pct(sk['ctx'])}, without clock and place inputs {fmt_pct(sk['nc'])}, first stage {fmt_pct(sk['first stage'])}. "
          f"Main: **{VNAME[MAIN]}**.\n"]
if LCV:
    L += ["Learning curve (November, precision (a) at 5% found, verifier fitted on a part of the 40 days): " +
          "; ".join(f"{k} {fmt_pct(v['la'][I5])}" for k, v in LCV.items()) + ". Half the days cost about 2 points, so July was added.\n"]


def chance_table(C, title):
    out = [title, "", "| score | found share of coverable collisions | events per day | (a) | chance (a) | skill (a) | (b) | chance (b) | skill (b) | (c) strict | (a) or (d) | chance | skill |",
           "|" + "---|" * 13]
    for name, c in C.items():
        for i in (1, 2):
            sk = c["skill"][i]
            out.append(f"| {name} | {100 * RECALL_PTS[i]:.0f}% | {c['events_per_day'][i]:.1f} | {fmt_pct(c['la'][i])} | {fmt_pct(c['cha'][i])} | "
                       f"{fmt_pct(sk[0])} | {fmt_pct(c['lb'][i])} | {fmt_pct(c['chb'][i])} | {fmt_pct(sk[1])} | {fmt_pct(c['lc'][i])} | "
                       f"{fmt_pct(c['lad'][i])} | {fmt_pct(c['chad'][i])} | {fmt_pct(sk[2])} |")
    return out + [""]


L += ["## How much is chance?\n",
      "Chance = the same events against the log moved by whole weeks (place and clock kept). Skill = (precision - chance) / "
      "(1 - chance). `a_nc` etc. = the variant without clock and place inputs.\n"]
if CHA:
    L += chance_table(CHA, "August (sealed):")
if CHV:
    L += chance_table(CHV, "November (validation):")
if V and "log_a" in V:
    L += [f"Log inputs (apart): adding 'minutes since the last incident logged nearby' gives precision (a) "
          f"{' / '.join(fmt_pct(v) for v in V['log_a']['fixed']['la'])} at 1 / 2 / 5 / 10% found on November. This is a join of candidates "
          "with the log (an incident logged in the last 30 minutes satisfies (a) by definition), not a detection.\n"]
if FA:
    order = [("time", "an incident on the route within 3 km, but 30-180 min before or 60-180 min after"),
             ("far", "an incident on the route 3-10 km away"), ("other_road", "an incident on another road within 3 km"),
             ("works", "closure, works or traffic control within 10 km"), ("fault", "sensor fault signature"),
             ("recurring", "recurring slowdown at this clock"), ("holiday", "holiday"), ("unknown", "none of these")]
    L += ["## What the remaining false events are\n",
          f"August, verifier head (a): the {FA['n']} highest-score events with no incident by (a) (taken at threshold {FA['threshold']:.2f}, "
          f"{FA['events']} events): " + "; ".join(f"{FA['first'][k]} {txt}" for k, txt in order if FA["first"].get(k)) +
          f". {100 * FA['d_share']:.0f}% of them are matched by rule (d). List: `false_verifier_aug.md`."]
    if FS:
        L.append(f"\nNovember, first stage (step 2, `false_stage1.md`), same classes: " + "; ".join(f"{FS['first'][k]} {txt}" for k, txt in order if FS["first"].get(k)) +
                 f"; {100 * FS['d_share']:.0f}% matched by rule (d).")
    if FV:
        L.append(f"\nNovember, verifier head (a) (`false_verifier.md`): " + "; ".join(f"{FV['first'][k]} {txt}" for k, txt in order if FV["first"].get(k)) +
                 f"; {100 * FV['d_share']:.0f}% matched by rule (d).")
    L.append("")
extra = os.path.join(ROOT, "results_notes.md")
if os.path.exists(extra):
    L.append(open(extra, encoding="utf-8").read())
write_text(os.path.join(ROOT, "results.md"), "\n".join(L) + "\n")
print("written results.md, figure.png")
