"""Recent techniques: paired comparison with the frozen GB on November, then the declared second use of December.

  python 10_next_test.py val              val_next.json: every variant against GB on November (paired intervals)
  python 10_next_test.py declare A,B      december_second_use.json (names and thresholds fixed before scoring)
  python 10_next_test.py december         scores December for the declared variants -> results_next.json
"""
import importlib
import json
import os
import subprocess
import sys
import time

from common import ROOT, WORK, write_json

T6 = importlib.import_module("06_test")


def merged(names=None):
    fz = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
    nx = json.load(open(os.path.join(ROOT, "next_candidate.json"), encoding="utf-8"))
    det = {"GB": fz["detectors"]["GB"]}
    for n, e in nx["detectors"].items():
        if n not in fz["detectors"] and (names is None or n in names):
            det[n] = e
    return {"model": fz["model"], "detectors": det, "frozen_at": fz["frozen_at"]}


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "val":
        p = os.path.join(WORK, "next_val_settings.json")
        write_json(p, merged())
        T6.run("val", p, "val_next.json", curves=False)
    elif cmd == "declare":
        names = sys.argv[2].split(",")
        p = os.path.join(ROOT, "december_second_use.json")
        if os.path.exists(p):
            raise SystemExit("already declared")
        d = merged(names)
        d["declared_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        d["note"] = ("Second use of December 2024. The sealed result is results.json (frozen GB). These variants were "
                     "chosen and their thresholds fixed on November before December was scored for them.")
        d["cut"] = json.load(open(os.path.join(WORK, "cnn_cut.json")))
        write_json(p, d)
        print("declared", list(d["detectors"]))
    else:
        d = json.load(open(os.path.join(ROOT, "december_second_use.json"), encoding="utf-8"))
        names = [n for n in d["detectors"] if n != "GB"]
        gbs = [n for n in names if not n.startswith("CNN")]
        env = dict(os.environ, XT_CAND=str(d["cut"]["gb_cut"]))
        if gbs:
            subprocess.check_call([sys.executable, os.path.join(ROOT, "04_score.py"), "test", "all", ",".join(gbs),
                                   "norules"], env=env)
        for n in names:
            if n.startswith("CNN"):
                subprocess.check_call([sys.executable, os.path.join(ROOT, "09_cnn.py"), "score", "test", n[3:]])
        T6.run("test", os.path.join(ROOT, "december_second_use.json"), "results_next.json", curves=False)
