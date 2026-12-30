"""Assemble results.md: tables made by 07_report.py, the written notes, the recent-technique variants and the
first live numbers. No number is computed here; all come from the json files of the other scripts."""
import json
import os

from common import ROOT, WORK, write_text

LV = ("day", "week", "month")


def pc(x, d=1):
    return "n/a" if x is None else f"{100 * x:.{d}f}%"


def load(p):
    p = os.path.join(ROOT, p)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


out = [open(os.path.join(WORK, "results_auto.md"), encoding="utf-8").read().rstrip(), "",
       open(os.path.join(ROOT, "results_notes.md"), encoding="utf-8").read().rstrip(), ""]

vn, rn = load("val_next.json"), load("results_next.json")
if vn:
    info = {}
    for f in os.listdir(WORK):
        if f.startswith("next_info_") or f.startswith("cnn_info_"):
            info[f] = json.load(open(os.path.join(WORK, f)))
    L = ["## Recent techniques tried after the freeze (plan addition 2)\n",
         "All fitted on 22 Sep-31 Oct, compared on **November** with the same measures. Each variant re-scores only "
         "the steps the frozen GB puts in its top 10% (cut fixed on November). `GBpl` is the control: the frozen "
         "recipe refitted on the new sample. Shares = in-range collisions found, wide window; in brackets the "
         "false-alarm rate obtained (main definition). Difference to GB = paired, 95% interval by day.\n",
         "| variant | what | November: day | week | month | week minus GB (interval) |", "|---|---|---|---|---|---|"]
    desc = {"GB": "frozen model", "GBpl": "control: plain label, refit", "GBon": "onset relabel, plain label kept where no drop",
            "GBonB": "onset relabel, sensors without a drop left out", "GBmil": "multiple-instance, max-instance (top 2 rows per bag)",
            "GBnor": "multiple-instance, noisy-or bag loss", "GBcor": "corridor window in the boosting (7 stations x 90 min)",
            "GBcormil": "corridor inputs + max-instance labels", "GBcornor": "corridor inputs + noisy-or loss",
            "CNNpl": "corridor window network (7 x 18 x 7 channels), plain label"}
    for n, d in vn["detectors"].items():
        cells = [f"{pc(d[l]['col']['share'])} ({d[l]['rates']['fa_rate']:.3f})" if l in d else "no setting" for l in LV]
        m = d.get("week", {}).get("minus_GB")
        diff = "" if n == "GB" or not m else f"{100 * m[0]:+.1f} ({100 * m[1]:.1f} to {100 * m[2]:.1f})"
        L.append(f"| {n} | {desc.get(n, '')} | {cells[0]} | {cells[1]} | {cells[2]} | {diff} |")
    L.append("")
    if rn:
        du = load("december_second_use.json")
        L.append(f"**December, second use** (declared {du['declared_at']} in `december_second_use.json`, thresholds "
                 f"from November; the sealed result above is not replaced):\n")
        L.append("| variant | day | week | month | week minus GB, paired (interval) | no skill a2, week |")
        L.append("|---|---|---|---|---|---|")
        for n, d in rn["detectors"].items():
            cells = [f"{pc(d[l]['col']['share'])} ({d[l]['rates']['fa_rate']:.3f})" if l in d else "" for l in LV]
            m = d.get("week", {}).get("minus_GB")
            diff = "" if n == "GB" or not m else f"{100 * m[0]:+.1f} ({100 * m[1]:.1f} to {100 * m[2]:.1f})"
            L.append(f"| {n} | {cells[0]} | {cells[1]} | {cells[2]} | {diff} | {pc(d['week']['col']['a2']) if 'week' in d else ''} |")
        L.append("")
    np_ = os.path.join(ROOT, "next_notes.md")
    if os.path.exists(np_):
        L.append(open(np_, encoding="utf-8").read().rstrip())
        L.append("")
    out += L

lp = os.path.join(ROOT, "live_results.md")
if os.path.exists(lp):
    t = open(lp, encoding="utf-8").read()
    out.append("## First live numbers (PRELIMINARY; `score_live.py`, `eval_live.py`; full text in `live_results.md`)\n")
    out.append(t.split("\n", 1)[1].strip().replace("\n## ", "\n### "))
    out.append("")
out.append("## Commands\n")
out.append("`bash run_all.sh` lists every step in order. Sealed result again from the stored scores: "
           "`python 06_test.py measure && python 07_report.py && python 12_results.py`. Live loop: "
           "`while true; do python score_live.py; python eval_live.py; sleep 240; done`.\n")
write_text(os.path.join(ROOT, "results.md"), "\n".join(out) + "\n")
print("results.md written")
