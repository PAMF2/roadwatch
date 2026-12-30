"""Journal of the search.
  python journal.py add c_007 --parent c_003 --change "one sentence" --reflect "why, what next"
  python journal.py show"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
J = os.path.join(HERE, "journal.jsonl")


def entries():
    if not os.path.exists(J):
        return []
    with open(J, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def arg(name, default=""):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def add():
    cid = sys.argv[2]
    E = entries()
    if any(e["id"] == cid for e in E):
        sys.exit(cid + " is already in the journal")
    with open(os.path.join(HERE, "runs", "search", cid + ".json"), encoding="utf-8") as f:
        r = json.load(f)
    tb = {}
    for lv, c in (r.get("table") or {}).items():
        if c:
            tb[lv] = {"share": round(c["share"], 4), "detected": c["detected"], "n": c["n"],
                      "fa_rate": round(c["fa_rate"], 4), "th": c["th"], "k": c["k"],
                      "median_delay": c["median_delay"], "ci": [round(x, 4) for x in c["ci"]]}
    e = {"n": len(E) + 1, "id": cid, "parent": arg("--parent", None), "change": arg("--change"),
         "status": r["status"], "objective": round(r["objective"], 5),
         "objective_unchecked": round(r.get("objective_unchecked", r["objective"]), 5), "table": tb,
         "time_s": r.get("time_s"), "fit_s": r.get("fit_s"), "score_s": r.get("score_s"),
         "reflection": arg("--reflect"), "cand_sha256": r.get("cand_sha256"),
         "utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())}
    with open(J, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(e) + "\n")
    print("journal:", e["n"], cid, 100 * e["objective"])


def show():
    best = 0.0
    for e in entries():
        best = max(best, e["objective"])
        t = e["table"]
        cells = " ".join(f"{100 * t[lv]['share']:5.1f}" if lv in t else "  n/a" for lv in ("day", "week", "month"))
        print(f"{e['n']:3d} {e['id']:8s} <- {str(e['parent']):8s} obj {100 * e['objective']:6.2f} best {100 * best:6.2f} "
              f"[{cells}] {e['status']:6s} {e['time_s']}s | {e['change'][:110]}")


if __name__ == "__main__":
    {"add": add, "show": show}[sys.argv[1]]()
