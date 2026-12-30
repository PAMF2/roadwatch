"""Opens the key and computes the measures fixed in plan.md. Refuses to run before judgments.sha256 matches.
Writes results.json, results.md and table.json (one row per case, for the demo)."""
import collections, hashlib, json, math, os
import common as C

H = C.HERE
want = open(H + "/judgments.sha256").read().split()[0]
got = hashlib.sha256(open(H + "/judgments.jsonl", "rb").read()).hexdigest()
if want != got: raise SystemExit("judgments.jsonl does not match its hash")
J = {}
for l in open(H + "/judgments.jsonl", encoding="utf-8"):
    r = json.loads(l); J[r["s"]] = r
key = json.load(open(H + "/key.json", encoding="utf-8"))
cases = {c["case"]: c for c in json.load(open(H + "/cases.json", encoding="utf-8"))["cases"]}
log = C.load_incidents()
log_end = max(r["first_seen"] for r in log)


def wilson(k, n, z=1.96):
    if n == 0: return None
    p = k / n; d = 1 + z * z / n; m = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, m - h), 3), round(min(1, m + h), 3)]
def share(k, n): return {"k": k, "n": n, "share": round(k / n, 3) if n else None, "ci95": wilson(k, n)}

# ---- one judgment per case (lower sheet number), and the repeats
sheets = collections.defaultdict(list)
for s in sorted(key): sheets[key[s]["case"]].append(s)
rows = []
for cid, ss in sheets.items():
    c = cases[cid]; j = J[ss[0]]
    row = {"case": cid, "group": c["group"], "sheet": ss[0], "sheets": ss, "light": c["light"], "call": j["call"], "judgment": j,
           "stills": c["stills"], "blind": key[ss[0]]["stills"], "camera": c["camera"], "camera_name": c["camera_name"], "t0": c["t0"], "time": C.clock(c["t0"])}
    if c["group"] == "alarm":
        e = c["event"]
        lab, inc = C.label(e["lat"], e["lon"], e["route"], c["t0"], log)
        any_lab, any_inc = "nothing", None                                    # sensitivity: same rule without the route test
        hit = [r for r in log if c["t0"] - 1800 <= r["t"] <= c["t0"] + 3600 and C.metres(e["lat"], e["lon"], r["lat"], r["lon"]) <= 3000]
        if hit:
            hit.sort(key=lambda r: (not r["collision"], abs(r["t"] - c["t0"]))); any_inc = hit[0]; any_lab = "collision" if hit[0]["collision"] else "other incident"
        row.update({"label": lab, "incident": inc, "label_any_route": any_lab, "incident_any_route": any_inc, "event": e, "camera_km": c["camera_km"],
                    "settled": c["t0"] + 3600 <= log_end, "level": e["level"],
                    "incident_camera_km": round(C.metres(c["camera_lat"], c["camera_lon"], inc["lat"], inc["lon"]) / 1000, 2) if inc else None})
    else:
        row.update({"label": "collision" if c["group"] == "data2_collision" else "calm twin", "incident_type": c["incident_type"], "incident_logged": c["incident_logged"], "distance_m": c["distance_m"]})
    rows.append(row)
A = [r for r in rows if r["group"] == "alarm"]; B = [r for r in rows if r["group"] != "alarm"]

RULES = {"incident visible": lambda r: r["call"] == "incident",
         "incident visible or congestion": lambda r: r["call"] in ("incident", "congestion"),
         "EXPLORATORY (not in plan): incident, or congestion that is new against the reference": lambda r: r["call"] == "incident" or (r["call"] == "congestion" and r["judgment"]["change"] == "y")}
def table(S, labkey="label"):
    out = {"events": len(S), "collision": sum(r[labkey] == "collision" for r in S), "other incident": sum(r[labkey] == "other incident" for r in S),
           "nothing": sum(r[labkey] == "nothing" for r in S)}
    nc, na = out["collision"], out["collision"] + out["other incident"]
    out["no camera"] = {"precision collision": share(nc, len(S)), "precision any incident": share(na, len(S))}
    for name, f in RULES.items():
        K = [r for r in S if f(r)]; kc = sum(r[labkey] == "collision" for r in K); ka = sum(r[labkey] != "nothing" for r in K)
        out[name] = {"kept": len(K), "precision collision": share(kc, len(K)), "precision any incident": share(ka, len(K)),
                     "collisions kept": share(kc, nc), "incidents kept": share(ka, na)}
    out["calls"] = dict(collections.Counter(r["call"] for r in S))
    out["calls by label"] = {lab: dict(collections.Counter(r["call"] for r in S if r[labkey] == lab)) for lab in ("collision", "other incident", "nothing")}
    out["cannot tell"] = share(sum(r["call"] == "cannot" for r in S), len(S))
    return out

res = {"computed": C.now_text(), "log_last_seen": C.clock(log_end), "judgments_sha256": got,
       "A all": table(A), "A settled (alarm at least 60 min before the log's last reading)": table([r for r in A if r["settled"]]),
       "A all, label without the route test": table(A, "label_any_route"),
       "A by level": {lv: table([r for r in A if r["level"] == lv]) for lv in ("confirmed", "month", "week", "day")},
       "A month or stricter": table([r for r in A if r["level"] in ("confirmed", "month")]),
       "A product alarms only": table([r for r in A if "product" in r["event"]["sources"]]),
       "A by light": {lt: len([r for r in A if r["light"] == lt]) for lt in ("day", "night")}}
# usable cameras per distinct camera
res["A cameras"] = {"distinct": len({r["camera"] for r in A}), "events on a camera judged cannot tell": sum(r["call"] == "cannot" for r in A),
                    "distinct cameras judged cannot tell": len({r["camera"] for r in A if r["call"] == "cannot"})}
res["A incident distance to camera km, labelled events"] = sorted(r["incident_camera_km"] for r in A if r["incident"])
resB = {}
for lt in ("day", "night"):
    for g in ("data2_collision", "data2_calm_twin"):
        S = [r for r in B if r["light"] == lt and r["group"] == g]
        resB["%s %s" % (lt, g)] = {"n": len(S), "calls": dict(collections.Counter(r["call"] for r in S)),
                                   "incident": share(sum(r["call"] == "incident" for r in S), len(S)),
                                   "incident or congestion": share(sum(r["call"] in ("incident", "congestion") for r in S), len(S)),
                                   "cannot tell": share(sum(r["call"] == "cannot" for r in S), len(S))}
res["B"] = resB
# repeats
rep = [(J[ss[0]], J[ss[1]], cid) for cid, ss in sheets.items() if len(ss) == 2]
same = sum(a["call"] == b["call"] for a, b, _ in rep); n = len(rep)
cats = ["incident", "congestion", "normal", "cannot"]
pa = collections.Counter(a["call"] for a, _, _ in rep); pb = collections.Counter(b["call"] for _, b, _ in rep)
pe = sum(pa[c] * pb[c] for c in cats) / (n * n) if n else 0
res["repeats"] = {"pairs": n, "same final call": share(same, n), "kappa": round((same / n - pe) / (1 - pe), 3) if n and pe < 1 else None,
                  "calls first": dict(pa), "calls second": dict(pb),
                  "same on every question": sum(all(a[q] == b[q] for q in ("usable", "light", "queue", "stopped", "emergency", "debris", "change", "call")) for a, b, _ in rep),
                  "differing": [[a["s"], a["call"], b["s"], b["call"]] for a, b, _ in rep if a["call"] != b["call"]],
                  "by group": dict(collections.Counter(cases[c]["group"] for _, _, c in rep))}
json.dump(res, open(H + "/results.json", "w", encoding="utf-8", newline="\n"), indent=1)
json.dump(rows, open(H + "/table.json", "w", encoding="utf-8", newline="\n"), indent=0)

def f(s):
    if s["n"] == 0: return "none kept"
    return "%d of %d = %.0f%% (95%% interval %.0f to %.0f%%)" % (s["k"], s["n"], 100 * s["share"], 100 * s["ci95"][0], 100 * s["ci95"][1])
L = []
for name in ("A all", "A settled (alarm at least 60 min before the log's last reading)", "A month or stricter", "A product alarms only", "A all, label without the route test"):
    t = res[name]
    L += ["", "## " + name, "", "Events %d: collision %d, other incident %d, nothing %d. Camera calls: %s. Cannot tell: %s." % (t["events"], t["collision"], t["other incident"], t["nothing"], t["calls"], f(t["cannot tell"])), "",
          "| rule | alarms kept | precision, collision | precision, any incident | collisions kept | incidents kept |", "|---|---|---|---|---|---|",
          "| alarm alone | %d | %s | %s | all | all |" % (t["events"], f(t["no camera"]["precision collision"]), f(t["no camera"]["precision any incident"]))]
    for rn in RULES:
        x = t[rn]; L.append("| alarm AND camera: %s | %d | %s | %s | %s | %s |" % (rn, x["kept"], f(x["precision collision"]), f(x["precision any incident"]), f(x["collisions kept"]), f(x["incidents kept"])))
    L += ["", "Calls by label: %s" % json.dumps(t["calls by label"])]
L += ["", "## By strictest level (small cells)", ""]
for lv, t in res["A by level"].items():
    L.append("- %s: %d events (%d collision, %d other); incident-or-congestion keeps %d, precision collision %s, any %s" % (lv, t["events"], t["collision"], t["other incident"], t["incident visible or congestion"]["kept"],
             f(t["incident visible or congestion"]["precision collision"]), f(t["incident visible or congestion"]["precision any incident"])))
L += ["", "## Group B (not chosen by a sensor alarm)", ""]
for k, v in resB.items(): L.append("- %s: n %d, calls %s; incident %s; incident or congestion %s; cannot tell %s" % (k, v["n"], v["calls"], f(v["incident"]), f(v["incident or congestion"]), f(v["cannot tell"])))
r = res["repeats"]
L += ["", "## Repeated cases", "", "%d pairs (%s). Same final call: %s. Kappa %s. Same answer on all eight questions: %d. Differing: %s" % (r["pairs"], r["by group"], f(r["same final call"]), r["kappa"], r["same on every question"], r["differing"])]
L += ["", "Cameras in group A: %s" % res["A cameras"], "Distance camera to labelled incident, km: %s" % res["A incident distance to camera km, labelled events"]]
open(H + "/results_tables.md", "w", encoding="utf-8", newline="\n").write("# Tables written by analyze.py (%s Pacific; log read up to %s)\n" % (res["computed"], res["log_last_seen"]) + "\n".join(L) + "\n")
print("\n".join(L))
