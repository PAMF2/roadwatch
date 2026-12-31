"""Step 2: what the highest-score November events with no logged incident are (classes fixed in plan.md 3.2).

  python 04_false.py [stage1|verifier]   -> false_stage1.md (or false_verifier.md), work/false_<name>.json
The score is the first-stage score (stage1) or the frozen verifier's score (verifier, used for results.md)."""
import os
import sys

import numpy as np
import pandas as pd

from pc import ROOT, WORK, Y0, Truth, write_json, write_text
from pe import Ctx, grid

NAMES = __import__("json").load(open(os.path.join(WORK, "feature_names.json")))
CLASSES = [("time", "incident on the route within 3 km, but 30-180 min before or 60-180 min after"),
           ("far", "incident on the route 3-10 km away (postmile), 120 min before to 60 after"),
           ("other_road", "incident on another road within 3 km, 30 min before to 60 after"),
           ("works", "closure, road works or traffic control logged within 10 km, 12 h before to 1 h after"),
           ("fault", "sensor fault signature (stuck values, flow 0 with occupancy, or slow alone between normal neighbours)"),
           ("recurring", "recurring: as slow at this clock on at least a third of the 14 earlier days"),
           ("holiday", "holiday (11, 28, 29 November; none in August)"),
           ("unknown", "none of these")]


HOLIDAYS = {"val": (11, (11, 28, 29)), "aug": (8, ())}


def classify(ctx, X, truth, ev):
    c = ctx.c
    s, ta = c["s"][ev], c["ta"][ev]
    f = {n: X[ev, NAMES.index(n)] for n in ("rep_v", "rep_q", "rep_o", "q0", "o0", "lone", "rec_asslow", "rec_valid")}
    when = Y0 + pd.to_timedelta(ta, unit="m")
    m = {"time": truth.has("any3", s, ta, -180, -31) | truth.has("any3", s, ta, 61, 180),
         "far": truth.has("pm10", s, ta, -120, 60),
         "other_road": truth.has("x3", s, ta, -30, 60),
         "works": truth.has("works", s, ta, -720, 60),
         "fault": (f["rep_v"] >= 6) | (f["rep_q"] >= 6) | (f["rep_o"] >= 6) | ((f["q0"] == 0) & (f["o0"] > 0)) | (f["lone"] > 0),
         "recurring": (f["rec_asslow"] >= 1 / 3) & (f["rec_valid"] >= 5),
         "holiday": np.isin(when.day.values, HOLIDAYS[ctx.span][1]) & (when.month.values == HOLIDAYS[ctx.span][0])}
    cls = np.full(len(ev), "unknown", object)
    for k, _ in CLASSES[-2::-1]:
        cls[m[k]] = k
    return cls, m, when


def main(which="stage1", n_top=200, span="val"):
    ctx = Ctx(span)
    truth = Truth()
    X = np.load(os.path.join(WORK, f"X_{span}.npy"), mmap_mode="r")
    if which == "stage1":
        sc = ctx.c["score"].astype(np.float32)
    else:
        sc = np.load(os.path.join(WORK, "final_score_val.npy" if span == "val" else "vs_aug_a.npy"))
    ev = None
    for th in grid(sc, 30, None, 80):
        e = ctx.events(np.nonzero(sc >= th)[0])
        if (~ctx.c["la"][e]).sum() >= n_top:
            ev = e
            break
    false = ev[~ctx.c["la"][ev]]
    false = false[np.argsort(-sc[false], kind="stable")][:n_top]
    cls, m, when = classify(ctx, np.asarray(X), truth, false)
    s = ctx.sen
    c = ctx.c
    cnt = {k: int((cls == k).sum()) for k, _ in CLASSES}
    anyc = {k: int(v.sum()) for k, v in m.items()}
    d_share = float(c["ld"][false].mean())
    sf, tf = c["s"][false], c["ta"][false]
    before, after = truth.has("any3", sf, tf, -180, -31), truth.has("any3", sf, tf, 61, 180)
    anyc["time_before"], anyc["time_after"] = int(before.sum()), int(after.sum())
    tag = which if span == "val" else f"{which}_{span}"
    L = [f"# The {len(false)} highest-score events of {'November' if span == 'val' else 'August'} with no logged incident by (a) ({which} score)\n",
         f"Events taken at threshold {th:.3f}: {len(ev)} events in the month, {int(c['la'][ev].sum())} with an incident "
         f"by (a), {int((~c['la'][ev]).sum())} without; the {len(false)} with the highest score are classed below. "
         "Classes are tested in the order given; the first that holds is counted (second column: holds at all).\n",
         "| class | first that holds | holds at all |", "|---|---|---|"]
    for k, text in CLASSES:
        L.append(f"| {text} | {cnt[k]} | {anyc.get(k, '')} |")
    L += ["", f"Of the events of the first class: {anyc['time_before']} have the incident 30-180 min BEFORE the event "
          f"(the tail of an earlier incident), {anyc['time_after']} have one 60-180 min after (some have both).",
          f"Matched by rule (d) (incident within 10 km downstream of the head, 120 min before to 60 after): "
          f"{int(c['ld'][false].sum())} of {len(false)} ({100 * d_share:.0f}%).",
          f"Hour of day (local) of the unknown ones: " + ", ".join(
              f"{h:02d}h x{n}" for h, n in sorted(pd.Series(when.hour.values[cls == 'unknown']).value_counts().items())) + ".",
          "", "## The events\n", "| time | route | postmile | district | score | class | rule (d) |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(false):
        j = c["s"][r]
        L.append(f"| {when[i]:%m-%d %H:%M} | {s.fwy.values[j]}-{s['dir'].values[j]} | {s.abs_pm.values[j]:.1f} | "
                 f"{s.district.values[j]} | {sc[r]:.2f} | {cls[i]} | {'yes' if c['ld'][r] else ''} |")
    write_text(os.path.join(ROOT, f"false_{tag}.md"), "\n".join(L) + "\n")
    write_json(os.path.join(WORK, f"false_{tag}.json"), {"threshold": float(th), "events": int(len(ev)), "first": cnt,
                                                          "any": anyc, "d_share": d_share, "n": int(len(false))})
    if span == "val":
        print("\n".join(L[:14]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "stage1")
