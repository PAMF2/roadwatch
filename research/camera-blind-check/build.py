"""Builds the case set. See plan.md. Reads only; writes cases.json in this folder.
Group A: alarm events of today that have a monitored camera on the same route within RADIUS km and four stills.
Group B: stills around logged collisions (data2) and a calm twin of the same camera 60 to 135 minutes earlier.
Labels are NOT stored here: label.py computes them from the highway patrol log at unblinding time."""
import glob, json, os, random, sys
import common as C

RADIUS = float(sys.argv[1]) if len(sys.argv) > 1 else 2000.0
B_PER_CELL = int(sys.argv[2]) if len(sys.argv) > 2 else 20

alarms = C.load_alarms()
events = C.build_events(alarms)
cams = C.monitored_cameras()
print("alarm rows today", len(alarms), "events", len(events), "monitored cameras", len(cams))

cases, n_cam, n_noroute = [], 0, 0
for e in events:
    t = C.epoch(e["time"])
    near = sorted((C.metres(e["lat"], e["lon"], c["lat"], c["lon"]), c["k"]) for c in cams.values() if c["route"] == e["route"])
    near = [(d, k) for d, k in near if d <= RADIUS]
    if not near: continue
    n_cam += 1
    for d, k in near:                                   # nearest camera that has all four stills
        s = C.stills_for(cams[k], t)
        if s:
            cases.append({"case": "A%04d" % len(cases), "group": "alarm", "event": e, "camera": k, "camera_name": cams[k]["name"],
                          "camera_km": round(d / 1000, 2), "camera_lat": cams[k]["lat"], "camera_lon": cams[k]["lon"],
                          "route": e["route"], "t0": t, "stills": s, "light": C.light(t)})
            break
print("events with a monitored camera on the route within %.0f m: %d; with four stills: %d" % (RADIUS, n_cam, len(cases)))
import collections
print("  by strictest level:", dict(collections.Counter(c["event"]["level"] for c in cases)))
print("  by light:", dict(collections.Counter(c["light"] for c in cases)))

# ---- group B: data2
meta = [json.loads(l) for l in open(C.CAMS + "/data2/meta.jsonl", encoding="utf-8")]
by = collections.defaultdict(dict)
for r in meta:
    if "incident" not in r: continue
    key = r["role"] + (str(r.get("updates ago") or r.get("minutes after") or ""))
    by[r["incident"]][key] = r
log = C.load_incidents()
log0 = min(r["t"] for r in log)
allc = C.all_cameras()
pool = {"day": [], "night": []}
for inc, s in by.items():
    need = ["now", "after6", "after12"] + ["earlier%d" % i for i in (3, 4, 5, 6, 9)]
    if any(k not in s for k in need): continue
    if s["earlier1"].get("update minutes") != "15": continue
    files = [s[k]["file"] for k in need]
    if any(not C.live(C.CAMS + "/data2/" + f) for f in files): continue
    if len({C.md5(C.CAMS + "/data2/" + f) for f in files}) < len(files): continue     # stale camera: repeated picture
    t = s["now"]["first seen"]
    cam = allc[s["now"]["camera"]]
    tw = t - 90 * 60                                    # twin time: 90 minutes before the collision was first seen
    if tw - 30 * 60 < log0: continue                    # the log must cover the twin's window
    if any(C.metres(cam["lat"], cam["lon"], r["lat"], r["lon"]) <= 3000 and tw - 30 * 60 <= r["t"] <= tw + 60 * 60 for r in log): continue
    pool[C.light(t) if C.light(t) == C.light(tw) else "mixed"] = pool.get(C.light(t) if C.light(t) == C.light(tw) else "mixed", []) + [(inc, s, t, tw, cam)]
print("data2 collisions usable with a calm twin:", {k: len(v) for k, v in pool.items()})
rng = random.Random(20261230)
nb = 0
for lightname in ("day", "night"):
    for inc, s, t, tw, cam in rng.sample(pool[lightname], min(B_PER_CELL, len(pool[lightname]))):
        base = {"camera": s["now"]["camera"], "camera_name": cam["name"], "camera_lat": cam["lat"], "camera_lon": cam["lon"], "route": cam["route"],
                "incident": inc, "incident_type": s["now"]["type"], "incident_logged": s["now"]["logged"], "distance_m": s["now"]["distance m"]}
        f = lambda k: C.CAMS + "/data2/" + s[k]["file"]
        cases.append({**base, "case": "B%04d" % nb, "group": "data2_collision", "t0": t, "light": lightname,
                      "stills": {"ref": f("earlier3"), "t0": f("now"), "a1": f("after6"), "a2": f("after12")}})
        cases.append({**base, "case": "B%04d" % (nb + 1), "group": "data2_calm_twin", "t0": tw, "light": lightname,
                      "stills": {"ref": f("earlier9"), "t0": f("earlier6"), "a1": f("earlier5"), "a2": f("earlier4")}})
        nb += 2
print("group B cases", nb)
json.dump({"radius_m": RADIUS, "built": C.now_text(), "cases": cases}, open(C.HERE + "/cases.json", "w", encoding="utf-8", newline="\n"), indent=0)
print("cases.json written:", len(cases))
