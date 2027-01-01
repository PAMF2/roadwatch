"""The fused tier: collisions the highway patrol already logged on a freeway, with the traffic impact measured
by the sensors, the sensor model's alarm if it raised one, and the nearest cameras.

The source of truth here is the police log, so this tier is not a detection by roadwatch: it tells how bad the
traffic is at a collision somebody already phoned in.

For every logged collision whose road text names a route with stations within 3 km (same direction when the
text gives one; otherwise the direction with the worse impact), from the 5-minute step before the logged time to
the newest step (at most 3 hours after the log, as long as a collision is ranked), at the stations that are
measuring (% observed >= 50).
Collisions logged before this installation had sensor data are left out.

  slow            a station is slow when its speed is at most 80% of its usual speed for that time of week
  speed now       the slowest station (lowest speed / usual) at the newest step, with its usual speed
  lowest speed    the lowest speed of any of the stations since the log
  queue           the longest row of neighbouring measuring stations that are slow at the newest step: their number
                  and the distance from the first to the last (postmiles, in km); also the longest so far
  slow minutes    5 minutes for every step since the log with a slow station
  recovered       there was slow traffic, and no station was slow on the last two steps

Severity (fixed thresholds, not tuned on data). `severity` is the worst class reached since the log, so it
only grows; `severity_now` is the same rule on the last two measured steps, so it goes down again when the queue
clears. The page shows the class now and names the worst one beside it; alerts and the scoreboard use the worst:
  blocked               a station at 15 mph or less and at most 50% of usual on two steps in a row
  queue                 two or more neighbouring stations slow at the same step, or one station at most 50% of
                        usual on two steps in a row
  slowing               a station slow on any step
  no measurable effect  none of these
  no working sensor     no station within 3 km was measuring since the log
  waiting for data      the log is newer than the newest sensor step (the feed lags about 10 minutes)

Order of the list: by the delay the sensors measure now (`triage.py`: vehicle-hours lost against the usual speed
from 0.5 mile downstream to 5 miles upstream of the collision, on its side of the road; the whole stretch, so
two collisions in one queue both carry it, and `delay_now_split_vh` gives the equal share), largest first, with
`rank` 1, 2, 3 ... Only collisions logged in the last 3 hours that have the sensors for it are ranked; the
others follow, never mixed in, by class and then newest first, with `delay_status` saying why there is no number.
Inside the class "no working sensor", and only there, the collisions of the last 3 hours with "blocking"
reported in the first 5 minutes come first.

Beside the impact, four things that do not come from the 3 km rule above:

  log             whether the log entry is still in the highway patrol feed (`open`), when it was last seen
                  there, and its type now (`collect.log_state`). Not known for an entry that left the feed
                  before this was stored, or while the feed has not been fetched for 15 minutes
  road state      "still slow" / "flowing again" / "no queue", from the loops now (`triage.road_state`), with the
                  times; it does not depend on the log entry being open, and lasts as long as the rank
  blocking        `blocking_5min`: a coded dispatcher line with "blocking" written at most 5 minutes after the
                  logged minute (`flags`: when each of five codes was first written and first seen here)
  sign            a Caltrans message sign with a crash or incident text, under the strict rule of
                  `match_signs`: same route, the direction the log names, at most 10 km upstream along the
                  road, text first seen from 10 minutes before to 120 minutes after the log, and no other
                  road named in the text; one sign text counts for one collision, the nearest ahead of it

  sign travel time `sign_time`: the minutes a Caltrans sign upstream shows to a destination past the collision
                  (`match_sign_times`): same route, the direction the log names, the collision between the sign
                  and the end of its stretch. The feed does not say where a destination is (`stretch_end`).
                  When the destination, or the road of a "VIA ... TO" line, is a route number and stations of
                  that route stand within 2.5 km of the sign's road ahead of it, the stretch ends there
                  (`end_by`: "junction"). Otherwise it is the free-flow minutes (`lowest`: the lowest the sign
                  showed in 14 days) at 65 mph along the sign's own route ("minutes"), so a place reached over
                  another road gives a stretch that is wrong past the junction; a "VIA" line whose junction
                  is not found gives no stretch. `shown` says whether the page may show it: a stretch that
                  ends at a junction, or one by the minutes when the sign stands at most 5 miles before the
                  collision and `lowest` has seen 5 days. With several: those that may be shown first, then
                  the nearest sign, on one sign the junction before the minutes, then the destination the
                  sign names first (the later lines are more often reached over another road).
                  While the collision is at most 3 hours old and the sign shows the time now. It gives no
                  rank and no class: whether a rise in these minutes says anything about a collision has not
                  been tested. `miles_before` is a difference of postmiles: it understates the distance
                  where the postmiles of a route jump

For the test on this installation's own data, one row per fused collision is appended to `data/triage.jsonl` at
the first cycle at or after log + 10 minutes, with what was known then (`decision_row`).

  python -m roadwatch.fuse          needs a running or finished detector state; prints data/fused.json
"""
import datetime as dt
import json
import re

import numpy as np

from . import context, triage
from .common import (OBS_MIN, append_jsonl, fmt, iter_jsonl, metres, now_pacific, parse_time, path, read_json,
                     step_of, time_of, write_json)

RADIUS_M = 3000.0
SLOW = triage.SLOW
VERY_SLOW = 0.5
BLOCKED_MPH = 15.0
KM_PER_MILE = 1.609344
SEVERITIES = ("blocked", "queue", "slowing", "no measurable effect", "no working sensor", "waiting for data")
RANK = {s: i for i, s in enumerate(SEVERITIES)}
ALARM_BEFORE, ALARM_AFTER = 30, 60
WINDOW_STEPS = triage.OPEN_STEPS     # the impact is measured for 3 hours after the log, as long as the rank lasts
RANKED_MINUTES = 5 * triage.OPEN_STEPS       # a collision keeps its rank this long: what the page asks for
SETTLED_MIN = 60
LOG_STALE_MIN = 15                   # the feed not fetched for this long: whether an entry is open is not known
BLOCKING_MIN = 5                     # "blocking" written this soon after the log is the marker of the row
SIGN_TEXT = re.compile(r"CRASH|COLLISION|ACCIDENT|INCIDENT", re.I)
SIGN_LANES = re.compile(r"BLO?C?KE?D|CLSD|CLOSED", re.I)
SIGN_ROAD = re.compile(r"\b([NSEW])[- ]?(\d{1,3})\b", re.I)          # "N-680", "W134": the road a text names
SIGN_UP_KM = 10.0                    # as explain.SIGN_UP_KM, the distance signs already had here: not tuned
SIGN_BEFORE_MIN, SIGN_AFTER_MIN = 10, 120
SIGN_TIME_MPH = 65.0                 # the stretch of a travel time: its free-flow minutes at this speed
SIGN_ROUTE = re.compile(r"^(?:(?:I|US|CA|SR|HWY|RTE|JCT)[- ]?)?(\d{1,3})$", re.I)    # a destination that is a road
JUNCTION_M = 2500.0                  # stations of that road this near the sign's road: the junction
JUNCTION_REACH = 1.5                 # looked for up to this many times the free-flow minutes at 65 mph
SHOWN_MILES = 5.0                    # a stretch by the minutes is shown only with the sign this near the collision
LOWEST_MIN_DAYS = 5                  # and only when the lowest minutes have seen this many days (the plan's number)
# Measured once, on another year: the numbers are quoted as what was seen there, not as what this list does today.
RANKING_NOTE = ("Sorted by the delay the sensors measure now: vehicle-hours lost per hour against the usual speed, "
                "from half a mile past the collision to 5 miles before it, largest first. Two collisions in one "
                "queue both carry its delay. It is a measurement of the road now, not a forecast. Sorting by this "
                "number was measured once, on the highway patrol log of November and December 2024 with the sensor "
                "data of the XTraffic dataset (Gou et al.; CC BY-NC 4.0, non-commercial use only), 13,297 logged "
                "collisions with sensors: 10 minutes after the log, the first 5% of this order held 37% (32 to 44) "
                "of the delay of the next three hours, against 17% when sorting by the log alone, and half of the "
                "delay was in the first 18 collisions a day (13 to 24) instead of 46. Limits: only collisions "
                "with working sensors get a number (53% of them in 2024); the order reads the state of the road, "
                "so some of what it puts first is congestion that was there anyway (about a third of the heavy "
                "cases in 2024); here every log entry is ranked on its own, with a position worked out from its "
                "coordinates, where the study merged the entries of one collision and had a postmile; it has not "
                "been confirmed on 2026 data yet.")
RANKING_SOURCE = {"study": "research/impact-triage", "dataset": "XTraffic 2024 (Gou et al.)",
                  "url": "https://www.kaggle.com/datasets/gpxlcj/xtraffic", "licence": "CC BY-NC 4.0"}
DEFINITION = ("Collisions the highway patrol already logged, with the traffic impact measured by the sensors. The "
              "police log is the source of truth, so this is not a detection by roadwatch.")
# The three notes under the list. Every number in them is named with where it was seen; none is a promise.
ROAD_STATE_NOTE = ("Still slow / flowing again is read from the loop sensors, not from the log, and stays on the row "
                   "after the log entry has closed. Still slow: a measuring station between half a mile past the "
                   "collision and 2 miles before it was at 80% of its usual speed or less in the last 15 minutes, in "
                   "a queue that began within an hour of the log. Flowing again: no such station for 15 minutes. "
                   "It does not say that the collision made the queue: in the 2024 study below such a queue was "
                   "seen at 47% of logged collisions and at 26% of moments with nothing logged, so about half of "
                   "these queues are background traffic. From that study (highway patrol log of 2024 with the "
                   "sensor data of the XTraffic dataset, Gou et al.; CC BY-NC 4.0, non-commercial use only), "
                   "2,545 collisions of November and December 2024 with a queue visible 10 minutes after the log: the "
                   "road was still slow 30 / 60 / 90 / 120 minutes after the log in 70 / 46 / 28 / 18% of them. "
                   "That is a table over all such collisions, not a clock for this one. The log seldom tells "
                   "when the road is clear: of 29,279 collisions with a queue, over all the months of 2024 that "
                   "the study used (22 March to 31 December), the entry closed within 10 minutes "
                   "of the loops' return to usual in 18%, at least 10 minutes earlier in 54% and later in 27.5%. "
                   "Nothing of this has been confirmed on 2026 data: the time a log entry closes is stored only "
                   "since 1 January 2027.")
SIGN_NOTE = ("Shown on a Caltrans sign: a message sign on the same route and direction, at most 10 km before the "
             "collision along the road, showed a crash or incident text first seen between 10 minutes before and "
             "120 minutes after the log; the words are the sign's. A text that names another road does not count, "
             "and one sign text counts for one collision, the nearest ahead of it. A Caltrans operator writes the "
             "sign, so it is a second source where no sensor works; it is not a verified link and not an earlier "
             "one. On 30 December 2026 to 1 January 2027 (45 hours, a holiday week, a storm) 25 logged collisions "
             "had such a sign, 17 of them with no working sensor: 1.3% of the 1,334 collisions without a sensor. "
             "The text was first seen 22 minutes after the log (median; never before it; signs are read every 4 "
             "minutes). With the sign times moved one day earlier or later the rule still matched 1 collision "
             "where it had matched 8, and 1 where it had matched 16, so about one match in ten may be chance. A "
             "looser match (same route, 25 km, any direction) had given 46 "
             "collisions; the strict rule keeps 15 of them, drops 31 and adds 10. Whether a sign marks a heavier "
             "collision has not been measured.")
BLOCKING_NOTE = ("Blocking reported in the first 5 minutes: a line of the dispatcher's log written at most 5 minutes "
                 "after the logged minute carried a code for blocked lanes (read by a list of patterns, best effort; "
                 "the text is not kept). Among the collisions with no working sensor logged in the last 3 hours "
                 "these come first; where sensors measure, the order by delay is unchanged. The evidence is small: "
                 "in one holiday night, 31 December 2026 to 1 January 2027, 319 collisions with sensors, the 32% "
                 "with such a line held 50% of the delay measured in the three hours after the log (17 of 103 "
                 "were among the heaviest tenth, against 15 of 216 without). One night, and the rule was not "
                 "fixed before looking. Those counts were made before the reading was tightened: a line that "
                 "denies or doubts it (not blocking, no lanes blocked, unknown if blocking) no longer counts, "
                 "and BLKD now does; the counts were not made again, because the text of the lines is not kept.")
SIGN_TIME_NOTE = ("Sign travel time: the minutes a Caltrans message sign before the collision shows to a place "
                  "past it, beside the lowest it showed in the last 14 days (given once the sign has been "
                  "read on 5 days; it is a lowest value, not a usual one) and the change since the logged "
                  "minute. Shown in the row only where no loop measures. Not tested: it gives no rank and no "
                  "class. The sign's system writes whole minutes over 4 to 40 miles, so a short queue moves "
                  "them little, and traffic that was slow anyway moves them too. The feed does not say where a "
                  "destination is. Where it is a route number and sensors of that route stand beside the "
                  "sign's road, the stretch ends at that junction; for the others it is taken as the lowest "
                  "minutes at 65 mph along the sign's own road, which is wrong past the junction when the "
                  "place is reached over another road. An independent review on 1 January 2027, a small "
                  "sample with the geography judged by hand, found 38 of 231 matches of 24 hours on the wrong "
                  "road (15 of the 134 with no working sensor), all of them on stretches placed by the "
                  "minutes (38 of 170) and none of the 61 that end at a junction. So the row shows a stretch "
                  "by the minutes only when the sign stands at most 5 miles before the collision and has been "
                  "read on 5 days; the others are kept in the data and not shown. Under that rule the review "
                  "found none wrong among 72 shown over 24 hours, which still allows up to 5.1% (upper 95% "
                  "bound). Seen on 1 January 2027, a "
                  "holiday, in 60 readings over 118 minutes: 68 signs showed times to 170 destinations (40 "
                  "signs in the Bay Area, 14 around San Bernardino and Riverside, 13 around Sacramento, 1 in "
                  "Los Angeles); of 681 collisions with no working sensor in 24 hours, 72 to 107 lay on such a "
                  "stretch (nearest to farthest destination, every stretch by the minutes). Of 33 collisions "
                  "with minutes before and after, "
                  "4 showed a rise of 2 minutes or more (12%), against 10.8% of 1,001 moments with no "
                  "collision: no effect shown, and too few to show one. A sign shows times only while its "
                  "operators do not need it for something else.")
NOTES = {"road_state": ROAD_STATE_NOTE, "sign": SIGN_NOTE, "blocking": BLOCKING_NOTE, "sign_time": SIGN_TIME_NOTE}


def fused_path():
    return path("fused.json")


def triage_path():
    return path("triage.jsonl")


def _severity(slow, very, stopped, runs):
    """The class of a set of steps: slow, very, stopped [steps, stations]; runs: the longest slow row of each."""
    two = lambda F: bool((F[1:] & F[:-1]).any()) if len(F) > 1 else False
    if two(stopped):
        return "blocked"
    if max(r[0] for r in runs) >= 2 or two(very):
        return "queue"
    return "slowing" if slow.any() else "no measurable effect"


def _longest_run(flags, pm):
    """Longest row of True in `flags` (stations in road order): (number, km from first to last)."""
    best, start = (0, 0.0), None
    for i, f in enumerate(list(flags) + [False]):
        if f and start is None:
            start = i
        if not f and start is not None:
            n = i - start
            if n > best[0]:
                best = (n, abs(pm[i - 1] - pm[start]) * KM_PER_MILE)
            start = None
    return best


def impact(V, U, pm):
    """Impact at one set of stations in road order. V: speed [steps since the log, stations], NaN where not
    measuring; U: usual speed, same shape; pm: postmiles. Returns the dict of measures, or None when nothing
    was measured."""
    meas = np.isfinite(V)
    if not meas.any():
        return None
    with np.errstate(invalid="ignore"):
        ratio = V / U
        slow = ratio <= SLOW
        very = ratio <= VERY_SLOW
        stopped = very & (V <= BLOCKED_MPH)
    runs = []
    for t in range(len(V)):
        m = meas[t]
        runs.append(_longest_run(slow[t][m], pm[m]) if m.any() else (0, 0.0))
    last = max(t for t in range(len(V)) if meas[t].any())
    j = int(np.nanargmin(ratio[last])) if np.isfinite(ratio[last]).any() else int(np.nanargmin(V[last]))
    steps_slow = int(slow.any(1).sum())
    tail = [t for t in range(len(V)) if meas[t].any()][-2:]
    return {"severity": _severity(slow, very, stopped, runs),
            "severity_now": _severity(slow[tail], very[tail], stopped[tail], [runs[t] for t in tail]),
            "speed_mph": round(float(V[last, j]), 1),
            "usual_speed_mph": round(float(U[last, j]), 1) if np.isfinite(U[last, j]) else None,
            "lowest_speed_mph": round(float(np.nanmin(V)), 1),
            "queue_stations": int(runs[last][0]), "queue_km": round(float(runs[last][1]), 1),
            "longest_queue_stations": int(max(r[0] for r in runs)),
            "longest_queue_km": round(float(max(runs)[1]), 1),
            "slow_minutes": 5 * steps_slow,
            "recovered": bool(steps_slow and not any(slow[t].any() for t in tail)),
            "stations_measuring": int(meas.any(0).sum())}


def match_signs(road, collisions, signs):
    """The strict match of message signs to logged collisions: {collision id: sign}.

    road: explain.Road; collisions: dicts with id, logged, route, direction (as the log names it: without one
    there is no match), lat, lon; signs: spans of context.load_signs. A sign text counts when it reads CRASH,
    COLLISION, ACCIDENT or INCIDENT, the sign stands on the same route and direction, from 0 to 10 km upstream of
    the collision along the road (positions as in triage.position), and the text was first seen from 10 minutes
    before to 120 minutes after the log, both ends included. A text that names a road ("CRASH W-80", "INCIDENT /
    W134 ...") counts only for that road. One sign text counts for one collision: the nearest
    one downstream of it. A collision with several such signs gets the nearest. The returned sign holds
    message, name, km_upstream, since, until, minutes_after_log and lanes (the text names blocked lanes)."""
    by_road = {}
    for c in collisions:
        if c.get("direction") and c.get("logged"):
            by_road.setdefault((c["route"], c["direction"]), []).append(c)
    where, out = {}, {}
    for s in signs:
        on = by_road.get((s["route"], s["direction"]))
        if not on or not SIGN_TEXT.search(s["message"]):
            continue
        named = {(int(n), w.upper()) for w, n in SIGN_ROAD.findall(s["message"])}
        if named and (s["route"], s["direction"]) not in named:
            continue                                      # the sign tells of a crash on another road
        x_sign = triage.position(road, s["route"], s["direction"], s["lat"], s["lon"])
        if x_sign is None:
            continue
        since, best = parse_time(s["since"]), None
        for c in on:
            after = (since - parse_time(c["logged"])).total_seconds() / 60
            if not -SIGN_BEFORE_MIN <= after <= SIGN_AFTER_MIN:
                continue
            if c["id"] not in where:
                where[c["id"]] = triage.position(road, c["route"], c["direction"], c["lat"], c["lon"])
            if where[c["id"]] is None:
                continue
            up = (x_sign - where[c["id"]]) * KM_PER_MILE
            if 0 <= up <= SIGN_UP_KM and (best is None or up < best[0]):
                best = (up, int(after), c["id"])
        if best and (best[2] not in out or best[0] < out[best[2]]["km_upstream"]):
            out[best[2]] = {"message": s["message"], "name": s["name"], "km_upstream": round(float(best[0]), 1),
                            "since": s["since"], "until": s["until"], "minutes_after_log": best[1],
                            "lanes": bool(SIGN_LANES.search(s["message"]))}
    return out


def stretch_end(road, s, x_sign):
    """How far past its sign the stretch of a travel-time series runs along the sign's own road:
    (miles, "junction" or "minutes"), or None when it cannot be placed. s: a series of context.load_sign_times;
    x_sign: triage.position of the sign. See the module text."""
    reach = s["lowest"] * SIGN_TIME_MPH / 60
    named = SIGN_ROUTE.match(s["via"] or s["destination"])
    if named and int(named.group(1)) != s["route"]:
        cols = road.chain[(s["route"], s["direction"])]
        past = x_sign + road.s[cols] / KM_PER_MILE            # miles past the sign (x grows upstream, s downstream)
        ahead = (past >= 0) & (past <= JUNCTION_REACH * reach)
        cols, past = cols[ahead], past[ahead]
        other = [c for (route, _), c in road.chain.items() if route == int(named.group(1))]
        if len(cols) and other:
            other = np.concatenate(other)
            d = metres(road.lat[cols][:, None], road.lon[cols][:, None], road.lat[other][None], road.lon[other][None]).min(1)
            k = int(np.argmin(d))
            if d[k] <= JUNCTION_M:
                return float(past[k]), "junction"
    return None if s["via"] else (reach, "minutes")


def match_sign_times(road, collisions, series):
    """The travel-time series whose stretch holds each collision: {collision id: [match, ...]}, in the order of
    the module text (those that may be shown, the nearest sign, the junction, the first line of the sign).

    road: explain.Road; collisions: dicts with id, route, direction (as the log names it: without one there is no
    match) and x (triage.position; None: no match); series: the series of context.load_sign_times. A series
    counts when its sign stands on the same route and direction, upstream of the collision, and the collision
    lies before the end of the stretch (`stretch_end`). A match holds `series`, `miles_before` (sign to
    collision), `stretch_miles`, `end_by` and `shown`."""
    by_road = {}
    for c in collisions:
        if c.get("direction") and c.get("x") is not None:
            by_road.setdefault((c["route"], c["direction"]), []).append(c)
    where, out = {}, {}
    for s in series:
        on = by_road.get((s["route"], s["direction"]))
        if not on or not s.get("lowest"):
            continue
        if s["sign"] not in where:
            where[s["sign"]] = triage.position(road, s["route"], s["direction"], s["lat"], s["lon"])
        x_sign = where[s["sign"]]
        end = None if x_sign is None else stretch_end(road, s, x_sign)
        if end is None:
            continue
        for c in on:
            before = x_sign - c["x"]
            if 0 <= before <= end[0]:
                out.setdefault(c["id"], []).append({
                    "series": s, "miles_before": round(float(before), 1), "stretch_miles": round(end[0], 1),
                    "end_by": end[1], "shown": end[1] == "junction" or (before <= SHOWN_MILES and
                                                                        len(s["low"]) >= LOWEST_MIN_DAYS)})
    for found in out.values():
        found.sort(key=lambda m: (not m["shown"], m["miles_before"], m["end_by"] != "junction", m["series"]["line"]))
    return out


def sign_time_at(match, logged, when):
    """What a matched series showed at `when` and at the logged minute (both 'YYYY-MM-DD HH:MM'): the values of
    one entry of `sign_times` in the stored row."""
    s = match["series"]
    return {"sign": s["sign"], "destination": s["destination"], "via": s["via"], "line": s["line"],
            "minutes": context.minutes_at(s, when), "minutes_at_log": context.minutes_at(s, logged),
            "lowest": s["lowest"], "lowest_days": len(s["low"]), "miles_before": match["miles_before"],
            "stretch_miles": match["stretch_miles"], "end_by": match["end_by"], "shown": match["shown"]}


def blocking_early(flags, logged):
    """Whether "blocking" was written at most 5 minutes after the logged minute. flags: the incident's entry of
    collect.flags_of, or None."""
    b = (flags or {}).get("blocking")
    return bool(b) and parse_time(b["time"]) <= parse_time(logged) + dt.timedelta(minutes=BLOCKING_MIN)


def _log(log_state, ident, now):
    """The state of the log entry itself (see the module text), or None when nothing is known of it."""
    if not log_state:
        return None
    o = log_state["open"].get(ident)
    if o:
        fresh = now - parse_time(log_state["fetched"]) <= dt.timedelta(minutes=LOG_STALE_MIN)
        return {"open": True if fresh else None, "last_seen": log_state["fetched"], "type": o["type"]}
    c = log_state["closed"].get(ident)
    return c and {"open": False, "last_seen": c["last_seen"], "gone": c["gone"], "type": c["type"]}


def build(det, incidents, alarms, cams, tier_order, newest, hours=24, now=None, signs=(), flags=None,
          log_state=None, sign_times=None):
    """Fused events for the collisions logged in the last `hours` before the newest scored step `newest`.
    det: the detector (station table, day arrays, usual profiles); incidents: rows of data/incidents.jsonl;
    alarms: rows of data/alarms.jsonl; cams: cameras.Cameras or None; now: the Pacific wall clock for the age
    (default: the end of the newest sensor step); signs: message sign spans (context.load_signs); flags: codes
    of the dispatcher's lines per incident (collect.flags_of); log_state: collect.log_state; sign_times: the
    travel times on signs (context.load_sign_times)."""
    from .explain import Road
    S = det.S
    g1 = newest + 1
    g0 = g1 - hours * 12 - 2
    obs = det.rows("obs", g0, g1)
    speed = det.rows("speed", g0, g1)
    V = np.where(obs >= OBS_MIN, speed, np.nan)
    U = det.usual_rows("speed", g0, g1)
    with_data = np.nonzero(obs.any(1))[0]
    first_data = int(with_data[0]) if len(with_data) else len(obs)
    lat, lon, route, direction, pm = S.lat.values, S.lon.values, S.fwy.values, S["dir"].values, S.abs_pm.values
    sid = S.id.values
    rank = {t: i for i, t in enumerate(tier_order)}
    by_station = {}
    for a in alarms:
        if a["level"] in rank:
            by_station.setdefault(a["station"], []).append(a)
    t_first, t_newest = time_of(g0), time_of(newest) + dt.timedelta(minutes=5)
    now = now or t_newest
    out, located = [], []
    for r in incidents:
        if not r.get("collision") or r.get("route") is None or not r.get("logged"):
            continue
        t = parse_time(r["logged"])
        if t < t_first or t > t_newest + dt.timedelta(minutes=30):
            continue
        idx = np.nonzero((route == r["route"]) & np.isfinite(lat))[0]
        if len(idx) == 0:
            continue
        d = metres(r["lat"], r["lon"], lat[idx], lon[idx])
        idx, d = idx[d <= RADIUS_M], d[d <= RADIUS_M]
        if len(idx) == 0:
            continue                                      # not on a stretch with stations: outside this tier
        if r.get("direction"):
            keep = direction[idx] == r["direction"]
            if keep.any():
                idx, d = idx[keep], d[keep]
        e = {"id": r["id"], "tier": "fused", "time": r["logged"], "type": r["type"], "place": r.get("place", ""),
             "route": r["route"], "direction": r.get("direction"), "lat": r["lat"], "lon": r["lon"],
             "district": int(S.district.values[idx[np.argmin(d)]]), "data_to": fmt(t_newest),
             "age_min": int((now - t).total_seconds() // 60), "_first_seen": r.get("first_seen"),
             "log": _log(log_state, r["id"], now), "flags": (flags or {}).get(r["id"])}
        e["blocking_5min"] = blocking_early(e["flags"], r["logged"])
        r0 = step_of(t) - 1 - g0                          # the step before the one that holds the logged time
        if r0 + 1 < first_data:
            continue                                      # logged before the sensors were collected here
        best = None
        if r0 < len(V):
            r0, r1 = max(r0, 0), r0 + 2 + WINDOW_STEPS
            i0 = step_of(t) - g0
            for way in sorted(set(direction[idx])):
                cols = idx[direction[idx] == way]
                cols = cols[np.argsort(pm[cols])]
                m = impact(V[r0:r1, cols], U[r0:r1, cols], pm[cols])
                if m and (best is None or (RANK[m["severity"]], -m["slow_minutes"]) <
                          (RANK[best["severity"]], -best["slow_minutes"])):
                    best = {**m, "measured_direction": way, "_cols": cols}
            if best is None:
                e["severity"] = "no working sensor"
        else:
            e["severity"] = "waiting for data"
        if best:
            cols = best.pop("_cols")
            e.update(best)
            if i0 < len(V):                               # the class as it stood at the step of the logged minute
                then = impact(V[r0:i0 + 1, cols], U[r0:i0 + 1, cols], pm[cols])
                # stations that measured later but not yet then: no working sensor, not "waiting for data"
                e["_then"] = ({k: then[k] for k in ("severity", "speed_mph", "usual_speed_mph", "queue_stations",
                                                    "queue_km", "stations_measuring")}
                              if then else {"severity": "no working sensor"})
            # the sensor model's alarms at these stations, from 30 minutes before to 60 minutes after the log
            hits = [(int((parse_time(a["alarm_time"]) - t).total_seconds() // 60), rank[a["level"]], a["level"])
                    for c in cols for a in by_station.get(int(sid[c]), [])]
            hits = [h for h in hits if -ALARM_BEFORE <= h[0] <= ALARM_AFTER]
            if hits:
                e["alarm"] = {"minutes_after_log": min(h[0] for h in hits), "first_level": min(hits)[2],
                              "strictest_level": min(hits, key=lambda h: h[1])[2]}
            else:
                e["alarm"] = None
        e["severity_rank"] = RANK[e["severity"]]
        e.setdefault("severity_now", e["severity"])
        # the side of the road for the delay: the one the log names, else the worse one found above
        e["direction_inferred"] = not r.get("direction") and bool(best)
        located.append({"id": r["id"], "logged": r["logged"], "route": r["route"], "lat": r["lat"], "lon": r["lon"],
                        "direction": r.get("direction") or (best or {}).get("measured_direction")})
        out.append(e)
    # ---- delay now (triage.py), and the order of the list
    road = Road(S)
    delays = triage.measure(road, speed, det.rows("flow", g0, g1), U, obs, g0, newest, located)
    shown = match_signs(road, [{**c, "direction": e["direction"]} for c, e in zip(located, out)], signs)
    times = match_sign_times(road, [{"id": e["id"], "route": e["route"], "direction": e["direction"],
                                     "x": delays[e["id"]]["x"]} for e in out],
                             ((sign_times or {}).get("series") or {}).values())
    for e in out:
        m = delays[e["id"]]
        n = m["now"] or {}
        e["sign"] = shown.get(e["id"])
        # the travel times at log + 10 minutes for the stored row; on the row, the first one still shown now
        due = parse_time(e["time"]) + dt.timedelta(minutes=triage.DECIDE_MIN)
        e["_sign_times"] = [v for v in (sign_time_at(t, e["time"], fmt(min(due, now))) for t in times.get(e["id"], []))
                            if v["minutes"] is not None or v["minutes_at_log"] is not None]
        e["sign_time"] = None
        if now <= parse_time(e["time"]) + dt.timedelta(minutes=RANKED_MINUTES):
            for t in times.get(e["id"], []):
                v = sign_time_at(t, e["time"], fmt(now))
                if v["minutes"] is not None:
                    at_log = v["minutes_at_log"]
                    e["sign_time"] = {**v, "name": t["series"]["name"], "since": t["series"]["since"],
                                      "change_since_log": None if at_log is None else v["minutes"] - at_log}
                    break
        if e["sign"]:                                     # a text counts as up until 10 minutes after it was last seen
            e["sign"]["up"] = now <= parse_time(e["sign"]["until"]) + dt.timedelta(minutes=10)
        q = m["road"]
        e["road_state"] = q and {"state": q["state"], **({} if "last" not in q else {
            "slow_from": fmt(time_of(q["first"])), "slow_to": fmt(time_of(q["last"] + 1)),
            "slow_to_minutes_after_log": int((time_of(q["last"] + 1) - parse_time(e["time"])).total_seconds() // 60)})}
        e.update({"delay_now_vh": n.get("delay_vh"), "delay_now_split_vh": n.get("delay_split_vh"),
                  "delay_since_log_vh": m["since_log"], "stations_used": n.get("stations_used", 0),
                  "covered_miles": n.get("covered_miles"), "sharing": n.get("sharing"),
                  "delay_step": fmt(time_of(n["step"])) if n else None,
                  "delay_status": None if n else m["status"], "same_collision_as": m["merged_into"],
                  "postmile": None if m["x"] is None else round(abs(m["x"]), 2), "rank": None,
                  "_decision": m["decision"]})
    if cams is not None:
        have = bool(cams.load())
        for e in out:
            e["cameras"] = cams.near(e["route"], e.get("measured_direction") or e.get("direction"),
                                     e["lat"], e["lon"]) if have else None
    out.sort(key=lambda e: e["time"], reverse=True)
    # not ranked: by severity, then newest first; with no working sensor, and only there, the collisions of the
    # last 3 hours with blocking reported in the first 5 minutes come before the others
    out.sort(key=lambda e: (e["severity_rank"], not (e["blocking_5min"] and e["severity"] == "no working sensor"
                                                     and e["age_min"] <= RANKED_MINUTES)))
    # ranked: the largest delay now first; equal delays (most often 0) by the class now, then newest first
    out.sort(key=lambda e: (1, 0, 0) if e["delay_now_vh"] is None else (0, -e["delay_now_vh"], RANK[e["severity_now"]]))
    for i, e in enumerate(out):
        if e["delay_now_vh"] is not None:
            e["rank"] = i + 1
    return out


def decision_row(e, now):
    """The row of data/triage.jsonl for one fused collision: what was known 10 minutes after its log. The sensor
    values are those of the step that holds the logged minute (or one of the two before it), whenever the row is
    written; `written` tells when that was. Only codes, places and numbers: no text of the log lines.
    `sign_times`: every travel-time series whose stretch holds the collision (`match_sign_times`) and that
    showed a time at the logged minute or at log + 10, with or without loops there: the minutes at log + 10
    (`minutes`), at the logged minute (`minutes_at_log`) and the lowest of the last 14 days (`lowest`, over
    `lowest_days` days seen), with how the stretch was ended (`end_by`), the miles from the sign, the line of
    the sign and whether the page might show it (`shown`): the rows are broader than the page, so that the later
    test can filter. A null among the first two: the sign showed something else then, or the row was written
    more than 4 hours late."""
    d, then = e.get("_decision") or {}, e.get("_then") or {}
    unknown = e["severity"] if e["severity_rank"] >= RANK["no working sensor"] else "waiting for data"
    return {"id": e["id"], "logged": e["time"], "first_seen": e.get("_first_seen"), "written": fmt(now),
            "flags": e.get("flags"), "blocking_5min": e.get("blocking_5min"),
            "sign_since": (e.get("sign") or {}).get("since"), "sign_times": e.get("_sign_times", []),
            "type": e["type"], "place": e["place"], "route": e["route"],
            "direction": e.get("direction") or e.get("measured_direction"),
            "direction_inferred": e["direction_inferred"], "lat": e["lat"], "lon": e["lon"],
            "district": e["district"], "postmile": e["postmile"], "same_collision_as": e["same_collision_as"],
            "sensor_step": fmt(time_of(d["step"])) if d else None, "delay_vh": d.get("delay_vh"),
            "delay_split_vh": d.get("delay_split_vh"), "stations_used": d.get("stations_used", 0),
            "covered_miles": d.get("covered_miles"), "sharing": d.get("sharing"),
            "severity": then.get("severity", unknown), **{k: then.get(k) for k in (
                "speed_mph", "usual_speed_mph", "queue_stations", "queue_km", "stations_measuring")}}


_stored = {"path": None, "ids": set()}


def store_decisions(events, now):
    """Append the row of every fused collision that is at least 10 minutes old and has none yet. Once per
    collision: the ids already in the file are read when the file is first used."""
    p = triage_path()
    if _stored["path"] != p:
        _stored.update(path=p, ids={r["id"] for r in iter_jsonl(p)})
    due = [e for e in events if e["id"] not in _stored["ids"] and
           now >= parse_time(e["time"]) + dt.timedelta(minutes=triage.DECIDE_MIN)]
    if due:
        append_jsonl(p, [decision_row(e, now) for e in due])
        _stored["ids"] |= {e["id"] for e in due}
    return len(due)


def summary(events, newest_time):
    """Counts over the fused events that are settled (logged at least 60 minutes before the newest sensor step)."""
    limit = fmt(parse_time(newest_time) - dt.timedelta(minutes=SETTLED_MIN))
    ev = [e for e in events if e["time"] <= limit]
    s = {"collisions": len(ev), "by_severity": {k: sum(e["severity"] == k for e in ev) for k in SEVERITIES[:5]},
         "from": min((e["time"] for e in ev), default=None), "to": limit}
    measured = [e for e in ev if e["severity_rank"] <= RANK["no measurable effect"]]
    with_alarm = [e for e in measured if e.get("alarm")]
    s["measured"] = len(measured)
    s["with_sensor_alarm"] = len(with_alarm)
    s["alarm_minutes_after_log_median"] = (float(np.median([e["alarm"]["minutes_after_log"] for e in with_alarm]))
                                           if with_alarm else None)
    s["with_alarm_by_severity"] = {k: [sum(bool(e.get("alarm")) for e in measured if e["severity"] == k),
                                       sum(e["severity"] == k for e in measured)] for k in SEVERITIES[:4]}
    cam = [e for e in ev if e.get("cameras") is not None]
    s["with_camera"] = [sum(bool(e["cameras"]) for e in cam), len(cam)] if cam else None
    return s


def update(det, incidents, alarms, cams, tier_order, now=None, signs=(), flags=None, log_state=None,
           sign_times=None):
    """Build the fused events from the detector's current arrays, write data/fused.json and append the rows of
    data/triage.jsonl that are due. now: the Pacific wall clock (default: the computer's); signs, flags,
    log_state, sign_times: see build."""
    state = read_json(det.state_path, {"last_scored": {}})
    if not state["last_scored"]:
        return None
    newest = max(state["last_scored"].values())
    now = now or now_pacific()
    events = build(det, incidents, alarms, cams, tier_order, newest, now=now, signs=signs, flags=flags,
                   log_state=log_state, sign_times=sign_times)
    stored = store_decisions(events, now)
    for e in events:
        for k in [k for k in e if k.startswith("_")]:     # working values
            del e[k]
    newest_time = fmt(time_of(newest) + dt.timedelta(minutes=5))
    out = {"built": newest_time, "definition": DEFINITION, "ranking_note": RANKING_NOTE,
           "ranking_source": RANKING_SOURCE, "notes": NOTES, "stored": stored,
           "severities": list(SEVERITIES),
           "thresholds": {"slow_ratio": SLOW, "very_slow_ratio": VERY_SLOW, "blocked_mph": BLOCKED_MPH,
                          "radius_km": RADIUS_M / 1000},
           "summary": summary(events, newest_time), "events": events}
    write_json(fused_path(), out)
    return out


def main():
    print(json.dumps(read_json(fused_path(), {}), indent=1)[:4000])


if __name__ == "__main__":
    main()
