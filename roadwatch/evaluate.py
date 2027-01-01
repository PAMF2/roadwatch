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

Memory. The period is the days whose scores are on disk (14 by default), and that is what one cycle holds:
`alarms.jsonl` and `incidents.jsonl` are kept longer and are read as streams (`read_log`, `read_alarms`): the
rows of the period stay, with the margin each rule needs, and of the older rows only counts.

  python -m roadwatch.evaluate          build and print data/scoreboard.json
"""
import datetime as dt
import json
import os
import sys

import numpy as np

from .collect import incidents_path
from .common import (DAY, EPOCH, date_of, fmt, iter_jsonl, metres, now_pacific, parse_time, path, percentile_interval,
                     read_json, state_dir, time_of, write_json)
from .cameras import Cameras
from .detect import EVENT_MAX_MIN, EVENT_MILES, alarms_path, build_events
from .model import load_stations

NEAR_M = 800.0               # a station "near" a collision
AREA_M = 3000.0              # incident "at the place" of an alarm
FALSE_MIN = 90               # ... and within this many minutes
FOUND_BEFORE, FOUND_AFTER = 15, 30
EVENT_BEFORE, EVENT_AFTER = 30, 60
MIN_COLLISIONS = 100
BOOT = 1000
BOOT_BLOCK = 1 << 18         # row indices drawn at a time when resampling: 2 MB, whatever the number of rows
LOOK_BACK_MIN = 360          # alarms read before the period, for the events that began before it (see read_alarms)


def minutes(s):
    return (parse_time(s) - EPOCH).total_seconds() / 60.0


def _stamp(m):
    """'YYYY-MM-DD HH:MM' of the minute that holds m (minutes since the epoch): the form the logs are in."""
    return fmt(EPOCH + dt.timedelta(minutes=int(np.floor(m))))


def _boot_share(hits, rng):
    """Share and 95% interval of a 0/1 array, resampling its rows. The 1,000 resamples are drawn a few at a
    time: the generator gives the same numbers in the same order as for one draw of 1,000 x rows, so the
    interval is the same to the last digit and the memory no longer grows with the number of rows."""
    hits = np.asarray(hits, float)
    n = len(hits)
    if n == 0:
        return None, None
    rows = max(1, BOOT_BLOCK // n)
    means = [hits[rng.integers(0, n, (min(rows, BOOT - i), n))].mean(1) for i in range(0, BOOT, rows)]
    return float(hits.mean()), percentile_interval(np.concatenate(means))


def _row(r):
    """A row of a log as it is held in memory: the same dict with its keys shared between rows. (Read line by
    line, every row carries its own copy of each key; that is most of what a row weighs.)"""
    return {sys.intern(k): v for k, v in r.items()}


def read_log(since=None, keep=_row):
    """The stored incident log, read as a stream: (rows, facts).
    rows   the incidents logged at minute `since` (minutes since the epoch) or later, in the order of the file,
           each with `_t`; every incident when `since` is None. `keep`: what to hold of such a row (default:
           the row; None from `keep` = hold nothing)
    facts  what is said about the whole file, however long: `all` (incidents), `collisions`, and `first_seen`
           (the minute the first incident was seen, or None)."""
    limit = None if since is None else _stamp(since)
    rows, n, collisions, first = [], 0, 0, None
    for r in iter_jsonl(incidents_path()):
        if not r.get("logged"):
            continue
        n, collisions = n + 1, collisions + r["collision"]
        if r.get("first_seen") and (first is None or r["first_seen"] < first):
            first = r["first_seen"]
        if limit is None or r["logged"] >= limit:
            r["_t"] = minutes(r["logged"])
            r = keep(r)
            if r is not None:
                rows.append(r)
    return rows, {"all": n, "collisions": collisions, "first_seen": None if first is None else minutes(first)}


def _whole_events(alarms, cut, t_start):
    """True when no alarm that came out at `t_start` or later can share an event with an alarm from before
    `cut`. `alarms`: those read, from EVENT_MAX_MIN before `cut` on. An alarm joins an event only within
    EVENT_MAX_MIN of its first alarm and within EVENT_MILES of one of its stations (detect.build_events), so
    what an alarm's event looks like depends only on the alarms chained to it by such steps: the chains are
    followed from the alarms before `cut`, level by level, road by road."""
    last = _stamp(t_start + EVENT_MAX_MIN + 1)
    roads = {}
    for a in alarms:
        if a["alarm_time"] <= last:
            roads.setdefault((a["level"], a["route"], a["direction"]), []).append((minutes(a["alarm_time"]), a["abs_pm"]))
    for road in roads.values():
        t, pm = np.array(road, float).T
        reached = t < cut
        todo = list(np.nonzero(reached)[0])
        while todo:
            i = todo.pop()
            more = (np.abs(t - t[i]) <= EVENT_MAX_MIN) & (np.abs(pm - pm[i]) <= EVENT_MILES) & ~reached
            if (more & (t >= t_start)).any():
                return False
            reached |= more
            todo += list(np.nonzero(more)[0])
    return True


def read_alarms(t_start, look_back=LOOK_BACK_MIN):
    """The stored alarms a scoreboard needs for a period that starts at minute `t_start`, read as a stream:
    (rows, counts). rows: the alarms that came out at `t_start` or later, and those up to `look_back` + 60
    minutes before, in the order of the file; counts: {level: alarms in the whole file}.

    The older alarms are there for the events: an event of the period can hold alarms from before it, and the
    way alarms group into events depends on the alarms before them. The rows are enough when no chain of
    neighbouring alarms leads from before the cut into the period (`_whole_events`); then the events of the
    period are those the whole file would give. When one does, the file is read again from four times further
    back, and so on: to the start of the file if it must be."""
    while True:
        cut = t_start - look_back
        limit = _stamp(cut - EVENT_MAX_MIN)
        rows, counts, left_out = [], {}, 0
        for a in iter_jsonl(alarms_path()):
            counts[a["level"]] = counts.get(a["level"], 0) + 1
            if a["alarm_time"] >= limit:
                rows.append(_row(a))
            else:
                left_out += 1
        if not left_out or _whole_events(rows, cut, t_start):
            return rows, counts
        look_back *= 4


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
    """The scoreboard of the period whose scores are on disk. `alarms`: a list to use instead of the stored
    alarms (replay); the stored ones are read for the period only (read_alarms), and so is the incident log."""
    from .common import manifest_file
    manifest = manifest or read_json(manifest_file())
    S = load_stations() if S is None else S
    tiers = [t["name"] for t in manifest["tiers"]]
    rng = np.random.default_rng(seed)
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
    # the incidents of the period, and those up to 90 minutes before it (the widest rule looks that far back)
    incidents, log = read_log(t_first - FALSE_MIN)
    t_inc = log["first_seen"]
    t_start = max(t_first, t_inc) if t_inc is not None else t_first
    if alarms is None:
        alarms, n_alarms = read_alarms(t_start)
    else:
        n_alarms = {t: sum(a["level"] == t for a in alarms) for t in tiers}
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
    out["incidents"] = {"all": log["all"], "collisions": log["collisions"],      # of the whole stored log
                        "collisions_in_period": len(cols),
                        "collisions_with_route": sum(r.get("route") is not None for r in cols),
                        "collisions_in_range": len(in_range)}

    for tier in tiers:
        A = [a for a in alarms if a["level"] == tier]
        at = np.array([minutes(a["alarm_time"]) for a in A])
        by_station = {}
        for a, m in zip(A, at):
            by_station.setdefault(sid.get(a["station"], -1), []).append(m)
        T = {"alarms": n_alarms.get(tier, 0)}                # of the whole file; A holds those of the period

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
