"""Two more open Caltrans sources that explain slow traffic: planned lane closures and message signs.

Lane closures (`https://cwwp2.dot.ca.gov/data/d<n>/lcs/lcsStatusD<nn>.json`, about 1 MB per district, fetched every
30 minutes): every approved closure of the next 7 days and every current one, with route, direction, begin and
end point, the scheduled window, and the crew's reports "closure in place" (code 10-97) and "closure picked up"
(code 10-98). A closure counts as active from its 10-97 time to its 10-98 time (or the scheduled end when no
10-98 was reported). Ramp, surface-street and rest-area closures are left out. Kept in `data/closures.json`.

Message signs (`.../cms/cmsStatusD<nn>.json`, fetched every cycle): the text each roadside sign shows now. A text
that names an incident, a blocked or closed lane, a crash, flooding or a fire is kept with the time span it was
seen (`data/signs.jsonl` for finished spans, `data/signs_now.json` for the ones still up). Safety slogans and
weather advice are not kept. A sign is told from another by district, index, route, direction and name
(`sign_key`): the index alone is shared by every sign of district 12.

Travel times on the same signs ("DUBLIN 10 MIN", "MINUTES TO: / WATT 15"): one series per sign and destination.
Every change of a series is one row of `data/sign_times/<YYYYMMDD>.jsonl` (append-only, one file a day, deleted
with the day arrays after `outcome_days`): seen, sign (`sign_key`), district, route, direction, lat, lon,
destination (the sign's words), via (the road of a "VIA I-15 TO" line or of "CA-60via15", else null), line (the
place of the destination on the sign, 1 first), minutes (null: the sign stopped showing this destination) and
lowest. `lowest` is the free-flow estimate: the lowest minutes the series showed in the last 14 days, the day
of the row included; it is not a usual value, and on the first days of a series it is only the lowest so far.
`data/sign_times_now.json` holds every series seen in those 14 days with its value now, since when, when last
seen, the lowest of each day and the changes of the last 4 hours. Whole minutes, over a stretch of 4 to 40
miles, written by the sign's own system. Whether these minutes say anything about a collision has not been
tested (`research/sign-times/plan.md` in the public repository).

Both feeds are published "for integration into your application", free of charge, under the Caltrans conditions
of use (documentation: https://cwwp2.dot.ca.gov/documentation/lcs/lcs.htm and .../cms/cms.htm, read 2026-12-30).

  python -m roadwatch.context           fetch both now and print the counts
"""
import datetime as dt
import glob
import json
import os
import re
import time

from .common import (DISTRICTS, append_jsonl, fmt, http_get, iter_jsonl, log, now_pacific, parse_time, path,
                     read_json, write_json)

LCS = "https://cwwp2.dot.ca.gov/data/d%d/lcs/lcsStatusD%02d.json"
CMS = "https://cwwp2.dot.ca.gov/data/d%d/cms/cmsStatusD%02d.json"
CLOSURES_EVERY_S = 30 * 60
ROAD_FACILITIES = ("Mainline", "Connector", "Toll Bridge", "Tunnels/Tubes", "Conventional Hwy")
INCIDENT_TEXT = re.compile(r"INCIDENT|ACCIDENT|CRASH|COLLISION|BLO?C?KE?D|CLSD|CLOSED|STALL|FLOOD|FIRE|POLICE ACTIVITY|"
                           r"DEBRIS|OVERTURN|SPILL", re.I)
TIME_HEAD = re.compile(r"^MINUTES?\s+TO\s*:?$", re.I)                # "MINUTES TO:": the lines below end in a number
TIME_VIA = re.compile(r"^VIA\s+(\S.*?)\s+TO\s*:?$", re.I)            # "VIA I-15 TO": they are reached over that road
TIME_LINE = re.compile(r"^(.*?)(\d+)\s*MIN(?:S|UTES?)?\.?$", re.I)   # "DUBLIN 10 MIN", "CA-21037 MIN"
TIME_BARE = re.compile(r"^(.*?)[\s.]+(\d{1,3})$")                    # "WATT 15", "RTE 134..... 5" under the header
TIME_OVER = re.compile(r"\dvia\s*(\S+)$", re.I)                      # "CA-60via15": CA-60, over route 15
TIME_ROAD = re.compile(r"(?:^|[\s/])(?:(I|US|CA|SR|HWY|RTE|JCT)[- ]?)?$", re.I)   # what stands before a road number
NOT_A_PLACE = re.compile(r"\b(?:EXPECT|UP TO|DELAYS?|WAIT|HRS?|HOURS?|NEXT|ABOUT|ADD|WITHIN|EVERY|LIMIT|PARKING)\b", re.I)
# The numbers a California route can carry, to tell a road number from the minutes written against it. Not a list
# of the routes that exist: a number that fits no road only leaves a line unread.
INTERSTATES = frozenset((5, 8, 10, 15, 40, 80, 105, 110, 205, 210, 215, 238, 280, 380, 405, 505, 580, 605, 680, 710,
                         780, 805, 880, 980))
US_ROUTES = frozenset((6, 50, 95, 97, 101, 199, 395))
ROUTES = frozenset(range(1, 300)) | INTERSTATES | frozenset((330, 371, 905))
MAX_MINUTES = 240                    # a larger number on a sign is not a travel time
LOWEST_DAYS = 14                     # the free-flow minutes: the lowest value of a series in this many days
RECENT_HOURS = 4                     # the changes of a series kept in memory: a collision is followed for 3 hours
SHOWN_MIN = 10                       # a series counts as shown until this long after it was last seen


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


def _signs(text):
    """One district list (JSON text) -> (sign, pages) for every sign in service on a numbered route with a place.
    pages: the lines of each of the two pages a sign can alternate, blanks left out."""
    for x in json.loads(text).get("data", []):
        c = x.get("cms", {})
        loc, msg = c.get("location", {}), c.get("message", {})
        route = _route(loc.get("route"))
        if str(c.get("inService")).lower() != "true" or route is None:       # districts write "true" or "True"
            continue
        try:
            lat, lon = float(loc["latitude"]), float(loc["longitude"])
        except (KeyError, ValueError):
            continue
        pages = [[" ".join(s.split()) for s in (msg.get(p, {}).get(f"{p}Line{i}", "") for i in (1, 2, 3))
                  if s and s.strip() and s != "Not Reported"] for p in ("phase1", "phase2")]
        yield ({"id": str(c.get("index")), "route": route, "direction": (loc.get("direction") or "")[:1].upper(),
                "lat": lat, "lon": lon, "name": " ".join((loc.get("locationName") or "").split())}, pages)


def parse_signs(text):
    """One district list (JSON text) -> signs in service that show an incident text now."""
    out = []
    for s, pages in _signs(text):
        words = " / ".join(line for page in pages for line in page)
        if INCIDENT_TEXT.search(words):
            out.append({**s, "message": words})
    return out


def time_line(line, bare=False):
    """One line of a sign -> (destination, minutes), or None when it is not a travel time. bare: the line stands
    under "MINUTES TO" and ends in the number alone. Some signs write the number against the name. After a
    letter it is the minutes ("Devore34 MIN"). After a road number the two run together ("CA-21037 MIN",
    "I-15105 MIN", "15 / 9128 MIN"): the digits are cut where the first part is a number a road of that kind
    can carry (`INTERSTATES` after "I-", `US_ROUTES` after "US-", else `ROUTES`) and the rest is 1 to 240
    minutes without a leading zero: CA-210 37, I-15 105, 15 / 91 28. When two cuts fit ("CA-2109": route 210 in 9
    minutes, or route 2 in 109) the fewer minutes are taken; when none fits the line is not read. Words of a
    delay ("EXPECT 20 MIN", "UP TO 30 MIN", "1 HR 20 MIN") are not a destination, and a number over 240 that
    stands apart from the name ("D ST 250 MIN") is not cut: the line is not read."""
    m = (TIME_BARE if bare else TIME_LINE).match(line.strip())
    if not m:
        return None
    name, digits = m.group(1), m.group(2)
    if not bare and (len(digits) > 3 or name[-1:] not in ("", " ", ".")):
        road = TIME_ROAD.search(name)                     # written without a gap
        if name[-1:].isalpha():
            if len(digits) > 3:
                return None
        elif road:
            kind = (road.group(1) or "").upper()
            routes = INTERSTATES if kind == "I" else US_ROUTES if kind == "US" else ROUTES
            cuts = [(int(digits[k:]), k) for k in range(1, len(digits)) if digits[k] != "0" and
                    int(digits[:k]) in routes and int(digits[k:]) <= MAX_MINUTES]
            if not cuts:
                return None
            k = min(cuts)[1]
            name, digits = name + digits[:k], digits[k:]
        else:
            return None
    name = " ".join(name.strip(" .").split())
    minutes = int(digits)
    if not re.search(r"[A-Za-z0-9]", name) or not 0 < minutes <= MAX_MINUTES or NOT_A_PLACE.search(name):
        return None
    return name, minutes


def page_times(lines):
    """The lines of one page -> [{"destination", "via", "minutes"}]. A page counts only when every line of it is a
    travel time or one of the two headers: "CRASH AHEAD / EXPECT 20 MIN DELAY" is not a travel time."""
    out, bare, via = [], False, None
    for line in lines:
        v = TIME_VIA.match(line)
        if TIME_HEAD.match(line):
            bare = True
        elif v:
            via = v.group(1).upper()
        else:
            t = time_line(line, bare)
            if t is None:
                return []
            over = TIME_OVER.search(t[0])
            out.append({"destination": t[0], "via": over.group(1).upper() if over else via, "minutes": t[1]})
    return out


def parse_sign_times(text):
    """One district list (JSON text) -> every sign in service with `times`: the travel times it shows now, on
    either page (an empty list when it shows something else), each with `line`, its place on the sign (1: the
    first destination named). A destination named twice counts once."""
    out = []
    for s, pages in _signs(text):
        times = {}
        for page in pages:
            for t in page_times(page):
                times.setdefault(t["destination"].upper(), {**t, "line": len(times) + 1})
        out.append({**s, "times": list(times.values())})
    return out


def sign_key(district, s):
    """What tells one sign from another: district, index, route, direction and name. The index alone does not:
    every sign of district 12 carries "1", and four of district 11 share one."""
    return f"{district}-{s['id']}|{s['route']}{s['direction']}|{s['name']}"


def sign_times_now_path():
    return path("sign_times_now.json")


def sign_times_path(day):
    """The file of the changes of one day ('YYYY-MM-DD')."""
    return path("sign_times", day.replace("-", "") + ".jsonl")


def track_sign_times(signs, failed, now):
    """Follow the travel times. signs: {district: rows of parse_sign_times} for the districts that answered;
    failed: the districts that did not (their series stay as they were); now: 'YYYY-MM-DD HH:MM'. Appends one row
    per change to the file of the day and rewrites data/sign_times_now.json. Returns the counts of the cycle."""
    state = read_json(sign_times_now_path(), {"series": {}})
    series, rows, today, shown = state["series"], [], now[:10], set()
    first_day = fmt(parse_time(now) - dt.timedelta(days=LOWEST_DAYS - 1))[:10]
    cut = fmt(parse_time(now) - dt.timedelta(hours=RECENT_HOURS))

    def change(s, minutes):
        s.update(minutes=minutes, since=now)
        s["recent"].append([now, minutes])
        rows.append({"seen": now, **{k: s[k] for k in ("sign", "district", "route", "direction", "lat", "lon",
                                                        "destination", "via", "line", "minutes", "lowest")}})

    for d, listed in signs.items():
        for sign in listed:
            for t in sign["times"]:
                key = f"{sign_key(d, sign)}|{t['destination'].upper()}"
                shown.add(key)
                s = series.setdefault(key, {"minutes": None, "lowest": None, "low": {}, "recent": []})
                s.update(sign=sign_key(d, sign), district=d, route=sign["route"], direction=sign["direction"],
                         lat=sign["lat"], lon=sign["lon"], name=sign["name"], destination=t["destination"],
                         via=t["via"], line=t["line"], until=now)
                s["low"] = {day: v for day, v in s["low"].items() if day >= first_day}
                s["low"][today] = min(t["minutes"], s["low"].get(today, t["minutes"]))
                s["lowest"] = min(s["low"].values())
                if s["minutes"] != t["minutes"]:
                    change(s, t["minutes"])
    for key, s in list(series.items()):
        if key not in shown and s["district"] not in failed:
            if s["minutes"] is not None:
                change(s, None)                           # the sign shows something else now
            if s["until"][:10] < first_day:
                del series[key]
                continue
        keep = [r for r in s["recent"] if r[0] >= cut]
        s["recent"] = [r for r in s["recent"] if r[0] < cut][-1:] + keep     # and the value that held at the cut
    if rows:
        append_jsonl(sign_times_path(today), rows)
    write_json(sign_times_now_path(), {"fetched": now, "series": series})
    return {"signs": len({series[k]["sign"] for k in shown}), "series": len(shown), "changes": len(rows)}


def load_sign_times():
    """data/sign_times_now.json: {"fetched", "series": {key: series}}; see the module text."""
    return read_json(sign_times_now_path(), {"fetched": None, "series": {}})


def minutes_at(series, when):
    """The minutes a series showed at `when` ('YYYY-MM-DD HH:MM', within the last 4 hours), or None: the sign
    showed something else then, or the moment is older than what is kept."""
    value = None
    for t, m in series["recent"]:
        if t > when:
            break
        value = m
    else:
        if parse_time(when) > parse_time(series["until"]) + dt.timedelta(minutes=SHOWN_MIN) and value is not None:
            return None                                   # not read since: whether it is still shown is not known
    return value


def iter_sign_times(since=None):
    """The stored changes in time order, one row at a time (see `common.iter_jsonl`), optionally from the day of
    `since` ('YYYY-MM-DD ...') on."""
    for p in sorted(glob.glob(path("sign_times", "????????.jsonl"))):
        if since is None or os.path.basename(p)[:8] >= since[:10].replace("-", ""):
            for r in iter_jsonl(p):
                if since is None or r["seen"] >= since:
                    yield r


def track_signs(texts, failed, now):
    """Follow the incident texts. texts: {district: rows of parse_signs} for the districts that answered; failed:
    the districts that did not; now: 'YYYY-MM-DD HH:MM'. A text that came down or changed is one finished span
    in data/signs.jsonl; the ones still up are in data/signs_now.json. Signs are told apart by `sign_key`.
    Returns the number of signs showing an incident text now."""
    old = {sign_key(s.get("district"), s): s for s in read_json(signs_now_path(), {"signs": []})["signs"]}
    new = {}
    for d, rows in texts.items():
        for s in rows:
            was = old.get(sign_key(d, s))
            s["since"] = was["since"] if was and was["message"] == s["message"] else now
            s["until"] = now
            s["district"] = d
            new[sign_key(d, s)] = s
    done = []
    for k, s in old.items():
        if s.get("district") in failed:
            new.setdefault(k, s)                         # no news from this district: the text may still be up
        elif k not in new or new[k]["since"] != s["since"]:
            done.append(s)                               # the text came down or changed: its span is finished
    if done:
        append_jsonl(signs_log_path(), done)
    write_json(signs_now_path(), {"fetched": now, "signs": list(new.values())})
    return len(new)


def fetch_signs():
    """Fetch the sign lists once; keep track of how long each incident text stays up (`track_signs`) and of the
    travel times (`track_sign_times`). Returns (the number of signs showing an incident text now, the counts of
    the travel times)."""
    now = fmt(now_pacific())
    texts, times, failed = {}, {}, set()
    for d in DISTRICTS:
        try:
            text = http_get(CMS % (d, d), timeout=40, tries=2).decode("utf-8", "replace")
            texts[d], times[d] = parse_signs(text), parse_sign_times(text)
        except (OSError, ValueError) as e:
            log(f"sign list of district {d} failed: {e}")
            failed.add(d)
    return track_signs(texts, failed, now), track_sign_times(times, failed, now)


def load_signs(since=None):
    """All spans of incident texts, finished and still up, optionally only those seen at or after `since`."""
    keep = lambda s: since is None or s["until"] >= since
    return ([s for s in iter_jsonl(signs_log_path()) if keep(s)] +         # streamed: the log of spans grows
            [s for s in read_json(signs_now_path(), {"signs": []})["signs"] if keep(s)])


def main():
    print("closures kept:", fetch_closures(force=True))
    n, times = fetch_signs()
    print("signs with an incident text now:", n)
    print("travel times on signs now:", times)


if __name__ == "__main__":
    main()
