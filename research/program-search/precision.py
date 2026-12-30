"""High-precision report of the frozen candidate (plan.md, addition of 20:5x UTC, point 3).

  python precision.py --freeze   thresholds and confirmation rule per target precision, on validation only
                                 -> precision_frozen.json, precision_val_curve.csv
  python precision.py --test     the frozen settings on the sealed days (needs runs/test/<frozen>_scores.npy,
                                 written by the one sealed run of evaluate.py) -> precision.json, precision.md

Alarm event = alarms (starts of runs) of neighbouring stations at most 15 minutes apart, merged (chains too).
True event = a recorded collision with coordinates within 3 km of a station of the event, and the event time from
30 minutes before to 60 minutes after the collision's recorded time."""
import json
import os
import sys

import evaluate as E

HERE = os.path.dirname(os.path.abspath(__file__))
TARGETS = (0.9, 0.8, 0.7, 0.5)
RULES = {"none": (1, 1), "2 consecutive steps": (2, 1), "2 stations": (1, 2), "2 steps and 2 stations": (2, 2)}
R_M, BEFORE, AFTER, GAP, MIN_EVENTS, BIG = 3000.0, 30.0, 60.0, 3, 20, 10_000_000.0


class Ctx:
    def __init__(self, span):
        np, pd, c26 = E.np, E.pd, E.c26
        from scipy.spatial import cKDTree
        self.span = span
        self.i0, self.i1 = c26.span_idx(span)
        self.days = (self.i1 - self.i0) // E.DAY
        S = E._S
        self.own_g, _ = E._ext()
        n = len(self.own_g)
        loc = np.full(len(S), -1, np.int64)
        loc[self.own_g] = np.arange(n)
        adj = [set() for _ in range(n)]
        for k in ("dn1", "dn2", "dn3", "up1", "up2", "up3"):
            j = S[k].values[self.own_g]
            for a, b in zip(range(n), loc[np.maximum(j, 0)]):
                if j[a] >= 0 and b >= 0:
                    adj[a].add(int(b))
                    adj[int(b)].add(a)
        self.adj = [sorted(x) for x in adj]
        C = pd.read_csv(os.path.join(c26.WORK, "crashes.csv"), keep_default_na=False)
        lat, lon = pd.to_numeric(C.lat, errors="coerce").values, pd.to_numeric(C.lon, errors="coerce").values
        tc = C.tmin.values.astype(np.float64)
        ok = np.isfinite(lat) & np.isfinite(lon) & (tc >= self.i0 * 5 - 120) & (tc < self.i1 * 5 + 120)
        self.cidx = np.nonzero(ok)[0]
        self.ctime = tc[ok]
        sx = c26.xyz(S.lat.values[self.own_g], S.lon.values[self.own_g])
        near = cKDTree(c26.xyz(lat[ok], lon[ok])).query_ball_point(sx, R_M)
        self.near = [np.asarray(x, np.int64) for x in near]            # per station: crashes within 3 km
        keys = np.concatenate([s * BIG + self.ctime[x] for s, x in enumerate(self.near)] + [np.zeros(0)])
        self.keys = np.sort(keys)
        self.meas = c26.rd("obs", self.i0 - E.LEAD, self.i1, np.uint8, E._N)[:, self.own_g] >= E.OBS_MIN
        ev = E.Ev(span, E.DISTS)
        self.ev = ev
        pos = {c: i for i, c in enumerate(self.cidx)}
        self.inrange = np.array([pos[c] for c in ev.cids])           # in-range collisions of the main measure

    def scores(self, name, phase):
        np = E.np
        sc = np.load(os.path.join(HERE, "runs", phase, name + "_scores.npy")).astype(np.float32)
        sc[~self.meas] = np.nan
        return sc

    def true_at(self, s, a):
        """For station indices s and event times a (minutes): a collision within 3 km with a-60 <= tc <= a+30."""
        np = E.np
        lo = np.searchsorted(self.keys, s * BIG + (a - AFTER), side="left")
        k = self.keys[np.minimum(lo, len(self.keys) - 1)] if len(self.keys) else np.full(len(s), np.inf)
        return (lo < len(self.keys)) & (k <= s * BIG + (a + BEFORE))

    def events(self, sc, th, k, min_st):
        """Events at a threshold. Returns per event: time (minutes), day, true flag, and the member alarms."""
        np = E.np
        from ev26 import onsets_nb
        F = E.c26.flags_from(sc, th, k)
        on = onsets_nb(F, E.c26.QUIET)[E.LEAD:]
        tt, ss = np.nonzero(on)                                        # sorted by time
        m = len(tt)
        parent = np.arange(m)

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        last = {}
        for i in range(m):
            t, s = int(tt[i]), int(ss[i])
            for nb in self.adj[s]:
                h = last.get(nb)
                if h is not None and t - h[0] <= GAP:
                    ra, rb = find(i), find(h[1])
                    if ra != rb:
                        parent[max(ra, rb)] = min(ra, rb)
            last[s] = (t, i)
        root = np.array([find(i) for i in range(m)], np.int64)
        u, inv = np.unique(root, return_inverse=True)
        ne = len(u)
        t0 = np.full(ne, 10 ** 9, np.int64)
        np.minimum.at(t0, inv, tt)
        size = np.bincount(inv, minlength=ne)
        a_ev = 5.0 * (self.i0 + t0 + 1)                                # alarm time of the event, minutes
        hit = self.true_at(ss.astype(np.float64), a_ev[inv])
        true = np.zeros(ne, bool)
        np.logical_or.at(true, inv, hit)
        keep = size >= min_st
        return {"a": a_ev[keep], "day": (t0[keep] // E.DAY), "true": true[keep], "n_alarms": int(m),
                "members": (ss[keep[inv]], a_ev[inv][keep[inv]])}

    def found(self, evs):
        """Share of the in-range collisions with an event within 3 km whose time is from tc-30 to tc+60."""
        np = E.np
        got = np.zeros(len(self.cidx), bool)
        ss, aa = evs["members"]
        for s, a in zip(ss, aa):
            x = self.near[int(s)]
            if len(x):
                tc = self.ctime[x]
                got[x[(tc >= a - AFTER) & (tc <= a + BEFORE)]] = True
        return float(got[self.inrange].mean()), int(got.sum())

    def chance(self, n=20000):
        np = E.np
        tt, ss = np.nonzero(self.meas[E.LEAD:])
        pick = np.random.default_rng(5).choice(len(tt), min(n, len(tt)), replace=False)
        return float(self.true_at(ss[pick].astype(np.float64), 5.0 * (self.i0 + tt[pick] + 1)).mean())


def summary(cx, evs):
    n = len(evs["a"])
    share, n_all = cx.found(evs)
    return {"events": n, "true_events": int(evs["true"].sum()), "precision": float(evs["true"].mean()) if n else None,
            "events_per_day": n / cx.days, "share_found": share, "collisions_matched_any_road": n_all,
            "alarms": evs["n_alarms"]}


def freeze():
    E._core()
    np, pd = E.np, E.pd
    out = os.path.join(HERE, "precision_frozen.json")
    if os.path.exists(out):
        sys.exit("precision_frozen.json exists")
    name = E.read_json(os.path.join(HERE, "frozen.json"))["frozen"]
    cx = Ctx("val")
    sc = cx.scores(name, "val")
    grid = E.c26.threshold_grid(sc[E.LEAD:][np.isfinite(sc[E.LEAD:])])
    rows = []
    for rule, (k, mst) in RULES.items():
        for th in grid:
            evs = cx.events(sc, th, k, mst)
            n = len(evs["a"])
            rows.append({"rule": rule, "k": k, "min_stations": mst, "th": float(th), "events": n,
                         "true_events": int(evs["true"].sum()), "precision": float(evs["true"].mean()) if n else np.nan,
                         "alarms": evs["n_alarms"]})
            if evs["n_alarms"] > 4000:
                break
    cv = pd.DataFrame(rows)
    cv.to_csv(os.path.join(HERE, "precision_val_curve.csv"), index=False, lineterminator="\n")
    res = {"model": name, "written_utc": __import__("time").strftime("%Y-%m-%d %H:%M:%S", __import__("time").gmtime()),
           "chance_precision_val": cx.chance(), "targets": {}}
    for tg in TARGETS:
        ok = cv[(cv.precision >= tg) & (cv.events >= MIN_EVENTS)]
        if len(ok) == 0:
            best = cv[cv.events >= MIN_EVENTS].sort_values("precision", ascending=False).head(1)
            res["targets"][str(tg)] = {"reached": False, "best_validation_precision_with_20_events":
                                       float(best.precision.iloc[0]) if len(best) else None}
            continue
        b = ok.sort_values(["true_events", "precision"], ascending=[False, False]).iloc[0]
        evs = cx.events(sc, b.th, int(b.k), int(b.min_stations))
        res["targets"][str(tg)] = {"reached": True, "rule": b.rule, "k": int(b.k), "min_stations": int(b.min_stations),
                                   "th": float(b.th), "validation": summary(cx, evs)}
    E.write_json(out, res)
    print(json.dumps(res, indent=1))


def test():
    E._core()
    np = E.np
    fz = E.read_json(os.path.join(HERE, "precision_frozen.json"))
    name = fz["model"]
    cx = Ctx("test")
    sc = cx.scores(name, "test")
    res = {"model": name, "chance_precision_test": cx.chance(), "chance_precision_val": fz["chance_precision_val"],
           "collisions_in_range": int(cx.ev.nC), "days": cx.days, "targets": {}}
    rng = np.random.default_rng(11)
    for tg, c in fz["targets"].items():
        if not c.get("reached"):
            res["targets"][tg] = c
            continue
        evs = cx.events(sc, c["th"], c["k"], c["min_stations"])
        s = summary(cx, evs)
        d = evs["day"]
        ne = np.bincount(d, minlength=cx.days).astype(float)
        nt = np.bincount(d, weights=evs["true"].astype(float), minlength=cx.days)
        idx = rng.integers(0, cx.days, (2000, cx.days))
        den = ne[idx].sum(1)
        pr = nt[idx].sum(1)[den > 0] / den[den > 0]
        s["precision_ci_by_day"] = [float(x) for x in np.percentile(pr, [2.5, 97.5])] if len(pr) else None
        res["targets"][tg] = {**c, "test": s}
    E.write_json(os.path.join(HERE, "precision.json"), res)
    pc = lambda x: "n/a" if x is None else f"{100 * x:.1f}%"
    L = ["# High-precision report of the frozen candidate (" + name + ")", "",
         "Alarm event = alarms of neighbouring stations at most 15 minutes apart, merged. True = a recorded collision",
         "(any road, with coordinates) within 3 km of a station of the event, event time from 30 minutes before to 60",
         "minutes after the recorded time. Threshold and confirmation rule chosen on validation (22-30 Nov) for each",
         "target precision; sealed days 1-14 Dec scored once with them. District 04.", "",
         f"Precision of chance (random measuring station-steps): validation {pc(fz['chance_precision_val'])}, "
         f"sealed days {pc(res['chance_precision_test'])}.", "",
         "| target precision | rule | threshold | validation: precision (events, per day) | validation: share found | "
         "sealed: precision (interval by day) | sealed: events (true), per day | sealed: share found |",
         "|---|---|---|---|---|---|---|---|"]
    for tg, c in res["targets"].items():
        if not c.get("reached"):
            L.append(f"| {pc(float(tg))} | not reached on validation with at least {MIN_EVENTS} events "
                     f"(best: {pc(c.get('best_validation_precision_with_20_events'))}) | | | | | | |")
            continue
        v, t = c["validation"], c["test"]
        ci = t["precision_ci_by_day"]
        L.append(f"| {pc(float(tg))} | {c['rule']} | {c['th']:.3f} | {pc(v['precision'])} ({v['events']}, "
                 f"{v['events_per_day']:.1f} per day) | {pc(v['share_found'])} | {pc(t['precision'])} "
                 f"({pc(ci[0]) if ci else 'n/a'} to {pc(ci[1]) if ci else 'n/a'}) | {t['events']} ({t['true_events']}), "
                 f"{t['events_per_day']:.1f} per day | {pc(t['share_found'])} of {res['collisions_in_range']} |")
    L += ["", "Share found = share of the in-range collisions of the main measure that have such an event (within 3 km,",
          "event time from 30 min before to 60 min after the recorded time). Validation precision is optimistic: the",
          "thresholds were chosen on it. About 20% of collisions are missing from the crash file, so some events",
          "counted false are real; and in dense traffic a collision within 3 km and 90 minutes can be a coincidence",
          "(see the precision of chance)."]
    with open(os.path.join(HERE, "precision.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    {"--freeze": freeze, "--test": test}[sys.argv[1]]()
