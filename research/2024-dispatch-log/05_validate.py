"""Validation (November): curves, thresholds for the three false-alarm levels, choice of the model.

  python 05_validate.py curves [names]   curves of the detectors on validation -> work/curve_<name>_val.npy
  python 05_validate.py table            validation.md + frozen_candidate.json
  python 05_validate.py freeze           frozen.json (hashes of the model files); after this nothing changes
"""
import hashlib
import itertools
import json
import os
import sys
import time

import numpy as np

from common import ROOT, WORK, TARGETS, alarm_keys, write_json, write_text
from evalx import chunk_alarms, context, grid_for, load_score, measure, pick, share, sweep

SCORED = ["GB", "GBnf", "R1", "R2"]
CA_GRID = list(itertools.product((0.03, 0.06, 0.10, 0.15, 0.25), (0.3, 0.5, 0.7), (-9.0, 0.2, 0.4)))


def ca_alarms(span, t1, t2, t3):
    """California algorithm alarms, computed in chunks (little memory)."""
    A, B, C = (load_score(n, span) for n in ("CA1", "CA2", "CA3"))

    def fn(a, b):
        with np.errstate(invalid="ignore"):
            f = (np.asarray(A[a:b], np.float32) >= t1) & (np.asarray(B[a:b], np.float32) >= t2)
            if t3 > -1:
                f &= np.asarray(C[a:b], np.float32) >= t3
        return f

    return chunk_alarms(A.shape[0], A.shape[1], fn)


def curves(names):
    c = context("val", build=True)
    sel = c.inr & c.col
    print("validation: collisions logged", int(c.col.sum()), "in range", int(sel.sum()),
          "clear sensor-days", round(c.clear_day.sum()), "sensor-days", round(c.rep_day.sum()), flush=True)
    for name in names:
        t0 = time.time()
        if name == "CA":
            rows = []
            for t1, t2, t3 in CA_GRID:
                r = measure(ca_alarms("val", t1, t2, t3), c)
                rows.append((t1, t2, t3, r["fa_rate"], r["strict_rate"], share(r["det"], sel), share(r["det0"], sel),
                             r["a2h"][sel].sum() / max(r["a2n"][sel].sum(), 1), r["a1"][sel].mean()))
            np.save(os.path.join(WORK, "curve_CA_val.npy"), np.array(rows, float))
        else:
            base, k = (name[:-2], 2) if name.endswith("k2") else (name, 1)
            S = load_score(base, "val")
            # second-stage variants hold scores only on GB's top 10% of steps: spread the grid over those
            ths = grid_for(S, hi=0.8) if os.environ.get("XT_CAND") else grid_for(S)
            cv = sweep(base, "val", c, ths, k)
            np.save(os.path.join(WORK, f"curve_{name}_val.npy"), cv)
        print(name, "curve done", round(time.time() - t0), "s", flush=True)


def choose(name):
    """Per level: threshold (and k) with most validation detections at a rate <= the level."""
    out = {}
    if name == "CA":
        cv = np.load(os.path.join(WORK, "curve_CA_val.npy"))
        for lv, tg in TARGETS.items():
            ok = np.nonzero(cv[:, 3] <= tg)[0]
            if len(ok):
                j = ok[np.argmax(cv[ok, 5])]
                out[lv] = {"t": cv[j, :3].tolist(), "k": 1, "val_fa": cv[j, 3], "val_strict": cv[j, 4],
                           "val_share": cv[j, 5], "val_share0": cv[j, 6], "val_a2": cv[j, 7], "val_a1": cv[j, 8]}
        return out
    cands = [(name, 1)] + ([(name + "k2", 2)] if os.path.exists(os.path.join(WORK, f"curve_{name}k2_val.npy"))
                           else [])
    for lv, tg in TARGETS.items():
        best = None
        for nm, k in cands:
            row = pick(np.load(os.path.join(WORK, f"curve_{nm}_val.npy")), tg)
            if row is not None and (best is None or row[3] > best[1][3]):
                best = (k, row)
        if best:
            k, row = best
            out[lv] = {"th": row[0], "k": k, "val_fa": row[1], "val_strict": row[2], "val_share": row[3],
                       "val_share0": row[4], "val_a2": row[5], "val_a1": row[6]}
    return out


def table():
    c = context("val")
    sel = c.inr & c.col
    names = [n for n in SCORED + ["CA"] + EXTRA if os.path.exists(os.path.join(WORK, f"curve_{n}_val.npy"))]
    fz = {n: choose(n) for n in names}
    cand = [n for n in names if n not in ("R1", "R2", "CA")]
    model = max(cand, key=lambda n: fz[n].get("week", {}).get("val_share", -1))
    L = ["# Validation (1-30 November 2024)\n",
         f"Collisions logged in the span: {int(c.col.sum())}; with a mainline sensor within 800 m on the same route "
         f"and direction: {int((c.col & (c.ev.n_near.values > 0)).sum())}; **in range** (a near sensor reporting): "
         f"**{int(sel.sum())}**. Second-label incidents in range: {int(c.inr.sum())}.",
         f"Sensor-days with a speed value: {c.rep_day.sum():.0f}; clear (no incident of any type within 3 km and "
         f"90 min): {c.clear_day.sum():.0f} ({100 * c.clear_day.sum() / c.rep_day.sum():.0f}%).\n",
         "Share of in-range collisions detected, wide window (-15 to +30 min); in brackets the narrow window "
         "(0 to +30). Thresholds chosen here; `fa` = false alarms per sensor per day by the main definition, "
         "`strict` = alarms without a near collision per sensor per day.\n",
         "| detector | level | share wide (narrow) | no skill a2 | no skill a1 | fa | strict | setting |",
         "|---|---|---|---|---|---|---|---|"]
    for n in names:
        for lv in TARGETS:
            e = fz[n].get(lv)
            if not e:
                L.append(f"| {n} | {lv} | no setting reaches the level | | | | | |")
                continue
            st = f"T={e['t']}" if n == "CA" else f"th={e['th']:.3f}, k={e['k']}"
            L.append(f"| {n} | {lv} | {100 * e['val_share']:.1f}% ({100 * e['val_share0']:.1f}%) | "
                     f"{100 * e['val_a2']:.1f}% | {100 * e['val_a1']:.1f}% | {e['val_fa']:.3f} | "
                     f"{e['val_strict']:.3f} | {st} |")
    L.append(f"\n**The model** (most validation collisions at the weekly level among {cand}): **{model}**.\n")
    cp = os.path.join(WORK, "ceiling_val.json")
    if os.path.exists(cp):
        ce = json.load(open(cp))
        L.append(f"Ceiling on validation: speed 20% under usual at a near sensor in the wide window for "
                 f"{100 * ce['speed']['visible']:.1f}% of in-range collisions (same places and clock on other weeks: "
                 f"{100 * ce['speed']['other_weeks_visible']:.1f}%); any of speed, occupancy, flow away from usual: "
                 f"{100 * ce['any']['visible']:.1f}% (other weeks {100 * ce['any']['other_weeks_visible']:.1f}%).\n")
    if EXTRA:                                   # after the freeze: other files, the frozen ones are not touched
        write_text(os.path.join(ROOT, "validation_next.md"), "\n".join(L) + "\n")
        write_json(os.path.join(ROOT, "next_candidate.json"), {"model": model, "detectors": fz})
        print("\n".join(L))
        return
    write_text(os.path.join(ROOT, "validation.md"), "\n".join(L) + "\n")
    write_json(os.path.join(ROOT, "frozen_candidate.json"), {"model": model, "detectors": fz})
    print("\n".join(L))


def freeze():
    fz = json.load(open(os.path.join(ROOT, "frozen_candidate.json"), encoding="utf-8"))
    fz["frozen_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    fz["sha256"] = {}
    for n in fz["detectors"]:
        p = os.path.join(WORK, f"model_{n}.txt")
        if os.path.exists(p):
            fz["sha256"][n] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    p = os.path.join(ROOT, "frozen.json")
    if os.path.exists(p):
        raise SystemExit("frozen.json exists; not overwritten")
    write_json(p, fz)
    print("frozen:", fz["model"], fz["frozen_at"])


EXTRA = [a for a in os.environ.get("XT_EXTRA", "").split(",") if a]

if __name__ == "__main__":
    if sys.argv[1] == "curves":
        curves(sys.argv[2].split(",") if len(sys.argv) > 2 else SCORED + ["CA"])
    elif sys.argv[1] == "table":
        table()
    else:
        freeze()
