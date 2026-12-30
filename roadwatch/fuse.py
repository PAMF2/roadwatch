"""The fused tier: collisions the highway patrol already logged on a freeway, with the traffic impact measured
by the sensors, the sensor model's alarm if it raised one, and the nearest cameras.

The source of truth here is the police log, so this tier is not a detection by roadwatch: it tells how bad the
traffic is at a collision somebody already phoned in.

For every logged collision whose road text names a route with stations within 3 km (same direction when the
text gives one; otherwise the direction with the worse impact), from the 5-minute step before the logged time to
the newest step (at most 2 hours after the log), at the stations that are measuring (% observed >= 50).
Collisions logged before this installation had sensor data are left out.

  slow            a station is slow when its speed is at most 80% of its usual speed for that time of week
  speed now       the slowest station (lowest speed / usual) at the newest step, with its usual speed
  lowest speed    the lowest speed of any of the stations since the log
  queue           the longest row of neighbouring measuring stations that are slow at the newest step: their number
                  and the distance from the first to the last (postmiles, in km); also the longest so far
  slow minutes    5 minutes for every step since the log with a slow station
  recovered       there was slow traffic, and no station was slow on the last two steps

Severity, the worst reached since the log (fixed thresholds, not tuned on data):
  blocked               a station at 15 mph or less and at most 50% of usual on two steps in a row
  queue                 two or more neighbouring stations slow at the same step, or one station at most 50% of
                        usual on two steps in a row
  slowing               a station slow on any step
  no measurable effect  none of these
  no working sensor     no station within 3 km was measuring since the log
  waiting for data      the log is newer than the newest sensor step (the feed lags about 10 minutes)

  python -m roadwatch.fuse          needs a running or finished detector state; prints data/fused.json
"""
import datetime as dt
import json

import numpy as np

from .common import OBS_MIN, fmt, metres, parse_time, path, read_json, step_of, time_of, write_json

RADIUS_M = 3000.0
SLOW = 0.8
VERY_SLOW = 0.5
BLOCKED_MPH = 15.0
KM_PER_MILE = 1.609344
SEVERITIES = ("blocked", "queue", "slowing", "no measurable effect", "no working sensor", "waiting for data")
RANK = {s: i for i, s in enumerate(SEVERITIES)}
ALARM_BEFORE, ALARM_AFTER = 30, 60
WINDOW_STEPS = 24            # the impact is measured for at most 2 hours after the log
SETTLED_MIN = 60
DEFINITION = ("Collisions the highway patrol already logged, with the traffic impact measured by the sensors. The "
              "police log is the source of truth, so this is not a detection by roadwatch.")


def fused_path():
    return path("fused.json")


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
    two = lambda F: bool((F[1:] & F[:-1]).any()) if len(F) > 1 else False
    runs = []
    for t in range(len(V)):
        m = meas[t]
        runs.append(_longest_run(slow[t][m], pm[m]) if m.any() else (0, 0.0))
    if two(stopped):
        severity = "blocked"
    elif max(r[0] for r in runs) >= 2 or two(very):
        severity = "queue"
    elif slow.any():
        severity = "slowing"
    else:
        severity = "no measurable effect"
    last = max(t for t in range(len(V)) if meas[t].any())
    j = int(np.nanargmin(ratio[last])) if np.isfinite(ratio[last]).any() else int(np.nanargmin(V[last]))
    steps_slow = int(slow.any(1).sum())
    tail = [t for t in range(len(V)) if meas[t].any()][-2:]
    return {"severity": severity,
            "speed_mph": round(float(V[last, j]), 1),
            "usual_speed_mph": round(float(U[last, j]), 1) if np.isfinite(U[last, j]) else None,
            "lowest_speed_mph": round(float(np.nanmin(V)), 1),
            "queue_stations": int(runs[last][0]), "queue_km": round(float(runs[last][1]), 1),
            "longest_queue_stations": int(max(r[0] for r in runs)),
            "longest_queue_km": round(float(max(runs)[1]), 1),
            "slow_minutes": 5 * steps_slow,
            "recovered": bool(steps_slow and not any(slow[t].any() for t in tail)),
            "stations_measuring": int(meas.any(0).sum())}


def build(det, incidents, alarms, cams, tier_order, newest, hours=24):
    """Fused events for the collisions logged in the last `hours` before the newest scored step `newest`.
    det: the detector (station table, day arrays, usual profiles); incidents: rows of data/incidents.jsonl;
    alarms: rows of data/alarms.jsonl; cams: cameras.Cameras or None."""
    S = det.S
    g1 = newest + 1
    g0 = g1 - hours * 12 - 2
    obs = det.rows("obs", g0, g1)
    V = np.where(obs >= OBS_MIN, det.rows("speed", g0, g1), np.nan)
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
    out = []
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
             "district": int(S.district.values[idx[np.argmin(d)]]), "data_to": fmt(t_newest)}
        r0 = step_of(t) - 1 - g0                          # the step before the one that holds the logged time
        if r0 + 1 < first_data:
            continue                                      # logged before the sensors were collected here
        best = None
        if r0 < len(V):
            r0, r1 = max(r0, 0), r0 + 2 + WINDOW_STEPS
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
        out.append(e)
    if cams is not None:
        have = bool(cams.load())
        for e in out:
            e["cameras"] = cams.near(e["route"], e.get("measured_direction") or e.get("direction"),
                                     e["lat"], e["lon"]) if have else None
    out.sort(key=lambda e: e["time"], reverse=True)
    out.sort(key=lambda e: e["severity_rank"])            # by severity, then newest first
    return out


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


def update(det, incidents, alarms, cams, tier_order):
    """Build the fused events from the detector's current arrays and write data/fused.json."""
    state = read_json(det.state_path, {"last_scored": {}})
    if not state["last_scored"]:
        return None
    newest = max(state["last_scored"].values())
    events = build(det, incidents, alarms, cams, tier_order, newest)
    newest_time = fmt(time_of(newest) + dt.timedelta(minutes=5))
    out = {"built": newest_time, "definition": DEFINITION, "severities": list(SEVERITIES),
           "thresholds": {"slow_ratio": SLOW, "very_slow_ratio": VERY_SLOW, "blocked_mph": BLOCKED_MPH,
                          "radius_km": RADIUS_M / 1000},
           "summary": summary(events, newest_time), "events": events}
    write_json(fused_path(), out)
    return out


def main():
    print(json.dumps(read_json(fused_path(), {}), indent=1)[:4000])


if __name__ == "__main__":
    main()
