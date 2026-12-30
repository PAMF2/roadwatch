"""June, once, for the supervised detectors and the RL stage together. Applies frozen.json and frozen_rl.json
unchanged. Refuses to run a second time, except to rebuild the report from the saved June scores."""
import datetime
import hashlib
import json
import os
import sys

from common import Store, ROOT, WORK, write_json, write_text

marker = os.path.join(ROOT, "test_opened.json")
rebuild = "--rebuild-from-saved-scores" in sys.argv
if os.path.exists(marker) and not rebuild:
    sys.exit("The test span was already opened (test_opened.json). To rebuild the report from the saved June scores "
             "without changing anything frozen, pass --rebuild-from-saved-scores.")


def load(name):
    p = os.path.join(ROOT, name)
    return json.load(open(p, encoding="utf-8")), hashlib.sha256(open(p, "rb").read()).hexdigest()


frozen, h1 = load("frozen.json")
frozen_rl, h2 = load("frozen_rl.json")
if os.path.exists(marker):
    old = json.load(open(marker, encoding="utf-8"))
    if old["frozen_sha256"] != h1 or old["frozen_rl_sha256"] != h2:
        sys.exit("frozen.json or frozen_rl.json changed since the test span was opened; refusing.")
    opened, builds = old["opened_utc"], old["report_builds"] + 1
else:
    opened, builds = datetime.datetime.now(datetime.timezone.utc).isoformat(), 1
write_json(marker, {"opened_utc": opened, "frozen_sha256": h1, "frozen_rl_sha256": h2, "report_builds": builds})
os.environ["T4H_TEST_OPEN"] = "1"
from report import full_report, figure

st = Store()
md, J, curves = full_report(st, "test", frozen, "test", frozen_rl)
write_json(os.path.join(ROOT, "results.json"), J)
write_text(os.path.join(WORK, "results_tables.md"), md)
figure(curves, J, frozen, os.path.join(ROOT, "figure.png"),
       "June 2017 (test): collisions detected vs false alarms, 325 Bay Area sensors")
print("done; tables in work/results_tables.md")
