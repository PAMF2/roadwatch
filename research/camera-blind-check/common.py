"""Shared readers for the camera confirmation test. Everything outside this folder is read only."""
import bisect, datetime as dt, glob, hashlib, json, math, os, re, time

HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CAMS = "../../local/cams"
TODAY = "2026-12-30"
SOURCES = {"product": "../../data/alarms.jsonl",
           "product_2017model": "../../data/alarms_model_noD_040712.jsonl",
           "research_speed2026": "../2026-crash-reports/alarms.jsonl",
           "research_speed_detect": "../2017-first-version/alarms.jsonl"}
RANK = {"confirmed": 0, "month": 1, "week": 2, "day": 3}
EVENT_GAP_MIN, EVENT_MAX_MIN, EVENT_MILES = 15, 60, 2.0          # same as the product (roadwatch/detect.py)
ROUTE = re.compile(r"\b(?:I|SR|US|HWY|CA|RTE)[\s-]?0*(\d{1,3})\b(?:\s+([NSEW])\b)?", re.I)   # same as the product
COLLISION = re.compile(r"collision|hit and run", re.I)
PST = 8 * 3600                                                    # December: Pacific = UTC-8


def now_text(): return time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() - PST))
def epoch(s): return (dt.datetime.strptime(s, "%Y-%m-%d %H:%M") - dt.datetime(1970, 1, 1)).total_seconds() + PST
def clock(t): return time.strftime("%Y-%m-%d %H:%M", time.gmtime(t - PST))
def light(t):
    """day = 07:30 to 16:30 Pacific clock (sun up everywhere in California in late December); else night (includes twilight)."""
    h = ((t - PST) % 86400) / 3600
    return "day" if 7.5 <= h <= 16.5 else "night"
def metres(a, b, c, d):
    k = math.radians; return 6371000 * math.hypot((k(d) - k(b)) * math.cos(k((a + c) / 2)), k(c) - k(a))
def md5(p): return hashlib.md5(open(p, "rb").read()).hexdigest()


def load_alarms():
    rows = []
    for src, p in SOURCES.items():
        for l in open(p, encoding="utf-8"):
            if not l.strip(): continue
            a = json.loads(l)
            if a["alarm_time"][:10] != TODAY or a["level"] not in RANK or a.get("lat") is None: continue
            a["source"] = src; rows.append(a)
    return rows


def build_events(alarms):
    """Product rule: an alarm joins an event of the same route and direction when it comes at most 15 minutes after the
    event's latest alarm, at most 60 after its first, within 2 postmiles of one of its stations. Alarms of all four files pooled."""
    rows = sorted(alarms, key=lambda a: (a["alarm_time"], RANK[a["level"]], a["station"]))
    open_ev, out = {}, []
    for a in rows:
        t = epoch(a["alarm_time"]); key = (a["route"], a["direction"]); ev = None
        for e in open_ev.get(key, []):
            if t - e["_last"] <= 60 * EVENT_GAP_MIN and t - e["_first"] <= 60 * EVENT_MAX_MIN and min(abs(a["abs_pm"] - pm) for pm in e["_pm"]) <= EVENT_MILES:
                ev = e; break
        if ev is None:
            ev = {"_first": t, "_last": t, "_pm": [], "_lead": None, "_rows": [], "stations": [], "levels": [], "sources": [], "route": a["route"], "direction": a["direction"], "district": a["district"]}
            open_ev.setdefault(key, []).append(ev); out.append(ev)
        ev["_last"] = t; ev["_pm"].append(a["abs_pm"]); ev["_rows"].append(a)
        for k, v in (("stations", a["station"]), ("levels", a["level"]), ("sources", a["source"])):
            if v not in ev[k]: ev[k].append(v)
        if ev["_lead"] is None or RANK[a["level"]] < RANK[ev["_lead"]["level"]]: ev["_lead"] = a
    for e in out:
        a = e.pop("_lead"); rows = e.pop("_rows")
        usual = a.get("usual_speed_mph")
        if usual is None:
            u = [r["usual_speed_mph"] for r in rows if r["station"] == a["station"] and r.get("usual_speed_mph") is not None]
            usual = u[0] if u else None
        e.update({"first_time": clock(e.pop("_first")), "last_time": clock(e.pop("_last")), "time": a["alarm_time"], "level": a["level"], "station": a["station"],
                  "lat": a["lat"], "lon": a["lon"], "abs_pm": a["abs_pm"], "speed_mph": a.get("speed_mph"), "usual_speed_mph": usual, "name": a.get("name"),
                  "lead_source": a["source"], "product_level": min((r["level"] for r in rows if r["source"] == "product"), key=RANK.get, default=None)})
        e.pop("_pm")
    out.sort(key=lambda e: (e["time"], e["station"]))
    return out


_ALL = None
def all_cameras():
    """Cameras in service, in the order used by monitor.py / collect2.py (index = folder name)."""
    global _ALL
    if _ALL is None:
        _ALL = []
        for f in sorted(glob.glob(CAMS + "/cams_*.json")):
            for x in json.load(open(f, encoding="utf-8"))["data"]:
                c = x["cctv"]
                if c["inService"] == "true" and c["imageData"]["static"]["currentImageURL"]:
                    L = c["location"]; m = re.search(r"(\d+)", L["route"] or "")
                    _ALL.append({"k": len(_ALL), "lat": float(L["latitude"]), "lon": float(L["longitude"]), "route": int(m.group(1)) if m else None,
                                 "name": L["locationName"], "direction": L["direction"], "district": L["district"]})
    return _ALL


def monitored_cameras():
    out = {}
    for m in ("mon", "mon2"):
        for k in json.load(open(CAMS + "/%s/cameras.json" % m)):
            d = CAMS + "/%s/%s" % (m, k)
            if not os.path.isdir(d): continue
            ts = sorted(int(f[:-4]) for f in os.listdir(d) if f.endswith(".jpg"))
            if ts: out[int(k)] = {**all_cameras()[int(k)], "dir": d, "ts": ts}
    return out


def live(p):
    """False for the 'Temporarily Unavailable' card (an almost white picture) or an unreadable file. Same test as monitor.py."""
    from PIL import Image
    try: im = Image.open(p).convert("L").resize((64, 40))
    except Exception: return False
    px = list(im.getdata()); return sum(v > 240 for v in px) / len(px) < 0.6


def _nearest(ts, t, lo, hi):
    i = bisect.bisect_left(ts, t); best = None
    for j in (i - 1, i):
        if 0 <= j < len(ts) and lo <= ts[j] <= hi and (best is None or abs(ts[j] - t) < abs(best - t)): best = ts[j]
    return best


def stills_for(cam, t):
    """Four stills of one camera around alarm time t (epoch): ref = nearest to 45 minutes before within [t-60, t-30];
    t0 = nearest to t within 5 minutes; a1 = nearest to t+5 and a2 = nearest to t+10 (each within 3 minutes), all different files.
    None when one is missing. Stills are saved only when the picture changed, so a frozen camera drops out here."""
    ts = cam["ts"]
    ref = _nearest(ts, t - 45 * 60, t - 60 * 60, t - 30 * 60)
    t0 = _nearest(ts, t, t - 300, t + 300)
    a1 = _nearest(ts, t + 300, t + 120, t + 480)
    a2 = _nearest(ts, t + 600, t + 420, t + 780)
    if None in (ref, t0, a1, a2) or len({ref, t0, a1, a2}) < 4 or not (t0 < a1 < a2): return None
    return {k: "%s/%d.jpg" % (cam["dir"], v) for k, v in (("ref", ref), ("t0", t0), ("a1", a1), ("a2", a2))}


def load_incidents():
    """Highway patrol log (data2/incidents.jsonl) with the road text from places.jsonl (product copy as fallback), route by the product's rule."""
    place = {}
    try:
        for l in open("../../data/incidents.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if r.get("place"): place[r["id"]] = r["place"]
    except OSError: pass
    for l in open(CAMS + "/data2/places.jsonl", encoding="utf-8"):
        r = json.loads(l)
        if r.get("place"): place[r["incident"]] = r["place"]
    out, seen = [], set()
    for l in open(CAMS + "/data2/incidents.jsonl", encoding="utf-8"):
        r = json.loads(l)
        if not r.get("logged") or r["incident"] in seen: continue
        seen.add(r["incident"])
        try: t = (dt.datetime.strptime(" ".join(r["logged"].split()), "%b %d %Y %I:%M%p") - dt.datetime(1970, 1, 1)).total_seconds() + PST
        except ValueError: continue
        p = place.get(r["incident"], ""); m = ROUTE.search(p)
        out.append({"id": r["incident"], "type": r["type"], "collision": bool(COLLISION.search(r["type"] or "")), "t": t, "logged": clock(t),
                    "first_seen": r["first seen"], "lat": r["lat"], "lon": r["lon"], "place": p, "route": int(m.group(1)) if m else None})
    return out


def label(lat, lon, route, t, log, radius=3000.0, before=30, after=60):
    """collision / other incident / nothing: logged within `radius` m on the same route from 30 minutes before to 60 after t.
    Returns (label, incident row or None). A collision wins over another incident; among equals the nearest in time."""
    hit = [r for r in log if r["route"] == route and t - before * 60 <= r["t"] <= t + after * 60 and metres(lat, lon, r["lat"], r["lon"]) <= radius]
    if not hit: return "nothing", None
    hit.sort(key=lambda r: (not r["collision"], abs(r["t"] - t)))
    return ("collision" if hit[0]["collision"] else "other incident"), hit[0]
