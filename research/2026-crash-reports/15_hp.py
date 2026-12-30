"""Round two, high-precision level: validation search and freeze (plan.md, "Round two, high-precision level").
Needs frozen2.json (07_freeze.py --r2 ...) and refuses to run once the unseen test is opened.
  python 15_hp.py     -> frozen2.json key "high_precision", the same key copied into frozen.json, hp_validation.md"""
import importlib
import os
import shutil
import time

import numpy as np

from c26 import ROOT, WORK, LEAD, TARGETS, read_json, write_json, write_text
import hp26

if os.path.exists(os.path.join(ROOT, "test_opened2.json")):
    raise SystemExit("the unseen test of round two has been opened; the high-precision level cannot be set again")
fp = os.path.join(ROOT, "frozen2.json")
F = read_json(fp)
variant = F["new"]["score_variant"]
Sc = np.load(os.path.join(WORK, f"scv_r2_{variant}.npy"))
if F["new"].get("rise_beta"):
    Sc = importlib.import_module("05_fit").rise(Sc, float(F["new"]["rise_beta"]))
hp = hp26.HP("val", F["districts"], skip_days=(25, 26, 27, 28))
Sc = np.ascontiguousarray(Sc[:, hp.ev.cidx])
thl = {t: F["new"]["levels"][t]["th"] for t in TARGETS}
R, chosen = hp.search(Sc, thl)
R.to_csv(os.path.join(WORK, "hp_search.csv"), index=False, lineterminator="\n")
key = {"model_file": F["new"]["model_file"], "model_sha256": F["new"]["model_sha256"],
       "score": "booster decision function" + (f" + {F['new']['rise_beta']} x rise" if F["new"].get("rise_beta") else ""),
       "set_on": "22, 23, 24, 25 and 30 Nov 2026, nine districts", "level_thresholds": thl,
       "event": {"same_route_and_direction": True, "max_miles": hp26.LINK_MI, "max_minutes": 5 * hp26.LINK_STEPS},
       "rules": {"n": "highest score of the first neighbour up or down over the last 3 steps >= the named level's threshold",
                 "v": "speed <= this share of the usual speed", "d": "speed fell at least this many mph from its highest of the 3 steps before",
                 "s": "occupancy minus downstream occupancy, or upstream occupancy minus own, at least this"},
       "frozen_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "levels": chosen}
F["high_precision"] = key
write_json(fp, F)
# copy for the live product; the round-one content of frozen.json stays as it was
f1 = os.path.join(ROOT, "frozen.json")
orig = os.path.join(ROOT, "frozen_round1_original.json")
if not os.path.exists(orig):
    shutil.copyfile(f1, orig)
F1 = read_json(f1)
F1["high_precision"] = key
F1["high_precision_note"] = ("added after the round-one test; applies to the round-two model named inside, not to the "
                             "round-one model; the original file is frozen_round1_original.json")
write_json(f1, F1)

pc = lambda x: "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.0f}%"
md = ["# High-precision level: validation search (22-25 and 30 Nov 2026, nine districts)\n",
      f"Model `{F['new']['variant']}`. {len(R)} settings tried (threshold x k x rules). A setting qualifies for a "
      f"target if its strict precision on these five days is at least the target with at least {hp26.MIN_EVENTS} "
      "events; the one with the most true events is frozen. These numbers are optimistic (chosen on the same days).\n",
      "| target precision | frozen setting (threshold, k, rules) | events | true (strict) | precision strict | precision wide | best score-only setting: events, true, precision |",
      "|---|---|---|---|---|---|---|"]
for P, c in chosen.items():
    w, s = c["with_rules"], c["score_only"]
    so = "none qualifies" if not s else f"{s['val_events']}, {s['val_true']}, {pc(s['val_precision'])}"
    if not w:
        md.append(f"| {P[1:]}% | **not reached on validation** | | | | | {so} |")
    else:
        rl = ", ".join(f"{a}={b}" for a, b in w["rule"].items() if b is not None) or "none"
        md.append(f"| {P[1:]}% | score >= {w['th']:.3f}, k={w['k']}, rules: {rl} | {w['val_events']} | {w['val_true']} | "
                  f"{pc(w['val_precision'])} | {pc(w['val_precision_wide'])} | {so} |")
base = R[(R.n_rules == 0) & (R.k == 1)].sort_values("th")
md += ["", "Score only, one step, by threshold (events, true events, strict precision, wide precision):\n",
       "| threshold | events | true | strict | wide |", "|---|---|---|---|---|"]
for _, r in base.iloc[::3].iterrows():
    md.append(f"| {r.th:.3f} | {int(r.events)} | {int(r['true'])} | {pc(r.precision)} | {pc(r.precision_wide)} |")
write_text(os.path.join(ROOT, "hp_validation.md"), "\n".join(md) + "\n")
print("\n".join(md))
