"""The live scoreboard: the detector's alarms against the highway patrol incident feed.

Everything here is measured on what this installation collected; nothing is taken from the research study.
For every tier of the model manifest:

 precision of alarm events   share of settled events with a highway patrol collision (and with an incident of any
                             type) within 3 km on the same route, logged from 30 minutes before to 60 minutes
                             after the event. Settled = the event is at least 60 minutes older than the newest
                             scored step.
 collisions found            collisions "in range" = the road text names a route, and a station of that route
                             (same direction when the text gives one) within 800 m was scored on at least 4 of the
                             9 steps of the window. Found = an alarm on such a station from 15 minutes before to
                             30 minutes after the logged time. Under 100 collisions in range the share is
                             reported as "not known yet".
 false alarms                alarms with no incident of any type within 3 km and 90 minutes, per scored station
                             per day; only alarms at least 90 minutes older than the newest scored step.
 alarms by incident type     for the same settled alarms: the type of the incident nearest in time within 3 km
                             and 90 minutes.
 delay                       alarm time minus logged time, for the collisions found.
 events with a camera        share of the same settled events with a Caltrans camera in service on the same route
                             within 2 km (only when the camera lists were fetched).

Intervals are 95% bootstrap intervals (1,000 resamples: of events, of collisions, of hours for the rate).
The incident log is not ground truth: it holds what was phoned in, with the time the call was logged.

  python -m roadwatch.evaluate          build and print data/scoreboard.json
"""
import datetime as dt
import json
import os

import numpy as np

from .collect import incidents_path
from .common import (DAY, EPOCH, date_of, fmt, metres, now_pacific, parse_time, path, percentile_interval, read_json,
                     read_jsonl, state_dir, time_of, write_json)
from .cameras import Cameras
from .detect import EVENT_MAX_MIN, alarms_path, build_events
from .model import load_stations

NEAR_M = 800.0               # a station "near" a collision
AREA_M = 3000.0              # incident "at the place" of an alarm
FALSE_MIN = 90               # ... and within this many minutes
FOUND_BEFORE, FOUND_AFTER = 15, 30
EVENT_BEFORE, EVENT_AFTER = 30, 60
MIN_COLLISIONS = 100
BOOT = 1000


def minutes(s):
    return (parse_time(s) - EPOCH).total_seconds() / 60.0


def _boot_share(hits, rng):
    """Share and 95% interval of a 0/1 array, resampling its rows."""
    hits = np.asarray(hits, float)
    n = len(hits)
    if n == 0:
        return None, None
    idx = rng.integers(0, n, (BOOT, n))
    return float(hits.mean()), percentile_interval(hits[idx].mean(1))


def load_incidents():
    rows = [r for r in read_jsonl(incidents_path()) if r.get("logged")]
    for r in rows:
        r["_t"] = minutes(r["logged"])
    return rows


def link(lat, lon, t, incidents, before, after, radius=AREA_M):
    """For points (lat, lon, time in minutes): one sorted index array per point, the incidents within `radius`
    metres that were logged from `before` minutes before to `after` minutes after the point's time. Distances
    are computed only inside the time window, so memory does not grow with the length of the log."""
    none = np.zeros(0, np.intp)
    out = [none] * len(lat)
    if len(incidents) == 0 or len(lat) == 0:
        return out
    ilat = np.array([r["lat"] for r in incidents], float)
    ilon = np.array([r["lon"] for r in incidents], float)
    it = np.array([r["_t"] for r in incidents], float)
    order = np.argsort(it, kind="stable")
    its = it[order]
    lat, lon, t = (np.asarray(x, float) for x in (lat, lon, t))
    lo = np.searchsorted(its, t - before, "left")
    hi = np.searchsorted(its, t + after, "right")
    for i in np.nonzero((hi > lo) & np.isfinite(t))[0]:
        js = order[lo[i]:hi[i]]
        d = metres(lat[i], lon[i], ilat[js], ilon[js])
        out[i] = np.sort(js[d <= radius])
    return out


def annotate_events(events, incidents, S=None):
    """Add to each event: `incident` = the nearest incident (by distance) within 3 km and 90 minutes of the event
    (id, type, collision, logged, minutes after the event, km, same_route, coordinates) or None, and
    `match` = 'collision' / 'incident' / None by the precision rule (within 3 km, same route, logged from 30
    minutes before to 60 minutes after the event)."""
    if not events:
        return events
    lat = np.array([e["lat"] if e["lat"] is not None else np.nan for e in events])
    lon = np.array([e["lon"] if e["lon"] is not None else np.nan for e in events])
    t = np.array([minutes(e["time"]) for e in events])
    wide = link(lat, lon, t, incidents, FALSE_MIN, FALSE_MIN)
    rule = link(lat, lon, t, incidents, EVENT_BEFORE, EVENT_AFTER)
    for i, e in enumerate(events):
        e["incident"], e["match"] = None, None
        js = wide[i]
        if len(js):
            d = metres(lat[i], lon[i], [incidents[j]["lat"] for j in js], [incidents[j]["lon"] for j in js])
            same = np.array([incidents[j].get("route") == e["route"] for j in js])
            j = js[np.lexsort((d, ~same))[0]]               # same route first, then nearest
            r = incidents[j]
            e["incident"] = {"id": r["id"], "type": r["type"], "collision": r["collision"], "logged": r["logged"],
                             "minutes_after_event": round(r["_t"] - t[i]), "lat": r["lat"], "lon": r["lon"],
                             "km": round(float(metres(lat[i], lon[i], r["lat"], r["lon"])) / 1000, 1),
                             "same_route": r.get("route") == e["route"], "place": r.get("place", "")}
        js = [j for j in rule[i] if incidents[j].get("route") == e["route"]]
        if js:
            hit = [j for j in js if incidents[j]["collision"]]
            e["match"] = "collision" if hit else "incident"
            if e["incident"] is None or not e["incident"]["same_route"] or (hit and not e["incident"]["collision"]):
                r = incidents[(hit or js)[0]]
                e["incident"] = {"id": r["id"], "type": r["type"], "collision": r["collision"],
                                 "logged": r["logged"], "minutes_after_event": round(r["_t"] - t[i]),
                                 "lat": r["lat"], "lon": r["lon"], "same_route": True, "place": r.get("place", ""),
                                 "km": round(float(metres(lat[i], lon[i], r["lat"], r["lon"])) / 1000, 1)}
    return events


def current_events(alarms, incidents, tiers, since, cams=None):
    """Events (alarms of all tiers merged) whose time is `since` or later, each with its nearest incident and,
    when `cams` is given, its nearby cameras. Alarms up to an hour older are read too, so that an event that
    began earlier keeps its first alarms."""
    older = fmt(parse_time(since) - dt.timedelta(minutes=EVENT_MAX_MIN))
    ev = [e for e in build_events([a for a in alarms if a["alarm_time"] >= older], tiers) if e["time"] >= since]
    annotate_events(ev, incidents)
    if cams is not None:
        cams.attach(ev)
    return ev


def _scored_days():
    """{day number: bool [288, stations]} for every day whose scores are on disk."""
    out = {}
    for f in sorted(os.listdir(state_dir())) if os.path.isdir(state_dir()) else []:
        if f.startswith("score_") and f.endswith(".npy") and ".tmp" not in f:
            day = (dt.datetime.strptime(f[6:14], "%Y%m%d") - EPOCH).days
            out[day] = np.isfinite(np.load(os.path.join(state_dir(), f)))
    return out


def scoreboard(manifest=None, S=None, seed=0, alarms=None):
    from .common import manifest_file
    manifest = manifest or read_json(manifest_file())
    S = load_stations() if S is None else S
    tiers = [t["name"] for t in manifest["tiers"]]
    rng = np.random.default_rng(seed)
    alarms = read_jsonl(alarms_path()) if alarms is None else alarms
    incidents = load_incidents()
    scored = _scored_days()
    cams = Cameras()
    out = {"built": fmt(now_pacific()), "model": manifest["name"], "tiers": {}, "min_collisions": MIN_COLLISIONS}
    steps = [d * DAY + int(i) for d, a in scored.items() for i in np.nonzero(a.any(1))[0]]
    if not steps:
        out["period"] = None
        return out
    g_first, g_last = min(steps), max(steps)
    t_first = (time_of(g_first) - EPOCH).total_seconds() / 60 + 5        # alarm time of the first scored step
    clock = (time_of(g_last) - EPOCH).total_seconds() / 60 + 5           # alarm time of the newest scored step
    t_inc = min((minutes(r["first_seen"]) for r in incidents if r.get("first_seen")), default=None)
    t_start = max(t_first, t_inc) if t_inc is not None else t_first
    as_time = lambda m: fmt(EPOCH + dt.timedelta(minutes=m))
    out["period"] = {"from": as_time(t_start), "to": as_time(clock), "scoring_from": as_time(t_first),
                     "incidents_from": as_time(t_inc) if t_inc is not None else None}

    # station-steps scored per hour (for the false-alarm rate), over the settled part
    hour_steps = {}
    for d, a in scored.items():
        cnt = a.sum(1)
        for i in np.nonzero(cnt)[0]:
            m = (d * DAY + i) * 5 + 5
            if t_start <= m <= clock - FALSE_MIN:
                hour_steps[int(m // 60)] = hour_steps.get(int(m // 60), 0) + int(cnt[i])
    station_days = sum(hour_steps.values()) / DAY
    out["station_days_settled"] = round(station_days, 1)

    # collisions in range
    sid = {int(s): i for i, s in enumerate(S.id.values)}
    slat, slon = S.lat.values, S.lon.values
    sroute, sdir = S.fwy.values, S["dir"].values
    cols = [r for r in incidents if r["collision"] and t_start + FOUND_BEFORE <= r["_t"] <= clock - FOUND_AFTER]
    near = []                                    # per collision: station columns that count for it
    for r in cols:
        ok = np.zeros(len(S), bool)
        if r.get("route") is not None:
            ok = (sroute == r["route"]) & np.isfinite(slat)
            if r.get("direction"):
                ok &= sdir == r["direction"]
            idx = np.nonzero(ok)[0]
            ok = np.zeros(len(S), bool)
            if len(idx):
                ok[idx[metres(r["lat"], r["lon"], slat[idx], slon[idx]) <= NEAR_M]] = True
        js = []
        for j in np.nonzero(ok)[0]:
            g0 = int(np.ceil((r["_t"] - FOUND_BEFORE) / 5.0)) - 1        # steps whose alarm time is in the window
            g1 = int(np.floor((r["_t"] + FOUND_AFTER) / 5.0)) - 1
            n = sum(bool(scored[g // DAY][g % DAY, j]) for g in range(g0, g1 + 1) if g // DAY in scored)
            if n >= 4:
                js.append(int(j))
        near.append(js)
    in_range = [(r, js) for r, js in zip(cols, near) if js]
    out["incidents"] = {"all": len(incidents), "collisions": sum(r["collision"] for r in incidents),
                        "collisions_in_period": len(cols),
                        "collisions_with_route": sum(r.get("route") is not None for r in cols),
                        "collisions_in_range": len(in_range)}

    for tier in tiers:
        A = [a for a in alarms if a["level"] == tier]
        at = np.array([minutes(a["alarm_time"]) for a in A])
        by_station = {}
        for a, m in zip(A, at):
            by_station.setdefault(sid.get(a["station"], -1), []).append(m)
        T = {"alarms": len(A)}

        # precision of events
        ev = build_events(A, tiers, only=tier)
        ev = [e for e in ev if t_start <= minutes(e["time"]) <= clock - EVENT_AFTER]
        annotate_events(ev, incidents)
        hit_c = [e["match"] == "collision" for e in ev]
        hit_a = [e["match"] is not None for e in ev]
        pc, ic = _boot_share(hit_c, rng)
        pa, ia = _boot_share(hit_a, rng)
        T["precision"] = {"events": len(ev), "with_collision": int(sum(hit_c)), "with_any_incident": int(sum(hit_a)),
                          "share_collision": pc, "interval_collision": ic, "share_any": pa, "interval_any": ia}
        cams.attach(ev)
        T["cameras"] = ({"events": len(ev), "with_camera": sum(bool(e["cameras"]) for e in ev)}
                        if cams.rows else None)

        # collisions found
        found, delays = [], []
        for r, js in in_range:
            best = None
            for j in js:
                for m in by_station.get(j, ()):
                    if r["_t"] - FOUND_BEFORE <= m <= r["_t"] + FOUND_AFTER and (best is None or m < best):
                        best = m
            found.append(best is not None)
            if best is not None:
                delays.append(best - r["_t"])
        share, ci = _boot_share(found, rng)
        known = len(found) >= MIN_COLLISIONS
        T["found"] = {"in_range": len(found), "found": int(sum(found)), "known": known,
                      "share": share if known else None, "interval": ci if known else None,
                      "text": None if known else "not known yet"}
        if delays:
            q = np.percentile(delays, [25, 50, 75])
            edges = list(range(-FOUND_BEFORE, FOUND_AFTER + 1, 5))
            T["delay"] = {"n": len(delays), "median": float(q[1]), "q25": float(q[0]), "q75": float(q[2]),
                          "bins_from_min": edges[:-1],
                          "counts": np.histogram(delays, bins=edges)[0].astype(int).tolist()}
        else:
            T["delay"] = {"n": 0}

        # false alarms and alarms by incident type (settled alarms only)
        keep = (at >= t_start) & (at <= clock - FALSE_MIN) if len(at) else np.zeros(0, bool)
        As = [a for a, k in zip(A, keep) if k]
        lat = np.array([a["lat"] if a["lat"] is not None else np.nan for a in As])
        lon = np.array([a["lon"] if a["lon"] is not None else np.nan for a in As])
        L = link(lat, lon, at[keep], incidents, FALSE_MIN, FALSE_MIN)
        false = np.array([len(js) == 0 for js in L], bool)
        it = np.array([r["_t"] for r in incidents]) if incidents else np.zeros(0)
        types, n_col = {}, 0
        for i in np.nonzero(~false)[0]:
            js = L[i]
            n_col += any(incidents[j]["collision"] for j in js)
            k = incidents[js[np.argmin(np.abs(it[js] - at[keep][i]))]]["type"]
            types[k] = types.get(k, 0) + 1
        rate = interval = None
        if station_days > 0:
            hours = sorted(hour_steps)
            pos = {h: i for i, h in enumerate(hours)}
            fa_h = np.zeros(len(hours))
            for m in at[keep][false]:
                if int(m // 60) in pos:
                    fa_h[pos[int(m // 60)]] += 1
            st_h = np.array([hour_steps[h] for h in hours], float)
            rate = float(fa_h.sum() / st_h.sum() * DAY)
            if len(hours) >= 6:
                idx = rng.integers(0, len(hours), (BOOT, len(hours)))
                interval = percentile_interval(fa_h[idx].sum(1) / st_h[idx].sum(1) * DAY)
        T["false_alarms"] = {"settled_alarms": len(As), "false": int(false.sum()), "station_days": round(station_days, 1),
                             "per_station_day": rate, "interval": interval}
        T["alarm_match"] = {"settled_alarms": len(As), "with_any_incident": int((~false).sum()),
                            "with_collision": int(n_col),
                            "by_type": dict(sorted(types.items(), key=lambda kv: -kv[1])[:8])}
        out["tiers"][tier] = T
    return out


def update():
    sb = scoreboard()
    write_json(path("scoreboard.json"), sb)
    return sb


def main():
    print(json.dumps(update(), indent=1))


if __name__ == "__main__":
    main()
