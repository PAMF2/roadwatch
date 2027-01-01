"""The detector: reads the collected 5-minute files, scores every station with enough history, writes alarms.

One cycle (`Detector.update`):
 1. read the live files not read yet into day arrays [288 steps, stations] in `data/state/`;
 2. score the new steps, district by district (a station is scored when it measures now and on at least 9 of
    the 12 steps before); scores are kept in `data/state/score_YYYYMMDD.npy`;
 3. apply the tiers of the model manifest (strictest first: confirmed, month, week, day) and append the start of
    every alarm run to `data/alarms.jsonl`.
Idempotent: a file is read once, a step is scored once, an alarm (station, time, level) is written once; running
the cycle again with nothing new changes nothing. When the model file in `model/` changes, the alarms of the old
model are set aside (`alarms_<old model>.jsonl`) and the last day is scored again with the new one.

`build_events` merges alarms of neighbouring stations (same route and direction, within 2 miles, no more than
15 minutes apart) into one event with a place.

  python -m roadwatch.detect            one cycle
"""
import datetime as dt
import glob
import gzip
import io
import os
import shutil
import sys
import time

import numpy as np
import pandas as pd

from . import features, features_xt, profile
from .common import (DAY, DISTRICTS, HIST, OBS_MIN, QUIET, append_jsonl, date_of, fmt, iter_jsonl, live_dir, log,
                     parse_time, path, read_json, read_jsonl, save_npy, state_dir, step_of, time_of, write_json)
from .model import Model, lookback, tier_alarms

KINDS = {"speed": np.float32, "flow": np.float32, "occ": np.float32, "obs": np.uint8, "score": np.float32}
EVENT_GAP_MIN = 15           # alarms further apart in time start a new event
EVENT_MAX_MIN = 60           # an event never grows longer than this
EVENT_MILES = 2.0            # neighbouring = same route and direction, postmiles this close
# Alarms kept in memory as (station, time, level), counted back from the day of the newest one. Two uses: an
# alarm is written once (steps are scored again at most one day back), and the chance reference of explain.py
# asks whether the station of an event of the last 24 hours had an alarm up to explain.CHANCE_DAYS = 21 days
# before. 23 days cover both; older alarms stay in alarms.jsonl and are not loaded.
SEEN_DAYS = 23
OUTAGE_STEPS = 3                     # a district is in outage when none of its stations measures on this many steps


def alarms_path():
    return path("alarms.jsonl")


def parse_live_file(p):
    """One collected 5-minute file -> (time stamp of the interval start, DataFrame id, flow, occ, speed, obs).
    Layout observed on 2026-12-30: first line `MM/DD/YYYY HH:MM:SS` (Pacific), then one line per station:
    station, flow (vehicles per 5 min), occupancy (0-1), speed (mph), six other fields, % observed.
    Returns (None, None) when the first line is not a time stamp."""
    with gzip.open(p, "rt", encoding="utf-8", errors="replace") as f:
        txt = f.read()
    head, _, body = txt.partition("\n")
    try:
        ts = dt.datetime.strptime(head.strip(), "%m/%d/%Y %H:%M:%S")
    except ValueError:
        return None, None
    d = pd.read_csv(io.StringIO(body), header=None, usecols=[0, 1, 2, 3, 10],
                    names=["id", "flow", "occ", "speed", "obs"])
    return ts, d


class Detector:
    def __init__(self, model=None, archive=None, download=True, edges=False, tracker=True):
        self.M = model or Model()
        budget = self.M.manifest.get("budget_share") or {}
        self.shares = budget.get("levels", {}) if tracker and budget.get("enabled") else {}
        self._tracked = {}
        self.S = self.M.stations
        self.n = len(self.S)
        self.col = pd.Index(self.S.id.values)
        self.archive = archive or profile.Archive()
        self.download, self.edges = download, edges
        self._days, self._dirty, self._usual = {}, set(), {}
        os.makedirs(state_dir(), exist_ok=True)
        self.state_path = os.path.join(state_dir(), "state.json")
        self._model_changed()
        self.seen, self._seen_day = set(), ""
        self._remember((a["station"], a["time"], a["level"]) for a in iter_jsonl(alarms_path()))

    def _remember(self, stamps):
        """Add alarms (station, time, level) to `seen`, and forget those more than SEEN_DAYS older than the
        newest one, so that the set does not grow with the length of alarms.jsonl."""
        for station, t, level in stamps:
            self.seen.add((station, sys.intern(t), sys.intern(level)))
            if t[:10] > self._seen_day:                    # a later day than any so far
                self._seen_day = t[:10]
                limit = fmt(parse_time(t[:10] + " 00:00") - dt.timedelta(days=SEEN_DAYS))
                self.seen = {x for x in self.seen if x[1] >= limit}

    def _model_changed(self):
        """Another model than the one that wrote the state: set its alarms aside, forget its scores."""
        state = read_json(self.state_path)
        sha = self.M.manifest["sha256"]
        if not state or state.get("model", sha) == sha:
            return
        old = state.get("model_name", "old")
        if os.path.exists(alarms_path()):       # appended: the same model may have been set aside here before
            with open(alarms_path(), "rb") as src, open(path(f"alarms_{old}.jsonl"), "ab") as dst:
                shutil.copyfileobj(src, dst)
            os.remove(alarms_path())
        for p in glob.glob(os.path.join(state_dir(), "score_*.npy")):
            os.remove(p)
        # the budget tracker's score histograms belong to one model's score scale: set the old model's aside
        # and bring back those of the model that takes over, if it ran here before
        for p in glob.glob(path("drift", "scores_*.npy")):
            os.replace(p, path("drift", old, os.path.basename(p)))
        for p in glob.glob(path("drift", self.M.name, "scores_*.npy")):
            os.replace(p, path("drift", os.path.basename(p)))
        state.update({"last_scored": {}, "model": sha, "model_name": self.M.name})
        write_json(self.state_path, state)
        log(f"model changed from {old} to {self.M.name}: old alarms set aside, the last day is scored again")

    # ---------------------------------------------------------------- day arrays (kept in memory, saved when changed)
    def _day_path(self, kind, day):
        return os.path.join(state_dir(), f"{kind}_{date_of(day):%Y%m%d}.npy")

    def day(self, kind, day):
        key = (kind, day)
        if key not in self._days:
            p = self._day_path(kind, day)
            if os.path.exists(p):
                a = np.load(p)
            elif kind == "obs":
                a = np.zeros((DAY, self.n), np.uint8)
            else:
                a = np.full((DAY, self.n), np.nan, np.float32)
            self._days[key] = a
        return self._days[key]

    def stored_day(self, kind, day):
        """The day's array when it is in memory or on disk, else None. A day read from disk is not kept in
        memory: for looks weeks back."""
        if (kind, day) in self._days:
            return self._days[kind, day]
        p = self._day_path(kind, day)
        return np.load(p) if os.path.exists(p) else None

    def rows(self, kind, g0, g1):
        """Rows of global steps g0..g1-1 as one array [g1-g0, stations]."""
        d0, d1 = g0 // DAY, (g1 - 1) // DAY
        a = np.concatenate([self.day(kind, d) for d in range(d0, d1 + 1)], 0)
        return a[g0 - d0 * DAY:g1 - d0 * DAY]

    def _flush(self, newest_day):
        for kind, day in sorted(self._dirty):
            save_npy(self._day_path(kind, day), self._days[kind, day])
        self._dirty.clear()
        for key in [k for k in self._days if k[1] < newest_day - 1]:
            del self._days[key]

    def usual(self, day):
        """Usual profile of a day; None when it cannot be built yet (the archive did not answer)."""
        if day not in self._usual:
            u = profile.ensure(day, self.S, self.archive, self.download, self.edges)
            if u is None:
                return None
            if self.M.kind == "xt127":                   # the research booster reads its own usual values too
                u = {**u, **features_xt.ensure_usual(day, self.S, self.archive, self.download)}
            self._usual = {d: v for d, v in self._usual.items() if d >= day - 1}
            self._usual[day] = u
        return self._usual[day]

    def _day_parts(self, g0, g1):
        """(day, first row, last row + 1, True if any station has data there) for the days of steps g0..g1-1."""
        out = []
        for d in range(g0 // DAY, (g1 - 1) // DAY + 1):
            lo, hi = max(g0, d * DAY) - d * DAY, min(g1, (d + 1) * DAY) - d * DAY
            out.append((d, lo, hi, bool(self.day("obs", d)[lo:hi].any())))
        return out

    def profiles_ready(self, g0, g1):
        return all(self.usual(d) is not None for d, _, _, data in self._day_parts(g0, g1) if data)

    def usual_rows(self, key, g0, g1):
        """Usual values for steps g0..g1-1. Rows of a day without any data stay NaN and need no profile: every
        input that reads the profile also reads a measured value of the same step."""
        return np.concatenate([self.usual(d)[key][lo:hi] if data else np.full((hi - lo, self.n), np.nan, np.float32)
                               for d, lo, hi, data in self._day_parts(g0, g1)], 0)

    def measuring(self, newest, files):
        """Per district, how many of its stations measure (% observed >= 50) at its newest step:
        {district: {"step", "stations", "measuring", "share", "outage"}}. newest: {district: global step};
        files: the names of the live files read (D04_YYYYMMDDHHMMSS.gz). `outage`: none of them measures at the
        three latest steps that have a file. A step whose file never came says nothing, and a single step at 0
        happens without an outage (districts 6 and 8 had 20 to 30 minutes of it on days they measured). A feed
        that still publishes files while no loop reports shows here as an outage."""
        dist, out = self.S.district.values, {}
        for d, g in newest.items():
            own = dist == int(d)
            count = lambda h: int((self.rows("obs", h, h + 1)[0, own] >= OBS_MIN).sum())
            had = sorted({_file_step(f) for f in files if f.startswith(f"D{int(d):02d}_")} - {-1})
            last = [h for h in had if h <= g][-OUTAGE_STEPS:]
            k, n = count(g), int(own.sum())
            out[str(d)] = {"step": fmt(time_of(g)), "stations": n, "measuring": k, "share": round(k / n, 3) if n else None,
                           "outage": bool(n) and len(last) == OUTAGE_STEPS and not any(count(h) for h in last)}
        return out

    def tracked(self, day):
        """Thresholds of the day from the budget tracker (drift.py): {"thresholds": {level: value}, "days": [...]},
        or None when the tracker is off or has fewer than 4 days of history (the fixed thresholds stay)."""
        if not self.shares:
            return None
        if day not in self._tracked:
            from . import drift
            self._tracked = {day: drift.thresholds(day, self.shares)}
        return self._tracked[day]

    def tier_scores(self, tier, Sc, a, b):
        """Scores for steps a..b-1 moved so that the tier's fixed threshold stands for the day's tracked one."""
        shift = np.zeros(b - a, np.float32)
        for d in range(a // DAY, (b - 1) // DAY + 1):
            t = self.tracked(d)
            if t and tier["name"] in t["thresholds"]:
                lo, hi = max(a, d * DAY) - a, min(b, (d + 1) * DAY) - a
                shift[lo:hi] = t["thresholds"][tier["name"]] - tier["min_score"]
        return Sc - shift[:, None] if shift.any() else Sc

    def alarm_lines(self, dist, own, first, newest):
        """The alarms of every tier for the stations `own` on the scored steps first..newest."""
        S = self.S
        back = QUIET + max([6] + [lookback(t) for t in self.M.tiers])
        up1, dn1 = S.up1.values, S.dn1.values
        a, b = first - back, newest + 1
        Sc = self.rows("score", a, b)
        obs_all = self.rows("obs", a, b)
        V = np.where(obs_all >= OBS_MIN, self.rows("speed", a, b), np.nan)      # NaN where not measuring
        O = np.where(obs_all >= OBS_MIN, self.rows("occ", a, b), np.nan)
        U = self.usual_rows("speed", a, b)
        speed, occ, obs = V[:, own], O[:, own], obs_all[:, own]
        flow, usual = self.rows("flow", a, b)[:, own], U[:, own]
        lines = []
        for tier in self.M.tiers:
            on = tier_alarms(tier, self.tier_scores(tier, Sc, a, b), own, up1[own], dn1[own], V, U, O)[back:]
            for r, c in zip(*np.nonzero(on)):
                j, i = own[c], back + r
                t = time_of(first + r)
                lines.append({
                    "station": int(S.id.values[j]), "district": int(dist), "time": fmt(t),
                    "alarm_time": fmt(t + dt.timedelta(minutes=5)), "level": tier["name"],
                    "score": round(float(Sc[i, j]), 4), "speed_mph": _num(speed[i, c], 1),
                    "usual_speed_mph": _num(usual[i, c], 1), "occupancy": _num(occ[i, c], 4),
                    "flow_5min": _num(flow[i, c], 0), "observed_pct": int(obs[i, c]),
                    "route": int(S.fwy.values[j]), "direction": S["dir"].values[j],
                    "abs_pm": float(S.abs_pm.values[j]), "lat": _num(S.lat.values[j], 6),
                    "lon": _num(S.lon.values[j], 6), "name": S["name"].values[j], "model": self.M.name})
        return lines

    # ---------------------------------------------------------------- one cycle
    def update(self):
        lock = os.path.join(state_dir(), "update.lock")
        if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 900:
            log("another detector cycle is running; nothing done")
            return {"files": 0, "alarms": 0}
        with open(lock, "w") as f:
            f.write(str(os.getpid()))
        try:
            return self._update()
        finally:
            os.remove(lock)

    def _update(self):
        t0 = time.time()
        S, n = self.S, self.n
        state = read_json(self.state_path, {"ingested": [], "last_scored": {}, "newest": {}})
        done = set(state["ingested"])

        # ---- 1. read the files not read yet
        names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(live_dir(), "D*_*.gz")))
        horizon = max(state["newest"].values(), default=0) - 2 * DAY     # older files are never looked at again
        new = [f for f in names if f not in done and _file_step(f) >= horizon]
        for f in new:
            try:
                ts, d = parse_live_file(os.path.join(live_dir(), f))
            except (OSError, EOFError):
                continue                                 # still being written; next cycle
            done.add(f)
            if ts is None:
                continue
            g = step_of(ts)
            j = self.col.get_indexer(d.id.values)
            ok = (j >= 0) & d.speed.notna().values & (d.speed.values > 0)
            day, s = divmod(g, DAY)
            for k in ("speed", "flow", "occ"):
                self.day(k, day)[s, j[ok]] = d[k].values[ok]
            self.day("obs", day)[s, j[ok]] = np.clip(np.nan_to_num(d.obs.values[ok]), 0, 100).astype(np.uint8)
            self._dirty |= {(k, day) for k in ("speed", "flow", "occ", "obs")}
            dist = str(int(f[1:3]))
            state["newest"][dist] = max(state["newest"].get(dist, -1), g)

        # ---- 2. score the new steps, district by district
        todo = []
        for dist in DISTRICTS:
            newest = state["newest"].get(str(dist), -1)
            last = state["last_scored"].get(str(dist), -1)
            if newest <= last:
                continue
            first = max(last + 1, newest - DAY)          # never look back more than a day in one go
            g0, g1 = first - HIST, newest + 1
            if not self.profiles_ready(g0, g1):
                log(f"district {dist}: no usual profile yet; its steps wait")
                continue
            own = np.nonzero(S.district.values == dist)[0]
            z = score_block(self.M, own, lambda k: self.rows(k, g0, g1), lambda k: self.usual_rows(k, g0, g1), g0)
            for day in range(first // DAY, newest // DAY + 1):
                lo, hi = max(first, day * DAY), min(newest, day * DAY + DAY - 1)
                part = z[lo - first:hi - first + 1]
                if np.isfinite(part).any():
                    self.day("score", day)[lo - day * DAY:hi - day * DAY + 1, own] = part
                    self._dirty.add(("score", day))
            todo.append((dist, own, first, newest))

        # ---- 3. tiers: alarms are the starts of runs
        lines = []
        for dist, own, first, newest in todo:
            lines += self.alarm_lines(dist, own, first, newest)
            state["last_scored"][str(dist)] = int(newest)

        # ---- 4. save arrays, append alarms once, then remember what was done
        newest_all = max(state["newest"].values(), default=-1)
        self._flush(newest_all // DAY)
        fresh = [x for x in lines if (x["station"], x["time"], x["level"]) not in self.seen]
        if fresh:
            append_jsonl(alarms_path(), fresh)
            self._remember((x["station"], x["time"], x["level"]) for x in fresh)
        state["ingested"] = sorted(f for f in done if _file_step(f) >= newest_all - 2 * DAY)
        state["model"], state["model_name"] = self.M.manifest["sha256"], self.M.name
        write_json(self.state_path, state)
        out = {"files": len(new), "alarms": len(fresh), "by_level": {},
               "newest": fmt(time_of(newest_all)) if newest_all >= 0 else None,
               "measuring": self.measuring(state["newest"], state["ingested"]),
               "seconds": round(time.time() - t0, 1)}
        for x in fresh:
            out["by_level"][x["level"]] = out["by_level"].get(x["level"], 0) + 1
        return out


def score_block(M, own, rows, usual, g0, chunk=60000):
    """Scores for the stations `own` (rows of the station table). rows(kind) and usual(key) give arrays
    [steps, all stations] that start at global step g0; the first HIST steps are history only. Returns
    float32 [steps - HIST, len(own)], NaN where a station-step is not scored."""
    if M.kind == "xt127":
        return features_xt.score_block(M, own, rows, usual, g0, HIST)
    S = M.stations
    ext = features.block_columns(own, S)
    loc = np.full(len(S), -1, np.int64)
    loc[ext] = np.arange(len(ext))
    nb = {k: np.where(S[k].values[ext] >= 0, loc[np.maximum(S[k].values[ext], 0)], -1) for k in features.NEIGHBOURS}
    B = features.Block(*(rows(k)[:, ext] for k in ("speed", "flow", "occ", "obs")),
                       {k: usual(k)[:, ext] for k in profile.KEYS}, S.lanes.values[ext], S.abs_pm.values[ext], nb, g0)
    tt, jj = np.nonzero(B.scorable[HIST:][:, loc[own]])
    z = np.full((B.scorable.shape[0] - HIST, len(own)), np.nan, np.float32)
    for a in range(0, len(tt), chunk):                    # in pieces, to keep the memory small on a long backfill
        t, j = tt[a:a + chunk], jj[a:a + chunk]
        z[t, j] = M.score(B, t + HIST, loc[own][j])
    return z


def _num(x, digits):
    x = float(x)
    return round(x, digits) if np.isfinite(x) else None


def _file_step(name):
    """Step of a live file from its name D04_YYYYMMDDHHMMSS.gz."""
    try:
        return step_of(dt.datetime.strptime(name[4:18], "%Y%m%d%H%M%S"))
    except ValueError:
        return -1


def status():
    """What the detector has done so far (for the page): newest step per district, steps behind."""
    state = read_json(os.path.join(state_dir(), "state.json"), {"newest": {}, "last_scored": {}})
    return {"newest": {d: fmt(time_of(g)) for d, g in state["newest"].items()},
            "scored": {d: fmt(time_of(g)) for d, g in state["last_scored"].items()}}


def scored_counts(day):
    """Number of stations scored at each of the 288 steps of a day, per district: {district: [288 ints]}."""
    p = os.path.join(state_dir(), f"score_{date_of(day):%Y%m%d}.npy")
    if not os.path.exists(p):
        return {}
    ok = np.isfinite(np.load(p))
    from .model import load_stations
    dist = load_stations().district.values
    return {str(d): ok[:, dist == d].sum(1).astype(int).tolist() for d in DISTRICTS}


# -------------------------------------------------------------------- events
def build_events(alarms, tier_order, only=None):
    """Merge alarms into events. An alarm joins an event of the same route and direction when it comes at most
    15 minutes after the event's latest alarm, at most 60 minutes after its first, and its station is within
    2 miles (postmile) of a station of the event. The event's level is the strictest level among its alarms
    (order given by `tier_order`); its time and place are those of the first alarm at that level.
    `only`: build events from the alarms of that single level."""
    rank = {name: i for i, name in enumerate(tier_order)}
    rows = [a for a in alarms if a["level"] in rank and (only is None or a["level"] == only)]
    rows.sort(key=lambda a: (a["alarm_time"], rank[a["level"]], a["station"]))
    open_ev, out = {}, []
    for a in rows:
        t = parse_time(a["alarm_time"])
        key = (a["route"], a["direction"])
        ev = None
        for e in open_ev.get(key, []):
            if ((t - e["_last"]).total_seconds() <= 60 * EVENT_GAP_MIN
                    and (t - e["_first"]).total_seconds() <= 60 * EVENT_MAX_MIN
                    and min(abs(a["abs_pm"] - pm) for pm in e["_pm"]) <= EVENT_MILES):
                ev = e
                break
        if ev is None:
            ev = {"_first": t, "_last": t, "_pm": [], "_lead": None, "stations": [], "levels": [],
                  "first_time": a["alarm_time"], "route": a["route"], "direction": a["direction"],
                  "district": a["district"], "score": a["score"]}
            open_ev.setdefault(key, []).append(ev)
            out.append(ev)
        ev["_last"] = t
        ev["_pm"].append(a["abs_pm"])
        ev["last_time"] = a["alarm_time"]
        ev["score"] = max(ev["score"], a["score"])
        if a["station"] not in ev["stations"]:
            ev["stations"].append(a["station"])
        if a["level"] not in ev["levels"]:
            ev["levels"].append(a["level"])
        if ev["_lead"] is None or rank[a["level"]] < rank[ev["_lead"]["level"]]:
            ev["_lead"] = a
    for e in out:
        a = e.pop("_lead")
        for k in ("_first", "_last", "_pm"):
            e.pop(k)
        e.update({"id": f"{a['alarm_time'].replace('-', '').replace(' ', 'T').replace(':', '')}-{a['station']}",
                  "time": a["alarm_time"], "level": a["level"], "station": a["station"], "lat": a["lat"],
                  "lon": a["lon"], "abs_pm": a["abs_pm"], "speed_mph": a["speed_mph"],
                  "usual_speed_mph": a["usual_speed_mph"], "place": place(a),
                  "levels": sorted(e["levels"], key=rank.get)})
    out.sort(key=lambda e: e["time"])
    return out


def place(a):
    """A short place for a station: route, direction, the station's name in the PeMS table, postmile."""
    name = " ".join(str(a.get("name") or "").split())
    return f"Route {a['route']} {a['direction']}" + (f", {name}" if name else "") + f" (postmile {a['abs_pm']:.1f})"


def main():
    print(Detector().update())


if __name__ == "__main__":
    main()
