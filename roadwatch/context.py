"""Two more open Caltrans sources that explain slow traffic: planned lane closures and message signs.

Lane closures (`https://cwwp2.dot.ca.gov/data/d<n>/lcs/lcsStatusD<nn>.json`, about 1 MB per district, fetched every
30 minutes): every approved closure of the next 7 days and every current one, with route, direction, begin and
end point, the scheduled window, and the crew's reports "closure in place" (code 10-97) and "closure picked up"
(code 10-98). A closure counts as active from its 10-97 time to its 10-98 time (or the scheduled end when no
10-98 was reported). Ramp, surface-street and rest-area closures are left out. Kept in `data/closures.json`.

Message signs (`.../cms/cmsStatusD<nn>.json`, fetched every cycle): the text each roadside sign shows now. A text
that names an incident, a blocked or closed lane, a crash, flooding or a fire is kept with the time span it was
seen (`data/signs.jsonl` for finished spans, `data/signs_now.json` for the ones still up). Travel times, safety
slogans and weather advice are not kept.

Both feeds are published "for integration into your application", free of charge, under the Caltrans conditions
of use (documentation: https://cwwp2.dot.ca.gov/documentation/lcs/lcs.htm and .../cms/cms.htm, read 2026-12-30).

  python -m roadwatch.context           fetch both now and print the counts
"""
import datetime as dt
import json
import re
import time

from .common import DISTRICTS, append_jsonl, fmt, http_get, iter_jsonl, log, now_pacific, path, read_json, write_json

LCS = "https://cwwp2.dot.ca.gov/data/d%d/lcs/lcsStatusD%02d.json"
CMS = "https://cwwp2.dot.ca.gov/data/d%d/cms/cmsStatusD%02d.json"
CLOSURES_EVERY_S = 30 * 60
ROAD_FACILITIES = ("Mainline", "Connector", "Toll Bridge", "Tunnels/Tubes", "Conventional Hwy")
INCIDENT_TEXT = re.compile(r"INCIDENT|ACCIDENT|CRASH|COLLISION|BLO?C?KE?D|CLSD|CLOSED|STALL|FLOOD|FIRE|POLICE ACTIVITY|"
                           r"DEBRIS|OVERTURN|SPILL", re.I)


def closures_path():
    return path("closures.json")


def signs_now_path():
    return path("signs_now.json")


def signs_log_path():
    return path("signs.jsonl")


def _route(text):
    m = re.search(r"(\d+)", text or "")
    return int(m.group(1)) if m else None


def _when(date, clock):
    """'2026-12-30', '09:01:00' -> '2026-12-30 09:01' (Pacific, as in the feed) or None."""
    try:
        return fmt(dt.datetime.strptime(f"{date} {clock}", "%Y-%m-%d %H:%M:%S"))
    except (TypeError, ValueError):
        return None


def _point(d, prefix):
    try:
        return [float(d[prefix + "Latitude"]), float(d[prefix + "Longitude"])]
    except (KeyError, ValueError):
        return None


def parse_closures(text):
    """One district list (JSON text) -> closures on travelled roads that are not cancelled."""
    out = []
    for x in json.loads(text).get("data", []):
        c = x.get("lcs", {})
        loc, cl = c.get("location", {}), c.get("closure", {})
        ts = cl.get("closureTimestamp", {})
        route = _route(loc.get("begin", {}).get("beginRoute"))
        a, b = _point(loc.get("begin", {}), "begin"), _point(loc.get("end", {}), "end")
        if (route is None or not a or cl.get("facility") not in ROAD_FACILITIES
                or cl.get("code1022", {}).get("isCode1022") == "true"):
            continue
        t97, t98 = cl.get("code1097", {}), cl.get("code1098", {})
        out.append({
            "id": c.get("index"), "route": route,
            "directions": [w[0] for w in re.findall(r"North|South|East|West", loc.get("travelFlowDirection", ""))],
            "begin": a, "end": b or a, "type": cl.get("typeOfClosure"), "work": cl.get("typeOfWork"),
            "facility": cl.get("facility"), "lanes_closed": cl.get("lanesClosed"),
            "start": _when(ts.get("closureStartDate"), ts.get("closureStartTime")),
            "end_time": None if ts.get("isClosureEndIndefinite") == "true"
            else _when(ts.get("closureEndDate"), ts.get("closureEndTime")),
            "in_place": _when(t97.get("code1097Timestamp", {}).get("code1097Date"),
                              t97.get("code1097Timestamp", {}).get("code1097Time")) if t97.get("isCode1097") == "true" else None,
            "picked_up": _when(t98.get("code1098Timestamp", {}).get("code1098Date"),
                               t98.get("code1098Timestamp", {}).get("code1098Time")) if t98.get("isCode1098") == "true" else None})
    return out


def active_span(c):
    """(from, to) as 'YYYY-MM-DD HH:MM' while the closure was in place, or None when the crew never reported it
    in place. An open closure ends at its scheduled end ('9999' when the end is indefinite)."""
    if not c.get("in_place"):
        return None
    return c["in_place"], c.get("picked_up") or c.get("end_time") or "9999"


def fetch_closures(force=False):
    """Fetch the closure lists when the saved copy is older than 30 minutes. Closures that have been in place at
    some time stay in the file for two days after they end, so that yesterday's alarms can still be explained.
    Returns the number of closures kept, or None when nothing was fetched."""
    old = read_json(closures_path(), {"fetched": 0, "closures": {}})
    if not force and time.time() - old["fetched"] < CLOSURES_EVERY_S:
        return None
    keep = dict(old["closures"])
    for d in DISTRICTS:
        try:
            for c in parse_closures(http_get(LCS % (d, d), timeout=60, tries=2).decode("utf-8", "replace")):
                keep[c["id"]] = c
        except (OSError, ValueError) as e:
            log(f"closure list of district {d} failed: {e}")
    limit = fmt(now_pacific() - dt.timedelta(days=2))
    soon = fmt(now_pacific() + dt.timedelta(days=1))
    keep = {k: c for k, c in keep.items() if (c.get("start") or "") <= soon and
            (c.get("picked_up") or c.get("end_time") or "9999") >= limit}
    write_json(closures_path(), {"fetched": time.time(), "closures": keep})
    return len(keep)


def load_closures():
    return list(read_json(closures_path(), {"closures": {}})["closures"].values())


def parse_signs(text):
    """One district list (JSON text) -> signs in service that show an incident text now."""
    out = []
    for x in json.loads(text).get("data", []):
        c = x.get("cms", {})
        loc, msg = c.get("location", {}), c.get("message", {})
        lines = [msg.get(p, {}).get(f"{p}Line{i}", "") for p in ("phase1", "phase2") for i in (1, 2, 3)]
        words = " / ".join(" ".join(s.split()) for s in lines if s and s.strip() and s != "Not Reported")
        route = _route(loc.get("route"))
        if c.get("inService") != "true" or route is None or not INCIDENT_TEXT.search(words):
            continue
        try:
            lat, lon = float(loc["latitude"]), float(loc["longitude"])
        except (KeyError, ValueError):
            continue
        out.append({"id": str(c.get("index")), "route": route, "direction": (loc.get("direction") or "")[:1].upper(),
                    "lat": lat, "lon": lon, "name": " ".join((loc.get("locationName") or "").split()), "message": words})
    return out


def fetch_signs():
    """Fetch the sign lists and keep track of how long each incident text stays up. Returns the number of signs
    showing an incident text now."""
    now = fmt(now_pacific())
    old = {s["id"]: s for s in read_json(signs_now_path(), {"signs": []})["signs"]}
    new, failed = {}, set()
    for d in DISTRICTS:
        try:
            for s in parse_signs(http_get(CMS % (d, d), timeout=40, tries=2).decode("utf-8", "replace")):
                was = old.get(s["id"])
                s["since"] = was["since"] if was and was["message"] == s["message"] else now
                s["until"] = now
                s["district"] = d
                new[s["id"]] = s
        except (OSError, ValueError) as e:
            log(f"sign list of district {d} failed: {e}")
            failed.add(d)
    done = []
    for i, s in old.items():
        if s.get("district") in failed:
            new.setdefault(i, s)                         # no news from this district: the text may still be up
        elif i not in new or new[i]["since"] != s["since"]:
            done.append(s)                               # the text came down or changed: its span is finished
    if done:
        append_jsonl(signs_log_path(), done)
    write_json(signs_now_path(), {"fetched": now, "signs": list(new.values())})
    return len(new)


def load_signs(since=None):
    """All spans of incident texts, finished and still up, optionally only those seen at or after `since`."""
    keep = lambda s: since is None or s["until"] >= since
    return ([s for s in iter_jsonl(signs_log_path()) if keep(s)] +         # streamed: the log of spans grows
            [s for s in read_json(signs_now_path(), {"signs": []})["signs"] if keep(s)])


def main():
    print("closures kept:", fetch_closures(force=True))
    print("signs with an incident text now:", fetch_signs())


if __name__ == "__main__":
    main()
