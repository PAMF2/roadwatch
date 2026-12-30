"""Freeze after validation (plan.md, section 4).
  python freeze.py c_0aa c_0bb c_0cc     the three best of the search, already scored with --phase val
Chooses the largest validation objective (ties within 0.3 points: the larger search objective) and writes
frozen.json: that model and the comparators (boosting seed c_003, rules c_000 R1, c_001 R2, c_002 CA), each with
its own validation thresholds and file hashes. Refuses to overwrite frozen.json."""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
COMPARATORS = ["c_003", "c_000", "c_001", "c_002"]


def rj(*p):
    with open(os.path.join(HERE, *p), encoding="utf-8") as f:
        return json.load(f)


top3 = sys.argv[1:]
assert len(top3) == 3
out = os.path.join(HERE, "frozen.json")
if os.path.exists(out):
    sys.exit("frozen.json exists")
val = {n: rj("runs", "val", n + ".json") for n in top3 + COMPARATORS}
srch = {n: rj("runs", "search", n + ".json") for n in top3}
for n, r in val.items():
    assert r["status"] == "ok", (n, r["status"])
best = max(val[n]["objective"] for n in top3)
tied = [n for n in top3 if best - val[n]["objective"] <= 0.003]
frozen = max(tied, key=lambda n: srch[n]["objective"])
models = {n: {"cand_sha256": val[n]["cand_sha256"], "state_sha256": val[n]["state_sha256"],
              "levels": {lv: {"th": c["th"], "k": c["k"], "val_share": c["val_share"], "val_fa_rate": c["val_fa_rate"]}
                         for lv, c in val[n]["levels"].items() if c},
              "val_objective": val[n]["objective"]}
          for n in [frozen] + COMPARATORS}
obj = {"frozen": frozen, "comparators": COMPARATORS, "top3": top3,
       "top3_search_objective": {n: srch[n]["objective"] for n in top3},
       "top3_val_objective": {n: val[n]["objective"] for n in top3},
       "rule": "largest validation objective among the three best of the search; ties within 0.3 points: larger search objective",
       "districts": val[frozen]["districts"], "evaluate_sha256": val[frozen]["evaluate_sha256"],
       "written_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "models": models}
with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(obj, indent=1))
print("frozen:", frozen, {n: round(100 * val[n]["objective"], 2) for n in top3})
