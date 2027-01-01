"""Delay now: the vehicle-hours that traffic is losing at a logged collision, measured by the loop sensors.

This is a measurement, not a model: it has no fitted weight. It is the number a study ranked logged collisions
by ("the delay the loops measure now"; `research/impact-triage` in the public repository: highway patrol log of
2024 with the sensor data of XTraffic, Gou et al., CC BY-NC 4.0). What comes from that study: the distances and
the 3 hours below are design constants of its plan, written before it looked at its numbers, and kept as they
were; one choice of method, ranking by the newest single step and not by the sum of the last 2, 3 or 6, was
picked on its September-October 2024 span, before the November-December test.

For a logged collision with a route and a direction:

  position        `x` in miles along the road, growing upstream (against the traffic): the postmile between the two
                  nearest stations of that route and direction, taken in proportion to the distances to them
  stretch         the stations of that route and direction from 0.5 mile downstream of `x` to 5 miles upstream
  measuring       a station-step with % observed >= 50, a speed and a flow
  has the sensors the measuring stations cover at least half of the 5.5 miles (a station covers half-way to its
                  measuring neighbours, at most 1 mile to each side, cut at the ends of the stretch), and one of
                  them lies between 0.5 mile downstream and 2 miles upstream of `x`
  delay of a step sum over the measuring stations of
                  flow x (1 / max(speed, 5) - 1 / usual speed) x miles covered, where slower than usual, else 0:
                  vehicle-hours lost in those 5 minutes against the usual speed of that station and time of week
  delay now       the delay of the newest step with the sensors (one of the last three), while the collision is
                  at most 3 hours old: the whole stretch, whoever else was logged on it. The list is ranked by
                  this number, as the study's was
  equal share     beside it, not ranked by: a station-step that lies on the stretch of k collisions logged in the
                  3 hours before it is split equally, 1/k to each, so that a vehicle-hour is counted once; log
                  entries of one collision (same route and direction, within 2 miles and 30 minutes of an
                  earlier entry) count once
  queue at a step a measuring station with a usual speed, between 0.5 mile downstream and 2 miles upstream of
                  `x`, at 80% of its usual speed or less (the study's queue starts at such a station); not
                  known when no station there measures
  road state      from the queue of every step since the logged minute, a step that is not known counting as
                  the one before it: "still slow" while a queue that began in the first 60 minutes has not
                  been gone for 15 minutes (three steps), "flowing again" once it has, "no queue" when none
                  began in the first 60 minutes. This is the study's "back to usual" rule read at the newest
                  step instead of once in hindsight: the study took the first 15 minutes without a queue, the
                  badge goes back to "still slow" if the queue returns. No state when none of the last three
                  steps is known, or after the 3 hours

What is approximated, against the study this follows:

  - Position. The 2024 log gave a postmile; the live feed gives coordinates, so the postmile is interpolated
    between two stations along a straight line. When the road text names no direction, the direction that
    `fuse` found to be the worse one is used and the row says "direction inferred" (the study had no such rows).
  - What is expected anyway. The usual speed is the product's own profile: the median of the three latest same
    weekdays. The delay the profile itself expects is zero by construction (at the usual speed nothing is lost),
    so subtracting it changes nothing and recurring congestion is taken out once, through the usual speed. The
    study's *outcome* took it out a second time with the same clock on other weeks, earlier and later; that
    needs days that do not exist yet when the list is shown, and the study's ranking did not use it either.
  - The equal share (`delay_now_split_vh`, and `delay_split_vh` in the stored row) is the way the study split
    its outcome, applied here to the delay now; the study did not rank by it, and neither does the list.
"""
import numpy as np

from .common import EPOCH, OBS_MIN, metres, parse_time, step_of

DOWN_MI, UP_MI = 0.5, 5.0            # the stretch: downstream and upstream of the collision
CAP_MI = 1.0                         # a station covers at most this far to each side
SCENE_UP_MI = 2.0                    # one measuring station must lie this close upstream (or 0.5 mile downstream)
MIN_COVER = 0.5                      # share of the stretch the measuring stations must cover
V_MIN = 5.0                          # speeds under 5 mph count as 5 (a stopped loop would give endless delay)
OPEN_STEPS = 36                      # a collision is "open" for 3 hours after its logged minute
SLOW = 0.8                           # a station is slow at this share of its usual speed or less
QUEUE_UP_MI = 2.0                    # a queue is a slow station from 0.5 mile downstream to this far upstream
QUEUE_FIRST_STEPS = 12               # only a queue that begins in the first 60 minutes is followed
CLEAR_STEPS = 3                      # back to usual: 15 minutes without a queue
STILL_SLOW, FLOWING, NO_QUEUE = "still slow", "flowing again", "no queue"
MERGE_MI, MERGE_MIN = 2.0, 30        # log entries this close on one road are one collision
DECIDE_MIN = 10                      # the stored row: what was known 10 minutes after the log
LOOK_BACK = 2                        # the newest step with the sensors is looked for this many steps back
LOCATE_M = 5000.0                    # no station of the road this near: no position
MAX_GAP_MI = 5.0                     # no interpolation across a longer gap between two stations
KM_PER_MILE = 1.609344
NO_SENSOR = "no working sensor"
WAITING = "waiting for data"
CLOSED = "older than 3 hours"
NO_ROAD = "no direction or no station of this road nearby"


def position(road, route, direction, lat, lon):
    """Miles along the road (growing upstream) of a point on a route and direction, or None when no station of
    that road is within 5 km. `road`: explain.Road."""
    cols = road.chain.get((route, direction))
    if cols is None or lat is None:
        return None
    d = metres(lat, lon, road.lat[cols], road.lon[cols])
    k = int(np.argmin(d))
    if d[k] > LOCATE_M:
        return None
    x = -road.s[cols] / KM_PER_MILE
    near = [j for j in (k - 1, k + 1) if 0 <= j < len(cols) and abs(x[j] - x[k]) <= MAX_GAP_MI]
    if near:
        j = min(near, key=lambda i: d[i])
        gap = float(metres(road.lat[cols[k]], road.lon[cols[k]], road.lat[cols[j]], road.lon[cols[j]]))
        if gap > 0:                                   # the foot of the point on the line from station k to station j
            f = min(max((d[k] ** 2 - d[j] ** 2 + gap ** 2) / (2 * gap ** 2), 0.0), 1.0)
            return float(x[k] + f * (x[j] - x[k]))
    return float(x[k])


def stretch(road, route, direction, x):
    """(station columns, miles upstream of x) of the stretch, ordered from downstream to upstream."""
    cols = road.chain[(route, direction)][::-1]
    u = -road.s[cols] / KM_PER_MILE - x
    keep = (u >= -DOWN_MI) & (u <= UP_MI)
    return cols[keep], u[keep]


def segments(u):
    """Miles covered by each of the stations at `u` (miles upstream of the collision, ascending)."""
    half = np.diff(u) / 2
    return (np.minimum(np.concatenate([[u[0] + DOWN_MI], half]), CAP_MI) +
            np.minimum(np.concatenate([half, [UP_MI - u[-1]]]), CAP_MI))


def delay(speed, flow, usual, obs, u, shared=None):
    """Delay of every step on one stretch. speed, flow, usual speed, % observed: arrays [steps, stations of the
    stretch]; u: miles upstream of the collision, ascending; shared: how many collisions hold each station-step
    (None: one). Returns a dict of arrays [steps]: vh (the whole stretch), split_vh (the equal share), miles
    covered, stations used, collisions sharing (the largest number at a station used), ok (has the sensors at
    that step)."""
    n = len(speed)
    out = {"vh": np.full(n, np.nan), "split_vh": np.full(n, np.nan), "miles": np.zeros(n),
           "stations": np.zeros(n, int), "sharing": np.ones(n, int), "ok": np.zeros(n, bool)}
    if not len(u):
        return out
    meas = (obs >= OBS_MIN) & np.isfinite(speed) & np.isfinite(flow)
    with np.errstate(invalid="ignore", divide="ignore"):
        q = flow * np.maximum(0.0, 1.0 / np.maximum(speed, V_MIN) - 1.0 / usual)
    q[~(meas & np.isfinite(usual) & (usual > 0))] = 0.0          # no usual speed: the station covers, and adds 0
    k = np.ones(q.shape) if shared is None else np.maximum(shared, 1)
    before = seg = None
    for t in range(n):
        m = meas[t]
        if not m.any():
            continue
        if before is None or (m != before).any():
            before, seg = m, segments(u[m])
        out["miles"][t], out["stations"][t] = seg.sum(), m.sum()
        if seg.sum() >= MIN_COVER * (DOWN_MI + UP_MI) and (u[m] <= SCENE_UP_MI).any():
            out["ok"][t] = True
            out["vh"][t] = float((q[t, m] * seg).sum())
            out["split_vh"][t] = float((q[t, m] * seg / k[t, m]).sum())
            out["sharing"][t] = int(k[t, m].max())
    return out


def queue(speed, usual, obs, u):
    """Whether there is a queue at the scene at every step: 1 yes, 0 no, NaN not known (no station between 0.5
    mile downstream and 2 miles upstream measures and has a usual speed). Arrays [steps, stations of the
    stretch]; u: miles upstream of the collision."""
    scene = u <= QUEUE_UP_MI
    with np.errstate(invalid="ignore"):
        known = (obs[:, scene] >= OBS_MIN) & np.isfinite(speed[:, scene]) & (usual[:, scene] > 0)
        slow = known & (speed[:, scene] <= SLOW * usual[:, scene])
    return np.where(known.any(1), slow.any(1).astype(float), np.nan)


def road_state(q):
    """The state of the road now from `q`, the queue of every step from the one that holds the logged minute to
    the newest (see `queue`). None when none of the last three steps is known; else a dict with
      state       "still slow", "flowing again" or "no queue"
      first, last the first and the last step with a queue (numbers into q), for the two first states."""
    known = np.isfinite(q)
    if not known[-CLEAR_STEPS:].any():
        return None
    at = np.maximum.accumulate(np.where(known, np.arange(len(q)), -1))      # the last known step at or before each
    f = np.where(at >= 0, q[np.maximum(at, 0)], 0.0) > 0
    if not f[:QUEUE_FIRST_STEPS].any():
        return {"state": NO_QUEUE}
    steps = np.nonzero(f)[0]
    first, last = int(steps[0]), int(steps[-1])
    return {"state": STILL_SLOW if last >= len(q) - CLEAR_STEPS else FLOWING, "first": first, "last": last}


def merge(items):
    """Log entries of one collision: in time order on each road, an entry within 2 miles and 30 minutes of an
    earlier kept entry is merged into it. items: dicts with id, route, direction, x, step, minute. Sets
    `merged_into` (the kept entry's id, or None) on each."""
    kept = {}
    for it in sorted(items, key=lambda i: i["minute"]):
        it["merged_into"] = None
        if it.get("x") is None:
            continue
        road = kept.setdefault((it["route"], it["direction"]), [])
        hit = [k for k in road if it["minute"] - k["minute"] <= MERGE_MIN and abs(it["x"] - k["x"]) <= MERGE_MI]
        if hit:
            it["merged_into"] = min(hit, key=lambda k: abs(it["x"] - k["x"]))["id"]
        else:
            road.append(it)


def _at(z, first, lo, hi):
    """The newest step in lo..hi (global steps) that has the sensors, out of the series z that starts at step
    `first`: (step, values) or (None, None)."""
    for g in range(min(hi, first + len(z["ok"]) - 1), max(lo, first) - 1, -1):
        if z["ok"][g - first]:
            return g, {"delay_vh": round(float(z["vh"][g - first]), 2),
                       "delay_split_vh": round(float(z["split_vh"][g - first]), 2),
                       "stations_used": int(z["stations"][g - first]),
                       "covered_miles": round(float(z["miles"][g - first]), 2),
                       "sharing": int(z["sharing"][g - first])}
    return None, None


def measure(road, speed, flow, usual, obs, g0, newest, incidents):
    """Delay now, and the delay known 10 minutes after the log, for logged collisions.

    speed, flow, usual speed, % observed: arrays [steps, all stations] that start at global step g0; newest: the
    newest known global step. incidents: dicts with id, logged ('YYYY-MM-DD HH:MM'), route, direction (None: no
    position), lat, lon. Returns {id: result}; a result holds
      x, merged_into
      now        None, or delay_vh (the whole stretch), delay_split_vh (the equal share), stations_used,
                 covered_miles, sharing, step
      status     why `now` is None: no working sensor / waiting for data / older than 3 hours / no direction ...
      since_log  vehicle-hours (whole stretch) summed over the known steps from the logged minute on, at most 3 hours
      decision   the same values as `now` at the step that holds the logged minute (the newest step known 10
                 minutes after the log; one of the two before it when that one has no sensors), or None
      road       the state of the road now (`road_state`, with `first` and `last` as global steps), or None:
                 only while the collision is at most 3 hours old."""
    T = len(speed)
    items = []
    for r in incidents:
        t = parse_time(r["logged"])
        it = {"id": r["id"], "route": r["route"], "direction": r.get("direction"), "step": step_of(t),
              "minute": (t - EPOCH).total_seconds() / 60,
              "x": position(road, r["route"], r["direction"], r["lat"], r["lon"]) if r.get("direction") else None}
        if it["x"] is not None:
            it["cols"], it["u"] = stretch(road, it["route"], it["direction"], it["x"])
        items.append(it)
    merge(items)
    cover = np.zeros((T, speed.shape[1]), np.uint8)       # collisions that hold each station-step
    for it in items:
        if it["x"] is not None and it["merged_into"] is None and len(it["cols"]):
            a, b = max(it["step"] - g0, 0), min(it["step"] - g0 + OPEN_STEPS, T)
            if b > a:
                cover[a:b, it["cols"]] += 1
    out = {}
    for it in items:
        res = {"x": it["x"], "merged_into": it["merged_into"], "now": None, "since_log": None, "decision": None,
               "road": None}
        out[it["id"]] = res
        i0 = it["step"]
        if it["x"] is None:
            res["status"] = NO_ROAD
            continue
        if newest < i0 - 1:
            res["status"] = WAITING
            continue
        first = max(i0 - LOOK_BACK, g0)
        last = min(i0 + OPEN_STEPS - 1, newest, g0 + T - 1)
        c = it["cols"]
        if last < first or not len(c):
            res["status"] = NO_SENSOR
            continue
        a, b = first - g0, last + 1 - g0
        z = delay(speed[a:b, c], flow[a:b, c], usual[a:b, c], obs[a:b, c], it["u"], cover[a:b, c])
        step, res["decision"] = _at(z, first, i0 - LOOK_BACK, i0)
        if res["decision"]:
            res["decision"]["step"] = step
        if newest > i0 + OPEN_STEPS - 1:
            res["status"] = CLOSED
        else:
            step, res["now"] = _at(z, first, max(newest - LOOK_BACK, i0 - 1), newest)
            if res["now"]:
                res["now"]["step"] = step
            else:
                res["status"] = NO_SENSOR
            if i0 >= first:
                k = i0 - g0
                res["road"] = road_state(queue(speed[k:b, c], usual[k:b, c], obs[k:b, c], it["u"]))
                for key in ("first", "last"):
                    if res["road"] and key in res["road"]:
                        res["road"][key] += i0
        if i0 >= first and z["ok"][i0 - first:].any():
            res["since_log"] = round(float(np.nansum(z["vh"][i0 - first:])), 1)
    return out
