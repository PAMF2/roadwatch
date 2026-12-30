"""python show.py c_005 c_008 ...   tables of search runs (or --phase val)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
phase = "search"
names = [a for a in sys.argv[1:] if not a.startswith("--")]
if "--phase" in sys.argv:
    phase = sys.argv[sys.argv.index("--phase") + 1]; names.remove(phase)
for n in names:
    r = json.load(open(os.path.join(HERE, "runs", phase, n + ".json"), encoding="utf-8"))
    print(n, r["status"], "obj", round(100 * r["objective"], 2), "cpu", r.get("time_s"), "fit", r.get("fit_s"), "score", r.get("score_s"),
          "leak", (r.get("leak_check") or {}).get("different"), (r.get("error") or "")[-300:])
    for lv, c in (r.get("table") or {}).items():
        if c:
            print(f"   {lv:5s} {100 * c['share']:5.1f}%  fa {c['fa_rate']:.3f}  k {c['k']}  th {c['th']:.3f}  det {c['detected']:3d}  delay {c['median_delay']}  alarms {c['alarms']}")
