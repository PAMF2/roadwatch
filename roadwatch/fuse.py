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

For the test on this installation's own data, one row per fused collision is appended to `data/triage.jsonl` at
the first cycle at or after log + 10 minutes, with what was known then (`decision_row`).

  python -m roadwatch.fuse          needs a running or finished detector state; prints data/fused.json
"""
import datetime as dt
import json

import numpy as np

from . import triage
from .common import (OBS_MIN, append_jsonl, fmt, iter_jsonl, metres, now_pacific, parse_time, path, read_json,
                     step_of, time_of, write_json)

RADIUS_M = 3000.0
SLOW = 0.8
VERY_SLOW = 0.5
BLOCKED_MPH = 15.0
KM_PER_MILE = 1.609344
SEVERITIES = ("blocked", "queue", "slowing", "no measurable effect", "no working sensor", "waiting for data")
RANK = {s: i for i, s in enumerate(SEVERITIES)}
ALARM_BEFORE, ALARM_AFTER = 30, 60
WINDOW_STEPS = triage.OPEN_STEPS     # the impact is measured for 3 hours after the log, as long as the rank lasts
RANKED_MINUTES = 5 * triage.OPEN_STEPS       # a collision keeps its rank this long: what the page asks for
SETTLED_MIN = 60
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


def build(det, incidents, alarms, cams, tier_order, newest, hours=24, now=None):
    """Fused events for the collisions logged in the last `hours` before the newest scored step `newest`.
    det: the detector (station table, day arrays, usual profiles); incidents: rows of data/incidents.jsonl;
    alarms: rows of data/alarms.jsonl; cams: cameras.Cameras or None; now: the Pacific wall clock for the age
    (default: the end of the newest sensor step)."""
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
             "age_min": int((now - t).total_seconds() // 60), "_first_seen": r.get("first_seen")}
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
    delays = triage.measure(Road(S), speed, det.rows("flow", g0, g1), U, obs, g0, newest, located)
    for e in out:
        m = delays[e["id"]]
        n = m["now"] or {}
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
    out.sort(key=lambda e: e["severity_rank"])            # not ranked: by severity, then newest first
    # ranked: the largest delay now first; equal delays (most often 0) by the class now, then newest first
    out.sort(key=lambda e: (1, 0, 0) if e["delay_now_vh"] is None else (0, -e["delay_now_vh"], RANK[e["severity_now"]]))
    for i, e in enumerate(out):
        if e["delay_now_vh"] is not None:
            e["rank"] = i + 1
    return out


def decision_row(e, now):
    """The row of data/triage.jsonl for one fused collision: what was known 10 minutes after its log. The sensor
    values are those of the step that holds the logged minute (or one of the two before it), whenever the row is
    written; `written` tells when that was. Only codes, places and numbers: no text of the log lines."""
    d, then = e.get("_decision") or {}, e.get("_then") or {}
    unknown = e["severity"] if e["severity_rank"] >= RANK["no working sensor"] else "waiting for data"
    return {"id": e["id"], "logged": e["time"], "first_seen": e.get("_first_seen"), "written": fmt(now),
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


def update(det, incidents, alarms, cams, tier_order, now=None):
    """Build the fused events from the detector's current arrays, write data/fused.json and append the rows of
    data/triage.jsonl that are due. now: the Pacific wall clock (default: the computer's)."""
    state = read_json(det.state_path, {"last_scored": {}})
    if not state["last_scored"]:
        return None
    newest = max(state["last_scored"].values())
    now = now or now_pacific()
    events = build(det, incidents, alarms, cams, tier_order, newest, now=now)
    stored = store_decisions(events, now)
    for e in events:
        for k in [k for k in e if k.startswith("_")]:     # working values
            del e[k]
    newest_time = fmt(time_of(newest) + dt.timedelta(minutes=5))
    out = {"built": newest_time, "definition": DEFINITION, "ranking_note": RANKING_NOTE,
           "ranking_source": RANKING_SOURCE, "stored": stored,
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
