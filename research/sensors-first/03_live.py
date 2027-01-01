"""2026 live check, description only (plan.md section 9). Reads the data folder of the product; runs nothing of it.

  python 03_live.py     -> work/live.json
"""
import datetime as dt
import glob
import json
import os

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.stats import beta

from lib import OUT, R_EARTH, read_json, write_json, xyz

RW = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")).replace(os.sep, "/")
DATA = RW + "/data"
T0 = dt.datetime(2026, 12, 1)
GAP_MIN, MAX_MIN, MILES = 15, 60, 2.0            # the product's build_events (detect.py)
G = 5.0


def mins(s):
    return (dt.datetime.strptime(s, "%Y-%m-%d %H:%M") - T0).total_seconds() / 60.0


def jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def build_events(alarms, tier_order):
    """The product's event rule (detect.build_events), re-implemented."""
    rank = {n: i for i, n in enumerate(tier_order)}
    rows = sorted((a for a in alarms if a["level"] in rank), key=lambda a: (a["alarm_time"], rank[a["level"]], a["station"]))
    open_ev, out = {}, []
    for a in rows:
        t = mins(a["alarm_time"])
        key = (a["route"], a["direction"])
        ev = None
        for e in open_ev.get(key, []):
            if t - e["_last"] <= GAP_MIN and t - e["_first"] <= MAX_MIN and min(abs(a["abs_pm"] - pm) for pm in e["_pm"]) <= MILES:
                ev = e
                break
        if ev is None:
            ev = {"_first": t, "_last": t, "_pm": [], "_lead": None}
            open_ev.setdefault(key, []).append(ev)
            out.append(ev)
        ev["_last"] = t
        ev["_pm"].append(a["abs_pm"])
        if ev["_lead"] is None or rank[a["level"]] < rank[ev["_lead"]["level"]]:
            ev["_lead"] = a
    return [{"time": e["_lead"]["alarm_time"], "a": mins(e["_lead"]["alarm_time"]), "level": e["_lead"]["level"],
             "station": e["_lead"]["station"], "route": e["_lead"]["route"], "direction": e["_lead"]["direction"],
             "lat": e["_lead"]["lat"], "lon": e["_lead"]["lon"]} for e in out]


class Log26:
    def __init__(self, inc):
        inc = [r for r in inc if r.get("logged") and r.get("lat") is not None]
        self.t = np.array([mins(r["logged"]) for r in inc])
        self.route = np.array([r["route"] if r.get("route") is not None else -1 for r in inc])
        self.dir = np.array([r.get("direction") or "" for r in inc])
        self.col = np.array([bool(r.get("collision")) for r in inc])
        self.type = [r["type"] for r in inc]
        self.tree = cKDTree(xyz([r["lat"] for r in inc], [r["lon"] for r in inc]))
        self.first, self.last = self.t.min(), self.t.max()

    def near(self, lat, lon, radius):
        chord = 2 * R_EARTH * np.sin(radius / (2 * R_EARTH))
        return [np.array(x, np.int64) for x in self.tree.query_ball_point(xyz(lat, lon), chord)]

    def judge(self, lat, lon, a, route, direction):
        """Per point: silent, and the lead (minutes) of the first entry after a + G under each rule (NaN = none)."""
        n3, n8 = self.near(lat, lon, 3000.0), self.near(lat, lon, 800.0)
        k = len(a)
        sil = np.zeros(k, bool)
        out = {nm: np.full(k, np.nan) for nm in ("main", "main_col", "anyroad", "wide", "wide_col")}
        for i in range(k):
            j3, j8 = n3[i], n8[i]
            t3 = self.t[j3]
            sil[i] = not ((t3 >= a[i] - 90.0) & (t3 <= a[i] + G)).any()
            for nm, jj, m in (
                    ("main", j8, (self.route[j8] == route[i]) & ((self.dir[j8] == "") | (self.dir[j8] == direction[i]))),
                    ("anyroad", j8, np.ones(len(j8), bool)),
                    ("wide", j3, self.route[j3] == route[i])):
                tt = self.t[jj]
                ok = m & (tt > a[i] + G) & (tt <= a[i] + 120.0)
                if ok.any():
                    out[nm][i] = tt[ok].min() - a[i]
                if nm in ("main", "wide"):
                    okc = ok & self.col[jj]
                    if okc.any():
                        out[nm + "_col"][i] = tt[okc].min() - a[i]
        return sil, out


def cp(k, n):
    """Exact binomial 95% interval (events counted as independent: too narrow)."""
    if n == 0:
        return [float("nan")] * 3
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return [k / n, lo, hi]


def summarise(sil, lead, settle_ok):
    o = {}
    m = sil & settle_ok
    o["silent_settled"] = int(m.sum())
    for nm, x in lead.items():
        for H in (60, 90):
            f = np.isfinite(x[m]) & (x[m] <= H)
            o[f"{nm}_{H}"] = {"followed": int(f.sum()), "share": cp(int(f.sum()), int(m.sum()))}
    x = lead["main"][m]
    x = x[np.isfinite(x) & (x <= 90)]
    o["lead_main_90"] = {"n": int(len(x)), "q": [float(v) for v in np.percentile(x, [25, 50, 75])] if len(x) else None}
    x = lead["wide"][m]
    x = x[np.isfinite(x) & (x <= 90)]
    o["lead_wide_90"] = {"n": int(len(x)), "q": [float(v) for v in np.percentile(x, [25, 50, 75])] if len(x) else None}
    return o


def main():
    man = read_json(RW + "/model/manifest.json")
    tiers = [t["name"] for t in man["tiers"]]
    alarms = jsonl(DATA + "/alarms.jsonl")
    log = Log26(jsonl(DATA + "/incidents.jsonl"))
    ev = build_events(alarms, tiers)
    a = np.array([e["a"] for e in ev])
    lat, lon = np.array([e["lat"] for e in ev], float), np.array([e["lon"] for e in ev], float)
    route = np.array([e["route"] for e in ev])
    direc = np.array([e["direction"] for e in ev])
    level = np.array([e["level"] for e in ev])
    ok = np.isfinite(lat)
    sil, lead = log.judge(lat[ok], lon[ok], a[ok], route[ok], direc[ok])
    a, route, direc, level, lat, lon = a[ok], route[ok], direc[ok], level[ok], lat[ok], lon[ok]
    settle = a + 90.0 <= log.last
    hours = (a.max() - a.min()) / 60.0
    out = {"alarms_from": min(x["alarm_time"] for x in alarms), "alarms_to": max(x["alarm_time"] for x in alarms),
           "hours_of_alarms": hours, "log_from_min": float(log.first), "station_alarms": len(alarms),
           "entries_in_log": int(len(log.t)), "entries_with_route": int((log.route >= 0).sum()),
           "entries_with_direction": int((log.dir != "").sum()), "tiers": {}}
    strong = np.isin(level, tiers[:2])
    for nm, m in (("strong (confirmed or month)", strong), ("week", level == "week"), ("day", level == "day")):
        o = {"events": int(m.sum()), "events_per_day": float(m.sum() / hours * 24), "silent": int((m & sil).sum()),
             "silent_per_day": float((m & sil).sum() / hours * 24), "silent_share": cp(int((m & sil).sum()), int(m.sum()))}
        o.update(summarise(sil[m], {k: v[m] for k, v in lead.items()}, settle[m]))
        out["tiers"][nm] = o
    # ---- control: other stations at the same minutes (no alarm in the hour before, log silent)
    S = pd.read_csv(RW + "/model/stations.csv")
    S = S[S.lat.notna()].reset_index(drop=True)
    col = {int(i): k for k, i in enumerate(S.id.values)}
    al_t = {}
    for x in alarms:
        al_t.setdefault(x["station"], []).append(mins(x["alarm_time"]))
    scored = {}
    for f in glob.glob(DATA + "/state/score_*.npy"):
        day = dt.datetime.strptime(os.path.basename(f)[6:14], "%Y%m%d")
        scored[(day - T0).days] = np.isfinite(np.load(f))
    ids_all = pd.read_csv(RW + "/model/stations.csv").id.values
    pos_all = {int(i): k for k, i in enumerate(ids_all)}
    rng = np.random.default_rng(5)
    tot = {k: [0, 0] for k in ("main_60", "main_col_60", "wide_60", "wide_90", "wide_col_60")}
    per_event = {k: [] for k in tot}
    times = a[strong & sil & settle]
    for t in times:
        g = int(t // 5) - 1                                  # step whose value was known at t
        d, st = divmod(g, 288)
        sc = scored.get(d)
        cand = [k for k, i in enumerate(S.id.values)
                if (sc is None or sc[st, pos_all[int(i)]]) and not any(t - 60.0 <= u <= t for u in al_t.get(int(i), ()))]
        cand = rng.choice(cand, min(1500, len(cand)), replace=False)
        s2, l2 = log.judge(S.lat.values[cand], S.lon.values[cand], np.full(len(cand), t), S.fwy.values[cand], S["dir"].values[cand])
        n = int(s2.sum())
        for k in tot:
            nm, H = k.rsplit("_", 1)
            f = int((np.isfinite(l2[nm][s2]) & (l2[nm][s2] <= float(H))).sum())
            tot[k][0] += f
            tot[k][1] += n
            if n:
                per_event[k].append(f / n)
    out["control_other_stations"] = {k: {"moments": v[1], "followed": v[0], "share_pooled": v[0] / max(v[1], 1),
                                         "share_mean_over_alarm_times": float(np.mean(per_event[k])) if per_event[k] else None}
                                     for k, v in tot.items()}
    out["control_other_stations"]["alarm_times"] = int(len(times))
    # ---- the product's own stored tier, judged by the rules of this study
    E = read_json(DATA + "/events.json")
    us = [e for e in E["events"] if e.get("unexplained_strong") and e.get("lat") is not None]
    a2 = np.array([mins(e["time"]) for e in us])
    s2, l2 = log.judge([e["lat"] for e in us], [e["lon"] for e in us], a2, np.array([e["route"] for e in us]),
                       np.array([e["direction"] for e in us]))
    st2 = a2 + 90.0 <= log.last
    own = {"stored_summary": E["summary"]["unexplained_strong"], "built": E["built"], "events_in_file": len(us),
           "settled": int(st2.sum()), "silent_by_this_study": int((s2 & st2).sum()),
           "product_later_any": int(sum(bool(e["follow"] and e["follow"]["incident_later"]) for e, k in zip(us, st2) if k))}
    for nm in ("main", "main_col", "anyroad", "wide", "wide_col"):
        for H in (60, 90):
            f = np.isfinite(l2[nm][st2]) & (l2[nm][st2] <= H)
            own[f"all_{nm}_{H}"] = {"followed": int(f.sum()), "share": cp(int(f.sum()), int(st2.sum()))}
            m = s2 & st2
            f = np.isfinite(l2[nm][m]) & (l2[nm][m] <= H)
            own[f"silent_{nm}_{H}"] = {"followed": int(f.sum()), "share": cp(int(f.sum()), int(m.sum()))}
    rules = [e["follow"]["incident_later"] for e, k in zip(us, st2) if k and e["follow"] and e["follow"]["incident_later"]]
    own["product_later_by_rule"] = {r: sum(x["rule"] == r for x in rules) for r in ("near", "head")}
    own["product_later_km_median"] = float(np.median([x["km"] for x in rules])) if rules else None
    out["product_unexplained_strong"] = own
    # ---- feed delay: minutes from the end of the 5-minute interval to the file on disk (files fetched live)
    lag = []
    for p in glob.glob(DATA + "/live/D*_*.gz"):
        stamp = dt.datetime.strptime(os.path.basename(p)[4:18], "%Y%m%d%H%M%S")
        seen = dt.datetime.utcfromtimestamp(os.path.getmtime(p)) - dt.timedelta(hours=8)      # Pacific standard time
        lag.append((seen - stamp).total_seconds() / 60.0 - 5.0)
    lag = np.array(lag)
    live = lag[(lag >= 0) & (lag < 30)]
    out["feed_delay_min"] = {"files": int(len(lag)), "fetched_live": int(len(live)),
                             "q10_50_90": [float(v) for v in np.percentile(live, [10, 50, 90])]}
    # ---- minutes from the logged minute of an entry to the moment the product first saw it
    d = np.array([mins(r["first_seen"]) - mins(r["logged"]) for r in jsonl(DATA + "/incidents.jsonl")
                  if r.get("logged") and r.get("first_seen")])
    x = d[(d >= 0) & (d <= 60)]                              # without the backlog read at start-up
    out["log_seen_after_min"] = {"entries": int(len(x)), "q10_50_90": [float(v) for v in np.percentile(x, [10, 50, 90])]}
    write_json(os.path.join(OUT, "live.json"), out)
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
