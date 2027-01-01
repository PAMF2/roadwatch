"""Every alarm event gets an explanation, or is called unexplained.

For each event (alarms of neighbouring stations merged, see detect.build_events):

 head and tail   at the event's 5-minute step, the row of slow measuring stations (speed at most 80% of usual) that
                 holds the event's stations, followed along the road: its most downstream station is the head, its
                 most upstream one the tail. Travel runs to larger postmiles for N and E, except on the routes
                 whose postmiles grow the other way in the station table (`reversed_routes`: I-580, SR-71,
                 I-780).
 causes looked for, each on the same route (and direction when the source gives one):
   near rule        a highway patrol incident within 3 km of the event's station, logged from 30 minutes before
                    to 60 minutes after the event (the rule the scoreboard always used)
   head rule        an incident from 1 km upstream to 10 km downstream of the head, logged from 120 minutes before
                    to 60 minutes after: the event is the queue of that incident
   message sign     a sign up to 10 km upstream of the head showed an incident text at the event's time
   road works       a lane closure that the crew reported in place at the event's time, overlapping the stretch
                    from 1 km upstream of the tail to 3 km downstream of the head
   recurrence       on at least 3 of the last 7 days of the same type (Monday to Friday, or weekend) the station
                    was this slow (at most 1.1 times the event's speed) within 10 minutes of this clock time
 class           the first that applies: collision logged (near rule, collision) / queue of an incident downstream
                 (head rule) / other incident logged (near rule, or message sign) / road works / recurring
                 congestion / unexplained. A collision found by the head rule outranks another incident nearby.
 class at alarm  the same with only the incidents logged up to 10 minutes after the event's time, which is what
                 was known when the alarm came out. Events that were unexplained then and reached the monthly
                 level or stricter are the tier "unexplained, strong": nothing was logged nearby when the alarm
                 came out. That is all the name says. Each is followed for 90 minutes and counted twice:
   wide rule        an incident under the near or the head rule, logged from 10 to 90 minutes after the event
   at the place     an incident within 800 m on the same route and direction, logged from 10 to 60 minutes after
                 with the minutes from the event to that entry (the time to the next entry, not a lead over the
                 first call) and whether traffic recovered.
 chance          the same counts where no alarm was: other measuring stations at the same minutes, and the
                 same stations at the same clock time on other stored days of the same type. Both only where
                 the station was measuring, had no alarm in the hour before and the near rule knew nothing.
                 The reference has no queue head, so its wide count uses the near rule alone; the events are
                 counted that way too (`followed_nearby`), to compare like with like.

None of these thresholds was tuned on data. A cause "explains" in the sense of this list; it is not proof.
Measured on the 2024 archive (XTraffic, 8 districts, December 2024, monthly level): 2.9% of the alarms with nothing
logged within 3 km were followed by an entry at the place within 60 minutes, against 1.6% at the same place and
clock on other weeks and 2.0% at equally slow moments without an alarm. So the tier is not a list of events
nobody has reported.

  python -m roadwatch.explain           print the summary of data/events.json
"""
import datetime as dt
import json
import os

import numpy as np

from . import context, evaluate
from .common import (DAY, OBS_MIN, date_of, fmt, metres, parse_time, path, read_json, save_npy, step_of, time_of,
                     write_json)
from .detect import build_events

SLOW = 0.8
KM = 1.609344
NEAR_M, NEAR_BEFORE, NEAR_AFTER = 3000.0, 30, 60
HEAD_UP_KM, HEAD_DOWN_KM, HEAD_BEFORE, HEAD_AFTER = 1.0, 10.0, 120, 60
SIGN_UP_KM = 10.0
WORKS_UP_KM, WORKS_DOWN_KM = 1.0, 3.0
KNOWN_AFTER_MIN = 10          # an incident logged up to here was known when the alarm came out
FOLLOW_MIN = 90
PLACE_M, PLACE_AFTER = 800.0, 60          # "at the place": this close, same route and direction, this soon
CHANCE_QUIET_MIN = 60         # a reference station had no alarm of any tier in the hour before
CHANCE_DAYS = 21              # other days looked at for the same station and clock
CHANCE_MIN_MOMENTS = 200      # under this many reference moments a share is not shown
# Measured once, on another year: quoted as what was seen there, not as what this tier does today.
FOLLOW_NOTE = ("Unexplained, strong means that nothing was logged nearby when the alarm came out. It does not mean "
               "that something happened which nobody has reported. Measured once, on the highway patrol log of "
               "December 2024 with the sensor data of the XTraffic dataset (Gou et al.; CC BY-NC 4.0, non-commercial "
               "use only), 8 districts, monthly level, 3,100 alarms with nothing logged within 3 km: 2.9% (2.3 to "
               "3.4) were followed by a log entry at the place within 60 minutes, against 1.6% at the same place "
               "and clock on other weeks and 2.0% at equally slow moments without an alarm. About half of the "
               "alarms never followed had a log entry elsewhere; for 27% an incident had been logged farther "
               "down the same road before the alarm, so the station was in its queue. No stricter level came "
               "near one half. Limits: one dataset, one winter month, another model than this page's.")
FOLLOW_SOURCE = {"study": "research/sensors-first", "dataset": "XTraffic 2024 (Gou et al.)",
                 "url": "https://www.kaggle.com/datasets/gpxlcj/xtraffic", "licence": "CC BY-NC 4.0"}
RECUR_DAYS, RECUR_MIN_SLOW, RECUR_FACTOR = 7, 3, 1.1
MAX_GAP_MILES = 5.0
STRONG_LEVELS = 2             # the first two tiers of the manifest (confirmed, monthly) count as strong
CLASSES = ("collision logged", "queue of an incident downstream", "other incident logged", "road works",
           "recurring congestion", "unexplained")
NOT_ALERTED = ("road works", "recurring congestion")


def events_path():
    return path("events.json")


REVERSED_MIN_STATIONS = 5            # fewer stations on a route: the postmiles are taken to grow north and east
REVERSED_R = -0.9                    # correlation of postmile and coordinate at or under this: they grow the other way


def reversed_routes(S):
    """The routes whose postmiles grow south (for a route signed N and S) or west (signed E and W) in the station
    table: {(route, "NS" or "EW")}. Postmiles are taken to grow north and east; a route is listed here when its
    stations say otherwise: at least 5 of them, spread at least as far along the signed axis as across it (a
    route signed east that runs north has no east to compare with), and a correlation of postmile with latitude
    (N and S) or longitude (E and W) of -0.9 or under. On the table of 2026: I-580 and I-780 (postmiles grow
    westward) and SR-71 (southward)."""
    out = set()
    lat, lon, pm = S.lat.values, S.lon.values, S.abs_pm.values
    ok = np.isfinite(lat) & np.isfinite(pm)
    axis = np.where(np.isin(S["dir"].values, ("N", "S")), "NS", "EW")
    for route in np.unique(S.fwy.values[ok]):
        for ax in ("NS", "EW"):
            k = ok & (S.fwy.values == route) & (axis == ax)
            if k.sum() < REVERSED_MIN_STATIONS:
                continue
            north, east = lat[k], lon[k] * np.cos(np.radians(lat[k].mean()))
            along, across = (north, east) if ax == "NS" else (east, north)
            if np.ptp(along) >= np.ptp(across) and np.ptp(along) > 0 and np.ptp(pm[k]) > 0 \
                    and np.corrcoef(pm[k], along)[0, 1] <= REVERSED_R:
                out.add((int(route), ax))
    return out


class Road:
    """The stations of every route and direction in driving order, to measure along the road."""

    def __init__(self, S):
        self.S = S
        self.lat, self.lon = S.lat.values, S.lon.values
        way = np.where(np.isin(S["dir"].values, ("N", "E")), 1.0, -1.0)
        self.reversed = reversed_routes(S)
        for route, ax in self.reversed:                           # N and E run to smaller postmiles there
            way[(S.fwy.values == route) & np.isin(S["dir"].values, tuple(ax))] *= -1
        self.s = S.abs_pm.values * way * KM                       # km along the direction of travel
        self.col = {int(i): k for k, i in enumerate(S.id.values)}
        self.chain = {}
        ok = np.isfinite(self.lat)
        for key, idx in S[ok].groupby(["fwy", "dir"]).indices.items():
            cols = np.nonzero(ok)[0][idx]
            self.chain[(int(key[0]), key[1])] = cols[np.argsort(self.s[cols])]

    def locate(self, route, direction, lat, lon, max_m=5000.0):
        """Position (km along the direction of travel) of a point on a route: that of the nearest station of
        this route and direction, or None when none is within 5 km."""
        cols = self.chain.get((route, direction))
        if cols is None or lat is None:
            return None
        d = metres(lat, lon, self.lat[cols], self.lon[cols])
        k = int(np.argmin(d))
        return float(self.s[cols[k]]) if d[k] <= max_m else None


class Recurrence:
    """Speeds of the last 7 same-type days, from the parsed archive days that are on disk (none is downloaded)."""

    def __init__(self, archive, S):
        self.archive, self.S, self.day, self.dates, self.table = archive, S, None, [], None

    def load(self, day):
        if self.day == day:
            return
        self.day, date = day, date_of(day)
        p = path("profile", f"recur_{date:%Y%m%d}.npy")
        meta = read_json(p + ".json", None)
        if meta is not None and os.path.exists(p):
            self.dates, self.table = meta["dates"], np.load(p)
            return
        from .drift import archive_day_arrays
        weekend = date.weekday() >= 5
        dates, parts = [], []
        for back in range(1, 29):
            d = date - dt.timedelta(days=back)
            if (d.weekday() >= 5) != weekend or not all(self.archive.local(k, d) for k in (4, 7)):
                continue
            a = archive_day_arrays(self.archive, self.S, d)
            parts.append(np.where(a["obs"] >= OBS_MIN, a["speed"], np.nan).astype(np.float16))
            dates.append(f"{d:%Y-%m-%d}")
            if len(dates) == RECUR_DAYS:
                break
        self.dates = dates
        self.table = np.stack(parts) if parts else np.zeros((0, DAY, len(self.S)), np.float16)
        save_npy(p, self.table)
        write_json(p + ".json", {"dates": dates})

    def slow_days(self, day, step, col, speed):
        """(days on which the station was this slow at this clock time, days looked at)."""
        self.load(day)
        if len(self.dates) == 0 or speed is None:
            return 0, 0
        x = self.table[:, max(step - 2, 0):step + 3, col].astype(np.float32)
        seen = np.isfinite(x).any(1)
        with np.errstate(invalid="ignore"):
            slow = np.nanmin(np.where(np.isfinite(x), x, np.inf), 1) <= RECUR_FACTOR * speed
        return int((slow & seen).sum()), int(seen.sum())


def _pick(cands):
    """The best cause among candidate (collision, rule, minutes, km, incident) tuples: collisions first, then
    the near rule, then the closest in time."""
    return min(cands, key=lambda c: (not c[0], c[1] != "near", abs(c[2]))) if cands else None


def _cause_dict(c):
    collision, rule, minutes, km, r = c
    return {"id": r["id"], "type": r["type"], "collision": collision, "logged": r["logged"], "rule": rule,
            "minutes_after_event": int(round(minutes)), "km": round(float(km), 1), "place": r.get("place", ""),
            "lat": r["lat"], "lon": r["lon"]}


def _class(cause, sign, works, recurring):
    if cause and cause["collision"]:
        return "collision logged" if cause["rule"] == "near" else "queue of an incident downstream"
    if cause:
        return "other incident logged" if cause["rule"] == "near" else "queue of an incident downstream"
    if sign:
        return "other incident logged"
    if works:
        return "road works"
    if recurring:
        return "recurring congestion"
    return "unexplained"


def explain(det, events, incidents, closures, signs, recurrence, tier_order, newest):
    """Add head, tail, causes, class, class at alarm and the follow-up to each event (in place)."""
    S, road = det.S, Road(det.S)
    g1 = newest + 1
    g0 = g1 - 26 * 12
    obs = det.rows("obs", g0, g1)
    V = np.where(obs >= OBS_MIN, det.rows("speed", g0, g1), np.nan)
    U = det.usual_rows("speed", g0, g1)
    with np.errstate(invalid="ignore"):
        slow = V <= SLOW * U
    meas = np.isfinite(V)
    by_route = {}
    for r in incidents:
        if r.get("route") is not None and r.get("logged"):
            if "_t" not in r:
                r["_t"] = evaluate.minutes(r["logged"])
            by_route.setdefault(r["route"], []).append(r)
    works_by_route, signs_by_route = {}, {}
    for c in closures:
        span = context.active_span(c)
        if span:
            works_by_route.setdefault(c["route"], []).append((span, c))
    for s in signs:                                               # a text counts until 10 minutes after it was last seen
        s["_until"] = fmt(parse_time(s["until"]) + dt.timedelta(minutes=10))
        signs_by_route.setdefault((s["route"], s["direction"]), []).append(s)
    strong = set(tier_order[:STRONG_LEVELS])
    pm, name, sid = S.abs_pm.values, S["name"].values, S.id.values
    newest_min = (time_of(newest) - evaluate.EPOCH).total_seconds() / 60 + 5

    for e in events:
        key = (e["route"], e["direction"])
        chain = road.chain.get(key)
        lead = road.col.get(e["station"])
        t = evaluate.minutes(e["time"])
        g = step_of(parse_time(e["time"])) - 1                    # the step that ended at the event's time
        row = g - g0
        # ---- head and tail
        head = tail = lead
        n_slow = 0
        if chain is not None and lead is not None and 0 <= row < len(V):
            pos = {int(c): i for i, c in enumerate(chain)}
            mine = sorted(pos[road.col[s]] for s in e["stations"] if road.col.get(s) in pos)
            if mine:
                def walk(p, step):
                    last = p
                    q = p + step
                    while 0 <= q < len(chain):
                        c = chain[q]
                        if abs(pm[c] - pm[chain[last]]) > MAX_GAP_MILES:
                            break
                        if meas[row, c]:
                            if not slow[row, c]:
                                break
                            last = q
                        q += step
                    return last
                hi, lo = walk(mine[-1], 1), walk(mine[0], -1)
                head, tail = int(chain[hi]), int(chain[lo])
                n_slow = int(sum(bool(slow[row, chain[q]]) for q in range(lo, hi + 1)))
        for label, c in (("head", head), ("tail", tail)):
            e[label] = None if c is None else {"station": int(sid[c]), "name": name[c], "abs_pm": float(pm[c]),
                                               "lat": _f(road.lat[c]), "lon": _f(road.lon[c])}
        s_head = road.s[head] if head is not None else None
        s_tail = road.s[tail] if tail is not None else None
        e["queue_km"] = round(float(s_head - s_tail), 1) if head is not None else None
        e["queue_stations"] = n_slow

        # ---- incidents: near rule and head rule
        cands, place = [], []
        for r in by_route.get(e["route"], ()):
            dtm = r["_t"] - t
            if not -HEAD_BEFORE <= dtm <= max(HEAD_AFTER, FOLLOW_MIN):
                continue
            if r.get("direction") and r["direction"] != e["direction"]:
                same_way = False
            else:
                same_way = True
            if e["lat"] is not None and -NEAR_BEFORE <= dtm <= FOLLOW_MIN:
                d = float(metres(e["lat"], e["lon"], r["lat"], r["lon"]))
                if d <= NEAR_M:
                    cands.append((r["collision"], "near", dtm, d / 1000, r))
                    if d <= PLACE_M and same_way and KNOWN_AFTER_MIN < dtm <= PLACE_AFTER:
                        place.append(cands[-1])
                    continue
            if same_way and s_head is not None:
                s_inc = road.locate(e["route"], e["direction"], r["lat"], r["lon"])
                if s_inc is not None and -HEAD_UP_KM <= s_inc - s_head <= HEAD_DOWN_KM:
                    cands.append((r["collision"], "head", dtm, s_inc - s_head, r))
        in_window = [c for c in cands if c[2] <= (NEAR_AFTER if c[1] == "near" else HEAD_AFTER)]
        known = [c for c in in_window if c[2] <= KNOWN_AFTER_MIN]
        later = [c for c in cands if KNOWN_AFTER_MIN < c[2] <= FOLLOW_MIN]

        # ---- message sign up to 10 km upstream of the head
        sign = None
        if s_head is not None:
            for s in signs_by_route.get(key, ()):
                if s["since"] <= e["time"] <= s["_until"]:
                    s_sign = road.locate(e["route"], e["direction"], s["lat"], s["lon"])
                    if s_sign is not None and 0 <= s_head - s_sign <= SIGN_UP_KM:
                        if sign is None or s_head - s_sign < sign["km_upstream"]:
                            sign = {"message": s["message"], "name": s["name"], "km_upstream": round(float(s_head - s_sign), 1)}
        e["sign"] = sign

        # ---- road works: a closure in place over the stretch
        works = None
        if s_head is not None:
            for (a, b), c in works_by_route.get(e["route"], ()):
                if not a <= e["time"] <= b or (c["directions"] and e["direction"] not in c["directions"]):
                    continue
                sa = road.locate(e["route"], e["direction"], *c["begin"])
                sb = road.locate(e["route"], e["direction"], *c["end"])
                if sa is None or sb is None:
                    continue
                if min(sa, sb) <= s_head + WORKS_DOWN_KM and max(sa, sb) >= s_tail - WORKS_UP_KM:
                    works = {"work": c["work"], "type": c["type"], "lanes_closed": c["lanes_closed"], "in_place": a}
                    break
        e["works"] = works

        # ---- recurrence at the event's station
        e["recurring"] = None
        if lead is not None and e.get("speed_mph") is not None:
            n, seen = recurrence.slow_days(g // DAY, g % DAY, lead, e["speed_mph"])
            if seen:
                e["recurring"] = {"slow_days": n, "days": seen, "is": bool(seen >= RECUR_MIN_SLOW and n >= RECUR_MIN_SLOW)}
        rec = bool(e["recurring"] and e["recurring"]["is"])

        cause, cause0 = _pick(in_window), _pick(known)
        e["cause"] = _cause_dict(cause) if cause else None
        e["class"] = _class(e["cause"], sign, works, rec)
        e["class_at_alarm"] = _class(_cause_dict(cause0) if cause0 else None, sign, works, rec)
        e["collision_near"] = any(c[0] and c[1] == "near" and -NEAR_BEFORE <= c[2] for c in in_window)
        e["collision_any_rule"] = any(c[0] for c in in_window)
        e["strong"] = e["level"] in strong
        e["unexplained_strong"] = bool(e["strong"] and e["class_at_alarm"] == "unexplained")

        # ---- follow-up of the unexplained, strong events
        e["follow"] = None
        if e["unexplained_strong"]:
            first = _pick([c for c in later if c[2] == min(x[2] for x in later)]) if later else None
            here = min(place, key=lambda c: c[2]) if place else None
            rec_after = None
            if lead is not None and 0 <= row < len(V):
                ok = meas[row:, lead] & ~slow[row:, lead]
                both = ok[1:] & ok[:-1]
                hit = np.nonzero(both)[0]
                if len(hit) and 5 * (int(hit[0]) + 1) <= FOLLOW_MIN:
                    rec_after = 5 * (int(hit[0]) + 1)
            e["follow"] = {"settled": bool(newest_min - t >= FOLLOW_MIN),
                           "incident_later": _cause_dict(first) if first else None,
                           "nearby": any(c[1] == "near" for c in later),
                           "at_place": _cause_dict(here) if here else None,
                           "recovered_after_min": rec_after}
    return events


def _place(r):
    """What the chance reference holds of an incident: minute, place, road; None when it names no route."""
    if r.get("route") is None or not r.get("logged") or r.get("lat") is None:
        return None
    return r["_t"], r["lat"], r["lon"], r["route"], r.get("direction") or ""


def _log_arrays(incidents):
    """The incidents that carry a route, as arrays sorted by logged minute. `incidents`: rows of the log, or
    what `_place` gives for them."""
    R = sorted((r for r in (_place(r) if isinstance(r, dict) else r for r in incidents) if r is not None),
               key=lambda r: r[0])
    return {"t": np.array([r[0] for r in R], float), "lat": np.array([r[1] for r in R], float),
            "lon": np.array([r[2] for r in R], float), "route": np.array([r[3] for r in R], float),
            "dir": np.array([r[4] for r in R], dtype=object)}


def _moments(lat, lon, route, direction, t, I):
    """For places (arrays) at minute t, against the log arrays I: `quiet` = the near rule knew nothing there when
    an alarm at t would have come out; `at_place`, `nearby` = an incident was logged later at the place
    (PLACE_M, same route and direction, up to PLACE_AFTER) and under the near rule (up to FOLLOW_MIN)."""
    n = len(lat)
    a = int(np.searchsorted(I["t"], t - NEAR_BEFORE, side="left"))
    b = int(np.searchsorted(I["t"], t + FOLLOW_MIN, side="right"))
    if b <= a:
        return np.ones(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    dtm = I["t"][a:b] - t
    d = metres(np.asarray(lat)[:, None], np.asarray(lon)[:, None], I["lat"][None, a:b], I["lon"][None, a:b])
    near = (np.asarray(route, float)[:, None] == I["route"][None, a:b]) & (d <= NEAR_M)
    quiet = ~(near & (dtm <= KNOWN_AFTER_MIN)[None]).any(1)
    later = near & (dtm > KNOWN_AFTER_MIN)[None]
    way = (I["dir"][None, a:b] == "") | (I["dir"][None, a:b] == np.asarray(direction, dtype=object)[:, None])
    return quiet, (later & (d <= PLACE_M) & way & (dtm <= PLACE_AFTER)[None]).any(1), later.any(1)


def chance_reference(det, events, stamps, incidents, newest, log_from=None):
    """The follow-up counts where no alarm was, for the settled unexplained, strong events of `events`.

    other_stations  every other station at the minute of each event
    other_days      the station of each event at the same clock time on the other days of the same type (Monday
                    to Friday, or weekend) up to CHANCE_DAYS away that the stored log covers

    A moment counts only where the station was measuring, no alarm of any tier had come out there in the hour
    before, and the near rule knew nothing. `stamps`: every stored alarm as (station id, start of its 5-minute
    step, ...), the form the detector keeps them in (`Detector.seen`: the last detect.SEEN_DAYS days); an
    alarm comes out 5 minutes after its stamp. `incidents`: the stored log from CHANCE_DAYS before the first
    event on, as rows or as `_place` gives them (taken as complete from its first `first_seen` on; a time when
    the collector was down is not known here); `log_from`: the minute the first incident of the whole log was
    seen, when `incidents` is not the whole log. Each: moments, followed at the place, followed nearby (near
    rule only: the reference has no queue head for the head rule)."""
    F = [e for e in events if e.get("unexplained_strong") and e["follow"] and e["follow"]["settled"] and e["lat"] is not None]
    out = {k: {"moments": 0, "at_place": 0, "nearby": 0} for k in ("other_stations", "other_days")}
    out["events"], out["min_moments"] = len(F), CHANCE_MIN_MOMENTS
    if log_from is None:
        log_from = min((evaluate.minutes(r["first_seen"]) for r in incidents
                        if isinstance(r, dict) and r.get("first_seen")), default=None)
    if not F or log_from is None:
        return out
    for r in incidents:
        if isinstance(r, dict) and "_t" not in r and r.get("logged"):
            r["_t"] = evaluate.minutes(r["logged"])
    I = _log_arrays(incidents)
    S = det.S
    lat, lon, route, way = S.lat.values, S.lon.values, S.fwy.values, S["dir"].values
    col = {int(i): k for k, i in enumerate(S.id.values)}
    log_to = (time_of(newest) - evaluate.EPOCH).total_seconds() / 60 + 5

    def rang_between(t):                 # stamps of the alarms that came out from CHANCE_QUIET_MIN before t to t
        return tuple(fmt(evaluate.EPOCH + dt.timedelta(minutes=m)) for m in (t - CHANCE_QUIET_MIN - 5, t - 5))

    first = rang_between(min(evaluate.minutes(e["time"]) for e in F))[0]
    recent, own = [], {e["station"]: [] for e in F}
    for a in stamps:
        if a[1] >= first:
            recent.append((a[0], a[1]))
        if a[0] in own:
            own[a[0]].append(a[1])
    mine = sorted({col[e["station"]] for e in F if e["station"] in col})
    obs_days = {}                        # day -> % observed of the events' stations, or None when not stored
    for e in F:
        t = evaluate.minutes(e["time"])
        g = step_of(parse_time(e["time"])) - 1
        ok = np.isfinite(lat) & (det.rows("obs", g, g + 1)[0] >= OBS_MIN)
        for s in e["stations"]:
            if s in col:
                ok[col[s]] = False
        lo, hi = rang_between(t)
        for s, x in recent:
            if lo <= x <= hi and s in col:
                ok[col[s]] = False
        c = np.nonzero(ok)[0]
        quiet, here, near = _moments(lat[c], lon[c], route[c], way[c], t, I)
        o = out["other_stations"]
        o["moments"], o["at_place"], o["nearby"] = (o["moments"] + int(quiet.sum()), o["at_place"] + int((quiet & here).sum()),
                                                    o["nearby"] + int((quiet & near).sum()))
        weekend = parse_time(e["time"]).weekday() >= 5
        o = out["other_days"]
        for k in range(-CHANCE_DAYS, CHANCE_DAYS + 1):
            t2 = t + k * 1440.0
            if k == 0 or ((parse_time(e["time"]) + dt.timedelta(days=k)).weekday() >= 5) != weekend:
                continue
            if t2 - NEAR_BEFORE < log_from or t2 + FOLLOW_MIN > log_to or e["station"] not in col:
                continue
            g2 = g + k * DAY
            if g2 // DAY not in obs_days:
                a = det.stored_day("obs", g2 // DAY)
                obs_days[g2 // DAY] = None if a is None else a[:, mine]
            a = obs_days[g2 // DAY]
            lo, hi = rang_between(t2)
            if (a is None or a[g2 % DAY, mine.index(col[e["station"]])] < OBS_MIN
                    or any(lo <= x <= hi for x in own[e["station"]])):
                continue
            quiet, here, near = _moments([e["lat"]], [e["lon"]], [e["route"]], [e["direction"]], t2, I)
            if quiet[0]:
                o["moments"], o["at_place"], o["nearby"] = o["moments"] + 1, o["at_place"] + int(here[0]), o["nearby"] + int(near[0])
    for o in (out["other_stations"], out["other_days"]):
        enough = o["moments"] >= CHANCE_MIN_MOMENTS
        o["share_at_place"] = o["at_place"] / o["moments"] if enough else None
        o["share_nearby"] = o["nearby"] / o["moments"] if enough else None
    return out


def _f(x):
    return float(x) if np.isfinite(x) else None


def tier_stats(L, rng):
    """Counts and shares (with 95% bootstrap intervals) over a list of explained events."""
    strict, i1 = evaluate._boot_share([e["collision_near"] for e in L], rng)
    wide, i2 = evaluate._boot_share([e["collision_any_rule"] for e in L], rng)
    expl, i3 = evaluate._boot_share([e["class"] != "unexplained" for e in L], rng)
    return {"events": len(L), "classes": {c: sum(e["class"] == c for e in L) for c in CLASSES},
            "collision_near": int(sum(e["collision_near"] for e in L)), "share_collision_near": strict, "interval_near": i1,
            "collision_any_rule": int(sum(e["collision_any_rule"] for e in L)), "share_collision_any_rule": wide,
            "interval_any_rule": i2, "explained": int(sum(e["class"] != "unexplained" for e in L)),
            "share_explained": expl, "interval_explained": i3}


def summary(events, per_tier, newest_time, seed=0, chance=None):
    """Counts over the settled events (at least 60 minutes old; follow-ups at least 90). `per_tier`: for each
    tier, the events built from that tier's alarms alone (the scoreboard's events); `events`: all tiers merged;
    `chance`: what chance_reference gave for the same events."""
    rng = np.random.default_rng(seed)
    limit = fmt(parse_time(newest_time) - dt.timedelta(minutes=60))
    settled = lambda L: [e for e in L if e["time"] <= limit]
    out = {"from": min((e["time"] for e in settled(events)), default=None), "to": limit,
           "tiers": {t: tier_stats(settled(L), rng) for t, L in per_tier.items()}}
    F = [e for e in events if e.get("unexplained_strong") and e["follow"] and e["follow"]["settled"]]
    later = [e["follow"]["incident_later"] for e in F if e["follow"]["incident_later"]]
    here = [e["follow"]["at_place"] for e in F if e["follow"]["at_place"]]
    out["unexplained_strong"] = {
        "events": len(F), "incident_logged_later": len(later),
        "collision_logged_later": sum(bool(x["collision"]) for x in later),
        "minutes_to_entry_median": float(np.median([x["minutes_after_event"] for x in later])) if later else None,
        "followed_nearby": sum(bool(e["follow"]["nearby"]) for e in F),
        "followed_at_place": len(here), "collision_at_place": sum(bool(x["collision"]) for x in here),
        "chance": chance,
        "recovered_without_a_log": sum(1 for e in F if not e["follow"]["incident_later"]
                                       and e["follow"]["recovered_after_min"] is not None),
        "still_slow_without_a_log": sum(1 for e in F if not e["follow"]["incident_later"]
                                        and e["follow"]["recovered_after_min"] is None),
        "open": sum(1 for e in events if e.get("unexplained_strong") and e["follow"] and not e["follow"]["settled"])}
    return out


def update(det, alarms, incidents, cams, tier_order, recurrence):
    """Build the explained events of the last 24 hours and write data/events.json."""
    state = read_json(det.state_path, {"last_scored": {}})
    if not state["last_scored"]:
        return None
    newest = max(state["last_scored"].values())
    newest_time = fmt(time_of(newest) + dt.timedelta(minutes=5))
    since = fmt(parse_time(newest_time) - dt.timedelta(hours=24))
    for r in incidents:
        if "_t" not in r and r.get("logged"):
            r["_t"] = evaluate.minutes(r["logged"])
    ev = evaluate.current_events(alarms, [r for r in incidents if r.get("logged")], tier_order, since, cams)
    closures, signs = context.load_closures(), context.load_signs(since)
    explain(det, ev, incidents, closures, signs, recurrence, tier_order, newest)
    # the log for the chance reference: it looks CHANCE_DAYS back from the events, not further; read as a stream,
    # and of each incident only its minute, place and road are held
    strong = [evaluate.minutes(e["time"]) for e in ev if e.get("unexplained_strong")]
    log, facts = (evaluate.read_log(min(strong) - CHANCE_DAYS * 1440 - NEAR_BEFORE, keep=_place) if strong
                  else ([], {"first_seen": None}))
    chance = chance_reference(det, ev, det.seen, log, newest, log_from=facts["first_seen"])
    older = fmt(parse_time(since) - dt.timedelta(minutes=60))
    per_tier = {}
    for tier in tier_order:                               # the scoreboard's events: one tier's alarms alone
        L = [e for e in build_events([a for a in alarms if a["alarm_time"] >= older], tier_order, only=tier)
             if e["time"] >= since]
        per_tier[tier] = explain(det, L, incidents, closures, signs, recurrence, tier_order, newest)
    out = {"built": newest_time, "classes": list(CLASSES), "summary": summary(ev, per_tier, newest_time, chance=chance),
           "events": ev}
    write_json(events_path(), out)
    return out


def main():
    print(json.dumps((read_json(events_path(), {}) or {}).get("summary"), indent=1))


if __name__ == "__main__":
    main()
