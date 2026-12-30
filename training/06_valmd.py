"""Writes validation.md from validation.json (numbers of 22-30 Nov only; thresholds were set on the same days, so
these shares are optimistic)."""
import os

from c26 import ROOT, TARGETS, read_json, write_text

DESC = {"R1": "classic rule R1: 1 - speed / usual", "R2": "classic rule R2: 10-min fall, downstream not falling",
        "CA": "California algorithm (basic)", "GB17": "2017 profile model, thresholds set again on these days",
        "PF17": "2017 profile-free model, thresholds set again on these days",
        "ALL": "new: all input groups A-F", "noD": "new: without lanes (D)", "noC": "new: without usual profile (C)",
        "noB": "new: without own occupancy and flow (B)", "noF": "new: without 2nd/3rd neighbours (F)",
        "noEF": "new: without any neighbour (E, F)", "A": "new: own speed only (A)", "AC": "new: own speed + profile",
        "ALL_post15": "new: all groups, positive window -5..+15 min", "ALL_post20": "new: all groups, positive window -5..+20 min",
        "ALL_w3": "new: all groups, positives weighted 3x", "ALL_onset": "new: all groups, onset-repaired positives",
        "ALL_big": "new: all groups, 600 trees of 63 leaves",
        "noD_post15": "new: no lanes, positive window -5..+15 min", "noD_hard": "new: no lanes, hard negatives weighted 5x",
        "noD_w3": "new: no lanes, positives weighted 3x", "noD_onset": "new: no lanes, onset-repaired positives",
        "SEQ": "sequence model (1-D convolution, 12 steps)",
        "ALLG": "new: all groups + station character (G)", "noDG": "new: A B C E F G (no lanes; can run live)",
        "noDG_post15": "new: A B C E F G, positive window -5..+15 min", "noDG_w3": "new: A B C E F G, positives weighted 3x",
        "noDG_hard": "new: A B C E F G, hard negatives weighted 5x", "noDG_onset": "new: A B C E F G, onset-repaired positives",
        "noDG_big": "new: A B C E F G, 500 trees of 63 leaves", "noCDG": "new: A B E F G (no profile, no lanes)",
        "noDEFG": "new: A B C G (no neighbours, no lanes)", "ACG": "new: own speed + profile + station character", "ALL_hard": "new: all groups, hard negatives weighted 5x"}


def main(stem="validation"):
    J = read_json(os.path.join(ROOT, stem + ".json"))
    md = ["# Validation numbers (22-30 Nov 2026)\n",
          "Share of in-range collisions detected at the threshold that gives at most 1 false alarm per station per "
          "day / week / month **on the same nine days** (so optimistic). `k` = consecutive steps (or k of n). "
          "Rows on different district sets are not comparable with each other. Written by `06_valmd.py` from "
          "`validation.json`; scores in `work/scv_<name>.npy` (new variants) and `work/sc_<name>.dat` (baselines).\n",
          "| detector | districts | collisions in range | 1 per day: share (rate, k) | 1 per week | 1 per month | inputs | train rows (positive) |",
          "|---|---|---|---|---|---|---|---|"]
    for name, e in J.items():
        cells = []
        for t in TARGETS:
            v = e["levels"].get(t)
            cells.append("n/a" if not v else f"**{100 * v['val_share']:.1f}%** ({v['val_fa_rate']:.3f}, k={v['k']})")
        md.append(f"| `{name}` {DESC.get(name.replace('_pers', ''), '')}{' + persistence choice' if name.endswith('_pers') else ''} | "
                  f"{' '.join(map(str, e['districts']))} | {e['collisions_in_range']} | " + " | ".join(cells) +
                  f" | {e.get('inputs', '')} | {e.get('rows', '')}{' (' + str(e['positives']) + ')' if 'positives' in e else ''} |")
    if stem == "validation2":
        md[0] = "# Round two: validation numbers (22-25 and 30 Nov 2026; 26-29 Nov left out)\n"
    write_text(os.path.join(ROOT, stem + ".md"), "\n".join(md) + "\n")


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "validation")
