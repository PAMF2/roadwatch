"""results.md and figure.png from the journal and the saved runs (no scoring here).
  python report.py            needs frozen.json and runs/test/*.json
  python report.py --dry      the same layout with the validation runs in place of the sealed ones (check only)"""
import json
import os
import sys

import evaluate as E

HERE = os.path.dirname(os.path.abspath(__file__))
DRY = "--dry" in sys.argv
PH = "val" if DRY else "test"
LV = ("day", "week", "month")
NAMES = {"c_003": "boosting seed (baseline's inputs)", "c_000": "rule R1 (1 - speed / usual)",
         "c_001": "rule R2 (10-minute fall, downstream quiet)", "c_002": "California algorithm"}


def rj(*p):
    with open(os.path.join(HERE, *p), encoding="utf-8") as f:
        return json.load(f)


def pc(x, d=1):
    return "n/a" if x is None or x != x else f"{100 * x:.{d}f}%"


def main():
    E._core()
    np = E.np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    J = [json.loads(l) for l in open(os.path.join(HERE, "journal.jsonl"), encoding="utf-8") if l.strip()]
    fz = rj("frozen.json")
    frozen, comps = fz["frozen"], fz["comparators"]
    label = lambda n: f"EVOLVE frozen ({n})" if n == frozen else NAMES.get(n, n)
    L = []
    w = L.append
    w("# Search over detector programs: results" + (" (DRY RUN ON VALIDATION, not the sealed days)" if DRY else ""))
    w("")
    head = os.path.join(HERE, "results_head.md")
    if os.path.exists(head) and not DRY:
        L.append(open(head, encoding="utf-8").read())
    w("Every number below is read from files written by `evaluate.py` (measures: the base's `ev26.Ev`, district 04).")
    w("Share = share of in-range collisions with an alarm starting at a near station from 5 min before to 30 min")
    w("after the recorded time. Levels = thresholds allowing 1 false alarm per station per day, week, month.")
    w("")
    # ------------------------------------------------------------------ search curve
    w("## 1. The search")
    w("")
    ok = [e for e in J]
    seed_obj = next(e["objective"] for e in J if e["id"] == "c_003")
    w(f"{len(J)} candidates were scored on the search split (fit 1-14 Nov, scored 15-21 Nov, "
      f"{J[0]['table']['day']['n']} collisions). Objective = mean share over the three levels. "
      f"Boosting seed: {100 * seed_obj:.2f}.")
    w("")
    w("| # | candidate | parent | objective | best so far | day / week / month | time (s) | change |")
    w("|---|---|---|---|---|---|---|---|")
    best, curve = 0.0, []
    for e in ok:
        best = max(best, e["objective"])
        curve.append(best)
        t = e["table"]
        cells = " / ".join(f"{100 * t[lv]['share']:.1f}" if lv in t else "n/a" for lv in LV)
        flag = "" if e["status"] == "ok" else f" **{e['status']}**"
        w(f"| {e['n']} | {e['id']} | {e['parent'] or 'seed'} | {100 * e['objective']:.2f}{flag} | {100 * best:.2f} | {cells} | "
          f"{e['time_s']} | {e['change']} |")
    w("")
    steps = [(e["n"], e["id"], e["objective"]) for e, b in zip(ok, curve) if e["objective"] == b and e["status"] == "ok"]
    w("Best objective against candidate number (each new record): "
      + "; ".join(f"#{n} {i} {100 * o:.2f}" for n, i, o in steps) + ".")
    w("")
    w("Checks of the evaluator (not candidates, not in the journal): random scores gave "
      f"{100 * rj('runs', 'search', 'x_random.json')['objective']:.2f}; two candidates that read the future "
      f"(`x_peek`: speed of the next 10 minutes; `x_peek2`: statistics of the whole view) were both flagged as leaks "
      f"and scored 0 (unchecked they would have scored "
      f"{100 * rj('runs', 'search', 'x_peek.json')['objective_unchecked']:.1f} and "
      f"{100 * rj('runs', 'search', 'x_peek2.json')['objective_unchecked']:.1f}).")
    w("")
    # ------------------------------------------------------------------ validation
    w("## 2. Validation (fit 1-21 Nov, scored 22-30 Nov), once per model")
    w("")
    w("| model | search objective | validation objective | day | week | month |")
    w("|---|---|---|---|---|---|")
    for n in fz["top3"] + comps:
        r = rj("runs", "val", n + ".json")
        so = rj("runs", "search", n + ".json")["objective"]
        cells = " | ".join(f"{pc(r['table'][lv]['share'])} ({pc(r['table'][lv]['ci'][0])} to {pc(r['table'][lv]['ci'][1])})"
                           if r["table"].get(lv) else "n/a" for lv in LV)
        mark = " **(frozen)**" if n == frozen else (" (top 3)" if n in fz["top3"] else "")
        w(f"| {label(n) if n not in fz['top3'] or n == frozen else n}{mark} | {100 * so:.2f} | {100 * r['objective']:.2f} | {cells} |")
    nval = rj("runs", "val", frozen + ".json")["n_collisions"]
    w("")
    w(f"{nval} collisions in range. Thresholds are set on these same nine days, so the shares are optimistic. "
      f"Rule of the freeze: {fz['rule']}. Frozen at {fz['written_utc']} UTC.")
    w("")
    # ------------------------------------------------------------------ sealed test
    R = {n: rj("runs", PH, n + ".json") for n in [frozen] + comps}
    D = {n: np.load(os.path.join(HERE, "runs", PH, n + "_det.npz")) for n in R}
    ev = E.Ev(E.PHASES[PH]["span"], E.DISTS)
    assert all(np.array_equal(D[n]["cids"], ev.cids) for n in D)
    w("## 3. " + ("Sealed days 1-14 Dec, scored once, thresholds from validation" if not DRY else "DRY: validation in place of the sealed days"))
    w("")
    w(f"{ev.nC} collisions in range, district 04. Intervals: bootstrap by day and by station, the wider of the two.")
    w("")
    for lv in LV:
        w(f"**1 false alarm per station per {lv}** (target {E.c26.TARGETS[lv]:.3f} per station-day)")
        w("")
        w("| model | share detected | interval | false alarms per station-day | no skill, other weeks | no skill, uniform | median delay (min) | difference to boosting seed |")
        w("|---|---|---|---|---|---|---|---|")
        for n in R:
            c = R[n]["table"][lv]
            if n == "c_003":
                dtxt = "-"
            else:
                d = D[n]["det_" + lv].astype(float) - D["c_003"]["det_" + lv].astype(float)
                m, _, _, ci = ev.boot(d)
                dtxt = f"{100 * m:+.1f} ({100 * ci[0]:+.1f} to {100 * ci[1]:+.1f})"
            w(f"| {label(n)} | {pc(c['share'])} ({c['detected']} of {c['n']}) | {pc(c['ci'][0])} to {pc(c['ci'][1])} | "
              f"{c['fa_rate']:.3f} ({c['fa_ci'][0]:.3f} to {c['fa_ci'][1]:.3f}) | {pc(c['base_weeks'])} | {pc(c['base_uniform'])} | "
              f"{c['median_delay']} | {dtxt} |")
        w("")
    # paired difference to the best classic rule, and the verdict words of the plan
    w("Paired differences of the frozen candidate (same collisions; positive = frozen candidate finds more):")
    w("")
    w("| level | minus boosting seed | minus best classic rule | false-alarm rate obtained / target | words of the plan |")
    w("|---|---|---|---|---|")
    for lv in LV:
        df = D[frozen]["det_" + lv].astype(float)
        m1, _, _, c1 = ev.boot(df - D["c_003"]["det_" + lv].astype(float))
        rule = max(("c_000", "c_001", "c_002"), key=lambda n: R[n]["table"][lv]["share"])
        m2, _, _, c2 = ev.boot(df - D[rule]["det_" + lv].astype(float))
        ratio = R[frozen]["table"][lv]["fa_rate"] / E.c26.TARGETS[lv]
        verdict = "better than boosting" if (c1[0] > 0 and ratio <= 1.5) else ("worse than boosting" if c1[1] < 0 else "not shown to be better than boosting")
        w(f"| {lv} | {100 * m1:+.1f} ({100 * c1[0]:+.1f} to {100 * c1[1]:+.1f}) | {100 * m2:+.1f} ({100 * c2[0]:+.1f} to {100 * c2[1]:+.1f}) vs {rule} | "
          f"{ratio:.2f} | {verdict} |")
    w("")
    obj = {n: float(np.mean([R[n]["table"][lv]["share"] for lv in LV])) for n in R}
    w("Mean over the three levels: " + "; ".join(f"{label(n)} {100 * obj[n]:.2f}" for n in R) + ".")
    w("")
    tail = os.path.join(HERE, "results_tail.md")
    if os.path.exists(tail):
        L.append(open(tail, encoding="utf-8").read())
    with open(os.path.join(HERE, "results_dry.md" if DRY else "results.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    # ------------------------------------------------------------------ figure
    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    xs = [e["n"] for e in ok]
    ax[0].scatter(xs, [100 * e["objective"] for e in ok], s=18, color="gray", label="candidate")
    ax[0].step(xs, [100 * c for c in curve], where="post", color="C0", lw=2, label="best so far")
    ax[0].axhline(100 * seed_obj, color="C1", ls="--", label="boosting seed")
    ax[0].set_xlabel("candidate number")
    ax[0].set_ylabel("objective on the search split (%)")
    ax[0].set_title("Search curve (fit 1-14 Nov, scored 15-21 Nov)")
    ax[0].set_ylim(0, None)
    ax[0].legend(loc="lower right")
    import pandas as pd
    for i, n in enumerate([frozen, "c_003", "c_000", "c_001", "c_002"]):
        cv = pd.read_csv(os.path.join(HERE, "runs", PH, n + "_curve.csv"))
        cv = cv[cv.fa_rate > 0].sort_values("fa_rate")
        env = cv.groupby("fa_rate").share.max().cummax()
        ax[1].plot(env.index, 100 * env.values, color=f"C{i}", lw=2 if i < 2 else 1, label=label(n))
        for lv in LV:
            c = R[n]["table"][lv]
            ax[1].plot([c["fa_rate"]], [100 * c["share"]], "o", color=f"C{i}", ms=6 if i < 2 else 4)
    for lv in LV:
        ax[1].axvline(E.c26.TARGETS[lv], color="k", ls=":", lw=0.7)
    ax[1].set_xscale("log")
    ax[1].set_xlim(0.01, 6)
    ax[1].set_xlabel("false alarms per station per day")
    ax[1].set_ylabel("share of collisions detected (%)")
    ax[1].set_title(("Sealed days 1-14 Dec" if not DRY else "DRY: validation") + ": curve; dots = frozen thresholds")
    ax[1].legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "figure_dry.png" if DRY else "figure.png"), dpi=130)


if __name__ == "__main__":
    main()
