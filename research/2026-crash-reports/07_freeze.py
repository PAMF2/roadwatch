"""Stage 4a. Freeze: the chosen variant (already fitted by 05_fit.py on the final districts) and every threshold go
to frozen.json. Must run before 08_test.py.     python 07_freeze.py VARIANT [LIVE_VARIANT]"""
import hashlib
import os
import sys
import time

import numpy as np

from c26 import ROOT, WORK, DAY, LEAD, TARGETS, read_json, write_json, span_idx, rd, wr, create, stations

R2 = "--r2" in sys.argv                     # round two: frozen2.json from validation2.json
sys.argv = [a for a in sys.argv if a != "--r2"]
name = sys.argv[1]
fp = os.path.join(ROOT, "frozen2.json" if R2 else "frozen.json")
if os.path.exists(os.path.join(ROOT, "test_opened2.json" if R2 else "test_opened.json")):
    raise SystemExit("the test has been opened; nothing may be frozen again")
J = read_json(os.path.join(ROOT, "validation2.json" if R2 else "validation.json"))
e = J[name.replace("pers:", "") + ("_pers" if name.startswith("pers:") else "")]
base_name = e["base"] if "base" in e else name.replace("pers:", "")      # the fitted variant behind a transform
base = J[base_name]
dists = e["districts"]
for n in ("R1", "R2", "CA", "GB17", "PF17"):
    assert J[n]["districts"] == dists, (n, J[n]["districts"], dists)
mp = os.path.join(WORK, base["model_file"])
sha = hashlib.sha256(open(mp, "rb").read()).hexdigest()
assert sha == base["model_sha256"]
f1 = read_json(os.path.join(ROOT, "v1", "frozen.json"))["detectors"]
f2 = read_json(os.path.join(ROOT, "v1", "frozen_live.json"))["levels"]
out = {"frozen_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "districts": dists,
       "validation_collisions_in_range": e["collisions_in_range"],
       "new": {"variant": name, "model_file": base["model_file"], "model_sha256": sha, "spec": base["spec"],
               "inputs": base["inputs"], "train_rows": base["rows"], "train_positives": base["positives"],
               "levels": e["levels"], "score_variant": base_name, **({"rise_beta": e["beta"]} if "beta" in e else {})},
       "comparators": {n: {"levels": J[n]["levels"]} for n in ("R1", "R2", "CA", "GB17", "PF17")},
       "thresholds_2017": {"GB17": f1["GB"], "PF17": f2}}
if len(sys.argv) > 2 and sys.argv[2] != name:       # a second model without lane inputs, for the live files
    ln = sys.argv[2]
    le = J[ln]
    assert le["districts"] == dists
    lp = os.path.join(WORK, le["model_file"])
    out["live"] = {"variant": ln, "score_variant": ln, "model_file": le["model_file"],
                   "model_sha256": hashlib.sha256(open(lp, "rb").read()).hexdigest(), "spec": le["spec"],
                   "inputs": le["inputs"], "levels": le["levels"]}
if R2:
    out["test_districts"] = [3, 5, 6, 8, 10, 11]
    out["threshold_days"] = "22, 23, 24, 25 and 30 Nov 2026"
write_json(fp, out)
# validation scores of the frozen model into work/sc_NEW.dat (validation days only)
i0, i1 = span_idx("val")
for key, store in (("new", "NEW2" if R2 else "NEW"), ("live", "REF2" if R2 else None)):
    if store is None or key not in out:
        continue
    create("sc_" + store, np.float32, np.nan)
    Sc = np.load(os.path.join(WORK, f"scv_{'r2_' if R2 else ''}{out[key]['score_variant']}.npy"))
    wr("sc_" + store, i0 - LEAD, Sc, np.float32)
print(open(fp).read()[:1500])
