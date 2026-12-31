"""Writes frozen.json: the hashes of the fitted models and of the code that scores the test, with the time.
After this file exists the test scripts refuse any other model file."""
import hashlib, json, os, time
from common import *

out = {"written_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "before_freeze": time.time() < T_FREEZE,
       "cuts": {"T_CUT_A": T_CUT_A, "T_CUT_B": T_CUT_B, "T_FREEZE": T_FREEZE}}
for f in ("stageA_A.pt", "stageA_B.pt", "stageB.pkl"):
    out[f] = hashlib.sha256(open(HERE + "/model/" + f, "rb").read()).hexdigest()
out["code"] = {f: hashlib.sha256(open(HERE + "/" + f, "rb").read()).hexdigest() for f in
               ("common.py", "lib.py", "stagea.py", "stageb.py", "backbones.py", "a6_test.py", "b3_test.py", "c1_alarms.py", "c2_reverse.py")}
for f in ("cvA_A.json", "cvA_B.json", "cvB.json"):
    out[f] = json.load(open(HERE + "/model/" + f))
assert not os.path.exists(HERE + "/frozen.json"), "frozen.json exists: the freeze is done once"
json.dump(out, open(HERE + "/frozen.json", "w", newline="\n"), indent=1, default=float)
print("frozen at", out["written_utc"], "UTC; before the end of the test span:", out["before_freeze"])
