"""Builds results.md from the runner output the parent wrote to inbox/batch_K.txt (and inbox/final.txt).
Every number of results.md comes from an AR_RESULT, AR_CONFIRM or AR_SEALED line; the reading text comes from
results_notes.md (written by hand after the last batch).   python make_results.py
"""
import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def lines(tag):
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, "inbox", "*.txt"))):
        for line in open(p, encoding="utf-8", errors="replace"):
            m = re.search(tag + r" (\{.*\})", line)
            if m:
                try:
                    j = json.loads(m.group(1))
                except json.JSONDecodeError:
                    continue
                j["_file"] = os.path.basename(p)
                out.append(j)
    return out


def f(x, nd=2, plus=False):
    if x is None or (isinstance(x, float) and x != x):
        return "-"
    return f"{x:+.{nd}f}" if plus else f"{x:.{nd}f}"


def ci(j):
    c = j.get("dM_ci")
    return f"{f(j.get('dM'), 2, True)} ({f(c[0], 2, True)} to {f(c[1], 2, True)})" if c and c[0] is not None else "-"


res = {}
for j in lines("AR_RESULT"):
    res[(j["b"], j["exp"])] = j
rows = sorted(res.values(), key=lambda j: j["b"])
order = []                                   # run order = order of appearance in each batch file
for b in sorted({j["b"] for j in rows}):
    order += [j for j in rows if j["b"] == b]
conf = {}
for j in lines("AR_CONFIRM"):
    conf.setdefault(j["_file"], []).append(j)
sealed = lines("AR_SEALED")
freeze = lines("AR_FREEZE")

L = ["# Autoresearch loop for the freeway collision detector: results", "",
     "Built by `make_results.py` from the runner output in `inbox/`. Definitions, split, metric and budget: `plan.md` "
     "(fixed before the first number; three dated additions). Reasons and lessons of every experiment: `journal.md`. "
     "M = mean share of in-range collisions found at 1 false alarm per sensor per day / week / month on the search "
     "slice (1-15 Nov 2024, 4,716 collisions), thresholds chosen on that slice; dM = M minus the bar of the same batch, "
     "95% interval by day bootstrap; Meq = the same mean when the experiment may not exceed the bar's own false-alarm "
     "rates; P5 / P20 = precision of the alarm events at 5 / 20 events per day; PF5 = precision at the threshold where "
     "the events find 5% of the coverable collisions.", ""]
notes = os.path.join(HERE, "results_notes.md")
if os.path.exists(notes):
    L += [open(notes, encoding="utf-8").read().rstrip(), ""]

L += ["## Search curve (best M so far against experiment number, controls and over-budget runs not counted as best)", "",
      "| # | batch | experiment | status | seconds | M | best so far | by |", "|---|---|---|---|---|---|---|---|"]
best, best_by, n = None, "", 0
curve = []
for j in order:
    n += 1
    elig = j.get("status") == "ok" and j.get("M") is not None and (j.get("family") != "control" or best is None)
    if elig and (best is None or j["M"] > best):
        best, best_by = j["M"], j["exp"]
    curve.append((n, best))
    L.append(f"| {n} | {j['b']} | {j['exp']} | {j.get('status')} | {f(j.get('sec'), 0)} | {f(j.get('M'))} | {f(best)} | {best_by} |")
L.append("")
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4))
    xs = [k for k, _ in curve]
    ax.step(xs, [b for _, b in curve], where="post", color="black", label="best M so far")
    ax.scatter(xs, [j.get("M") if j.get("M") is not None else float("nan") for j in order], s=14, color="tab:blue", label="each experiment")
    bars = [j["M"] for j in order if j["exp"] == "e01_bar" and j.get("M") is not None]
    if bars:
        ax.axhline(bars[0], color="gray", ls=":", label="bar")
        ax.set_ylim(max(min(bars[0] - 6, min(b for _, b in curve if b)), 0), max(b for _, b in curve if b) + 1)
    ax.set_xlabel("experiment number")
    ax.set_ylabel("M (%)")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "search_curve.png"), dpi=130)
    L += ["Figure: `search_curve.png` (points below the axis are networks or rules far under the bar).", ""]
except Exception as e:
    L += [f"(no figure: {type(e).__name__})", ""]

for b in sorted({j["b"] for j in order}):
    sub = [j for j in order if j["b"] == b]
    second = any("Meq" in j for j in sub)
    L += [f"## Batch {b}", "",
          "| experiment | family | status | s | M | day / week / month | dM (interval) | a2 | skill | P5 / P20 any | P5 / P20 collision |"
          + (" Meq | PF2 | PF5 (events per day) |" if second else ""),
          "|---|---|---|---|---|---|---|---|---|---|---|" + ("---|---|---|" if second else "")]
    for j in sub:
        row = (f"| {j['exp']} | {j['family']} | {j.get('status')} | {f(j.get('sec'), 0)} | {f(j.get('M'))} | "
               f"{f(j.get('day'))} / {f(j.get('week'))} / {f(j.get('month'))} | {ci(j)} | {f(j.get('a2'))} | {f(j.get('skill'))} | "
               f"{f(j.get('P5'), 1)} / {f(j.get('P20'), 1)} | {f(j.get('P5c'), 1)} / {f(j.get('P20c'), 1)} |")
        if second:
            row += f" {f(j.get('Meq'))} | {f(j.get('PF2'), 1)} | {f(j.get('PF5'), 1)} ({f(j.get('PF5n'), 1)}) |"
        L.append(row)
    var = [(j["exp"], k[4:], v) for j in sub for k, v in (j.get("x") or {}).items() if k.startswith("var_")]
    if var:
        L += ["", "Variants printed by the same experiments (not eligible for the keep rule):", "",
              "| experiment | variant | M | day / week / month | dM | P5 / P20 | Meq | PF5 |", "|---|---|---|---|---|---|---|---|"]
        for e, k, v in var:
            lv = v.get("lv") or [None, None, None]
            L.append(f"| {e} | {k} | {f(v.get('M'))} | {f(lv[0])} / {f(lv[1])} / {f(lv[2])} | {f(v.get('dM'), 2, True)} | "
                     f"{f(v.get('P5'), 1)} / {f(v.get('P20'), 1)} | {f(v.get('Meq'))} | {f(v.get('PF5'), 1)} |")
    err = [j for j in sub if j.get("status") == "error"]
    for j in err:
        L += ["", f"`{j['exp']}` failed: {(j.get('x') or {}).get('error', '')}"]
    L.append("")

if conf:
    L += ["## Confirmation slice (16-30 Nov 2024, 4,844 collisions; thresholds frozen on the search slice; used once per batch)", "",
          "| batch file | experiment | M | day / week / month | dM against the bar (interval) | skill | P5 (events) | P20 (events) |",
          "|---|---|---|---|---|---|---|---|"]
    for fn, js in conf.items():
        for j in js:
            L.append(f"| {fn} | {j['exp']} | {f(j.get('M'))} | {f(j.get('day'))} / {f(j.get('week'))} / {f(j.get('month'))} | {ci(j)} | "
                     f"{f(j.get('skill'))} | {f(j.get('P5'), 1)} ({j.get('P5n')}) | {f(j.get('P20'), 1)} ({j.get('P20n')}) |")
    L.append("")

if sealed:
    L += ["## Sealed month: February 2024 (opened once, after the freeze below)", ""]
    if freeze:
        L += [f"Freeze written {freeze[-1].get('written')} (thresholds of each model from the search slice; `inbox/final.txt`).", ""]
    L += ["| model | collisions in range | M | day / week / month (interval by day) | no skill a2 | skill | false alarms per sensor per day obtained | "
          "dM against the bar (interval) | P5 any / collision (events per day) | P20 any / collision (events per day) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for j in sealed:
        sh, c_ = j["share"], j["ci"]
        lv = " / ".join(f"{f(sh[k])} ({f(c_[k][0], 1)}-{f(c_[k][1], 1)})" for k in ("day", "week", "month"))
        fa = " / ".join(f(j["fa"][k], 3) for k in ("day", "week", "month"))
        a2 = " / ".join(f(j["a2_lv"][k]) for k in ("day", "week", "month"))
        P = j.get("P", {})
        p5, p20 = P.get("5", {}), P.get("20", {})
        L.append(f"| {j['exp']} | {j['n']} | {f(j['M'])} | {lv} | {a2} | {f(j['skill'])} | {fa} | {ci(j)} | "
                 f"{f(p5.get('any'), 1)} / {f(p5.get('col'), 1)} ({f(p5.get('per_day'), 1)}) | {f(p20.get('any'), 1)} / {f(p20.get('col'), 1)} ({f(p20.get('per_day'), 1)}) |")
    L.append("")

with open(os.path.join(HERE, "results.md"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write("\n".join(L) + "\n")
print("results.md written:", len(order), "experiments,", sum(len(v) for v in conf.values()), "confirmation rows,", len(sealed), "sealed rows")
