"""Stage 5. The frozen 2026 model on the live PeMS 5-minute files (read-only folder of the collector).

  python score_live.py --update     read the new files, score the new steps, append new alarms to alarms.jsonl

Loop (every 4 minutes):   python score_live.py --loop
                          (the same as:  while true; do python score_live.py --update; sleep 240; done)

Safe to run again at any time: a file is read once, a step is scored once, an alarm is written once, and a second
copy started while one is running exits at once. Model and thresholds come from frozen.json (entry "live" if there
is one, else "new"); nothing here looks at incidents. The usual profile of a live day comes from the archive: the
three most recent archive days with the same weekday (plan.md section 3). The live file has no lane values, so a
model with lane inputs cannot run here (the script refuses)."""
import glob
import gzip
import io
import json
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

from c26 import (ROOT, WORK, LIVE, DISTRICTS, T0, DAY, NDAYS, OBS_MIN, QUIET, write_json, read_json, stations, rd,
                 flags_from)
from f26 import Block, ext_of, build, add_G, RAW, NB, HIST

STATE = os.path.join(ROOT, "live_state")
ALARMS = os.path.join(ROOT, "alarms.jsonl")
LEVELS = ("day", "week", "month")
KINDS = {"speed": np.float32, "flow": np.float32, "occ": np.float32, "obs": np.uint8, "score": np.float32}


def day_path(kind, day):
    return os.path.join(STATE, f"{kind}_{(T0 + pd.Timedelta(days=int(day))).strftime('%Y%m%d')}.npy")


def load_day(kind, day, n):
    p = day_path(kind, day)
    if os.path.exists(p):
        return np.load(p)
    return np.zeros((DAY, n), np.uint8) if kind == "obs" else np.full((DAY, n), np.nan, np.float32)


def save_day(kind, day, a):
    p = day_path(kind, day)
    np.save(p + ".tmp.npy", a)
    os.replace(p + ".tmp.npy", p)


def load_range(kind, g0, g1, n):
    d0, d1 = g0 // DAY, (g1 - 1) // DAY
    a = np.concatenate([load_day(kind, d, n) for d in range(d0, d1 + 1)], 0)
    return a[g0 - d0 * DAY:g1 - d0 * DAY]


def quantiles(x, qs):
    x = np.sort(x, axis=0)
    cnt = np.isfinite(x).sum(0)
    out = []
    for q in qs:
        pos = q * np.maximum(cnt - 1, 0)
        lo = np.floor(pos).astype(np.int64)
        hi = np.minimum(lo + 1, np.maximum(cnt - 1, 0))
        a = np.take_along_axis(x, lo[None], 0)[0]
        b = np.take_along_axis(x, hi[None], 0)[0]
        v = a + (b - a) * (pos - lo)
        v[cnt == 0] = np.nan
        out.append(v)
    return out


def usual_day(day, S):
    """Usual speed, occupancy, flow, spread [288, N] for a live day, from the archive. Cached in live_state/."""
    p = os.path.join(STATE, f"usual_{(T0 + pd.Timedelta(days=int(day))).strftime('%Y%m%d')}.npz")
    if os.path.exists(p):
        z = np.load(p)
        return {k: z[k] for k in ("speed", "occ", "flow", "spread")}
    N = len(S)
    have = np.load(os.path.join(WORK, "have.npy"))
    out = {k: np.full((DAY, N), np.nan, np.float32) for k in ("speed", "occ", "flow", "spread")}
    used = {}
    cache = {}

    def get(field, r):
        if (field, r) not in cache:
            a, b = r * DAY - 2, (r + 1) * DAY + 2
            bb = min(b, NDAYS * DAY)
            x = np.full((b - a, N), np.nan, np.float32)
            v = rd(field, a, bb, np.float16, N).astype(np.float32)
            v[rd("obs", a, bb, np.uint8, N) < OBS_MIN] = np.nan
            x[:bb - a] = v
            cache[field, r] = x
        return cache[field, r]

    for di, dist in enumerate(DISTRICTS):
        cand = [d for d in range(min(day - 7, NDAYS - 1), 0, -1) if (day - d) % 7 == 0 and have[di, d]][:3]
        used[str(dist)] = [(T0 + pd.Timedelta(days=d)).strftime("%Y-%m-%d") for d in cand]
        if not cand:
            continue
        cols = np.nonzero(S.district.values == dist)[0]
        for field in ("speed", "occ", "flow"):
            parts = [get(field, r)[k:k + DAY][:, cols] for r in cand for k in range(5)]
            if field == "speed":
                q25, med, q75 = quantiles(np.stack(parts, 0), (0.25, 0.5, 0.75))
                out["speed"][:, cols] = med
                out["spread"][:, cols] = np.maximum((q75 - q25) / 1.349, 1.0)
            else:
                out[field][:, cols] = quantiles(np.stack(parts, 0), (0.5,))[0]
    np.savez(p + ".tmp.npz", **out, used=json.dumps(used))
    os.replace(p + ".tmp.npz", p)
    return out


def update():
    os.makedirs(STATE, exist_ok=True)
    lock = os.path.join(STATE, "update.lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 900:
        try:
            import psutil
            alive = psutil.pid_exists(int(open(lock).read().strip() or 0))
        except Exception:
            alive = True
        if alive:
            print("another update is running; nothing done")
            return
    open(lock, "w").write(str(os.getpid()))
    try:
        _update()
    finally:
        os.remove(lock)


def _update():
    t0 = time.time()
    S = stations()
    n = len(S)
    col = pd.Index(S.id.values)
    # round two, once its unseen test has been opened, replaces the round-one live variant
    f2 = os.path.join(ROOT, "frozen2.json")
    if os.path.exists(f2) and os.path.exists(os.path.join(ROOT, "test_opened2.json")):
        frozen = read_json(f2)
        fm = frozen["new"]
    else:
        frozen = read_json(os.path.join(ROOT, "frozen.json"))
        fm = frozen.get("live") or frozen["new"]
    beta = fm.get("rise_beta")
    hpk = frozen.get("high_precision")
    if hpk and hpk.get("model_file") != fm["model_file"]:
        hpk = None                                      # the confirmed tier belongs to another model
    if beta or hpk:
        import importlib
        rise = importlib.import_module("05_fit").rise
        import hp26
    M = pickle.load(open(os.path.join(WORK, fm["model_file"]), "rb"))
    used, names = set(M["inputs"]), M["all_inputs"]
    if any(x.startswith("D_") for x in used):
        raise SystemExit("the frozen model uses lane inputs; the live file has none")
    keep_c = np.array([x in used for x in names])
    from fastpred import Fast
    gb = Fast(M["model"])
    sp = os.path.join(STATE, "state.json")
    state = read_json(sp) if os.path.exists(sp) else {"ingested": [], "last_scored": {}, "newest": {}}
    done = set(state["ingested"])

    # ---- 1. read the files not read yet (columns: station, flow, occupancy, speed, ..., % observed)
    new = sorted(f for f in (os.path.basename(p) for p in glob.glob(os.path.join(LIVE, "data", "D*_*.gz")))
                 if f not in done)
    days = {}
    for f in new:
        try:
            txt = gzip.open(os.path.join(LIVE, "data", f), "rt").read()
        except (OSError, EOFError):
            continue                                   # still being written; next time
        head, _, body = txt.partition("\n")
        try:
            ts = pd.to_datetime(head.strip(), format="%m/%d/%Y %H:%M:%S")
        except ValueError:
            done.add(f)
            continue
        g = int((ts - T0) / pd.Timedelta(minutes=5))
        d = pd.read_csv(io.StringIO(body), header=None, usecols=[0, 1, 2, 3, 10], names=["id", "flow", "occ", "speed", "obs"])
        j = col.get_indexer(d.id.values)
        ok = (j >= 0) & d.speed.notna().values & (d.speed.values > 0)
        day, s = divmod(g, DAY)
        if day not in days:
            days[day] = {k: load_day(k, day, n) for k in ("speed", "flow", "occ", "obs")}
        for k in ("speed", "flow", "occ"):
            days[day][k][s, j[ok]] = d[k].values[ok]
        days[day]["obs"][s, j[ok]] = np.clip(np.nan_to_num(d.obs.values[ok]), 0, 100).astype(np.uint8)
        dist = str(int(f[1:3]))
        state["newest"][dist] = max(state["newest"].get(dist, -1), g)
        done.add(f)
    for day, a in days.items():
        for k, v in a.items():
            save_day(k, day, v)

    # ---- 2. score the new steps, district by district
    lines = []
    thr = fm["levels"]
    for dist in DISTRICTS:
        newest = state["newest"].get(str(dist), -1)
        last = state["last_scored"].get(str(dist), -1)
        if newest <= last:
            continue
        first = max(last + 1, newest - DAY)             # never look back more than a day in one go
        own = np.nonzero(S.district.values == dist)[0]
        ext = ext_of(own, S)
        loc = np.full(n, -1, np.int64)
        loc[ext] = np.arange(len(ext))
        g0, g1 = first - HIST, newest + 1
        arrs = {k: load_range(k, g0, g1, n)[:, ext] for k in ("speed", "flow", "occ")}
        for k in RAW:
            if k not in arrs:
                arrs[k] = np.full(arrs["speed"].shape, np.nan, np.float32)      # no lane values live
        obs = load_range("obs", g0, g1, n)[:, ext]
        us = {k: np.concatenate([usual_day(d, S)[k] for d in range(g0 // DAY, (g1 - 1) // DAY + 1)], 0)
              [g0 - (g0 // DAY) * DAY:g1 - (g0 // DAY) * DAY][:, ext] for k in ("speed", "occ", "flow", "spread")}
        SL = pd.DataFrame({"lanes": S.lanes.values[ext], "abs_pm": S.abs_pm.values[ext],
                           **{k: np.where(S[k].values[ext] >= 0, loc[np.maximum(S[k].values[ext], 0)], -1) for k in NB}})
        B = Block(arrs, obs, us, SL, g0)
        tt, jj = np.nonzero(B.scorable[HIST:][:, loc[own]])
        z = np.full((g1 - first, len(own)), np.nan, np.float32)
        if len(tt):
            X, nm = build(B, tt + HIST, loc[own][jj])
            if any(x.startswith("G_") for x in names):
                X, nm = add_G(X, nm, own[jj])
            assert nm == names
            z[tt, jj] = gb.decision_function(X[:, keep_c])
        for day in range(first // DAY, newest // DAY + 1):
            a = load_day("score", day, n)
            lo, hi = max(first, day * DAY), min(newest, day * DAY + DAY - 1)
            a[lo - day * DAY:hi - day * DAY + 1, own] = z[lo - first:hi - first + 1]
            save_day("score", day, a)
        # ---- 3. alarms = starts of runs, for each level
        back = QUIET + 6
        Sc = load_range("score", first - back, newest + 1, n)[:, own]
        if beta:
            Sc = rise(Sc, float(beta))
        for lv in LEVELS:
            k = thr[lv]["k"]
            if isinstance(k, str):
                k = tuple(int(x) for x in k.split(" of "))
            F = flags_from(Sc, thr[lv]["th"], k)
            c = np.cumsum(F, axis=0, dtype=np.int32)
            c = np.vstack([np.zeros((1, F.shape[1]), np.int32), c])
            prev = c[:-1].copy()
            prev[QUIET:] -= c[:-1 - QUIET]
            on = (F & (prev == 0))[back:]
            for r, cc in zip(*np.nonzero(on)):
                j = own[cc]
                g = first + r
                t = T0 + pd.Timedelta(minutes=5 * int(g))
                gi = g - g0
                lines.append({"station": int(S.id.values[j]), "district": dist, "time": t.strftime("%Y-%m-%d %H:%M"),
                              "alarm_time": (t + pd.Timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M"), "level": lv,
                              "score": round(float(Sc[back + r, cc]), 4),
                              "speed_mph": round(float(arrs["speed"][gi, loc[j]]), 1),
                              "usual_speed_mph": round(float(us["speed"][gi, loc[j]]), 1),
                              "occupancy": round(float(arrs["occ"][gi, loc[j]]), 4),
                              "flow_5min": round(float(arrs["flow"][gi, loc[j]]), 0),
                              "observed_pct": int(obs[gi, loc[j]]), "route": int(S.fwy.values[j]),
                              "direction": S["dir"].values[j], "abs_pm": float(S.abs_pm.values[j]),
                              "lat": float(S.lat.values[j]), "lon": float(S.lon.values[j]),
                              "model": fm["model_file"]})
        # ---- 3b. confirmed tier (high precision): start of a run at a high threshold that passes the frozen rules
        if hpk:
            ScE = load_range("score", g0, g1, n)[:, ext]
            if beta:
                ScE = rise(ScE, float(beta))
            up1, dn1, lown = SL.up1.values, SL.dn1.values, loc[own]
            for key, sets in hpk["levels"].items():
                stg = sets.get("with_rules")
                if not stg:
                    continue
                F = flags_from(ScE, stg["th"], stg["k"])
                c = np.cumsum(F, axis=0, dtype=np.int32)
                c = np.vstack([np.zeros((1, F.shape[1]), np.int32), c])
                prev = c[:-1].copy()
                prev[QUIET:] -= c[:-1 - QUIET]
                on = (F & (prev == 0))[first - g0:][:, lown]
                r, cc = np.nonzero(on)
                if len(r) == 0:
                    continue
                f = hp26.features(ScE, B.a["speed"], B.u["speed"], B.a["occ"], r + (first - g0), lown[cc], up1, dn1)
                ok = hp26.passes(f, stg["rule"], hpk["level_thresholds"])
                for i in np.nonzero(ok)[0]:
                    j = own[cc[i]]
                    g = first + r[i]
                    t = T0 + pd.Timedelta(minutes=5 * int(g))
                    gi = g - g0
                    lines.append({"station": int(S.id.values[j]), "district": dist, "time": t.strftime("%Y-%m-%d %H:%M"),
                                  "alarm_time": (t + pd.Timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M"),
                                  "level": "confirmed_" + key, "score": round(float(f["score"][i]), 4),
                                  "neighbour_score": None if not np.isfinite(f["nb_score"][i]) else round(float(f["nb_score"][i]), 4),
                                  "speed_mph": round(float(arrs["speed"][gi, loc[j]]), 1),
                                  "usual_speed_mph": round(float(us["speed"][gi, loc[j]]), 1),
                                  "occupancy": round(float(arrs["occ"][gi, loc[j]]), 4),
                                  "flow_5min": round(float(arrs["flow"][gi, loc[j]]), 0),
                                  "observed_pct": int(obs[gi, loc[j]]), "route": int(S.fwy.values[j]),
                                  "direction": S["dir"].values[j], "abs_pm": float(S.abs_pm.values[j]),
                                  "lat": float(S.lat.values[j]), "lon": float(S.lon.values[j]),
                                  "model": fm["model_file"]})
        state["last_scored"][str(dist)] = int(newest)

    # ---- 4. append alarms once, then remember what was done
    n_new = 0
    if lines:
        seen, conf = set(), []
        if os.path.exists(ALARMS):
            for ln in open(ALARMS, encoding="utf-8"):
                a = json.loads(ln)
                seen.add((a["station"], a["time"], a["level"]))
                if a["level"].startswith("confirmed"):
                    conf.append(a)
        lines.sort(key=lambda a: a["time"])
        with open(ALARMS, "a", encoding="utf-8", newline="\n") as f:
            for a in lines:
                if (a["station"], a["time"], a["level"]) in seen:
                    continue
                if a["level"].startswith("confirmed"):
                    # event: confirmed alarms of the same level, route and direction within 2 miles and 15 minutes
                    ta = pd.Timestamp(a["time"])
                    ev_id = None
                    for b in reversed(conf[-400:]):
                        if (b["level"] == a["level"] and b["route"] == a["route"] and b["direction"] == a["direction"]
                                and abs(b["abs_pm"] - a["abs_pm"]) <= 2.0
                                and abs((ta - pd.Timestamp(b["time"])).total_seconds()) <= 900):
                            ev_id = b["event"]
                            break
                    a["event"] = ev_id or f"{a['station']}@{a['time']}"
                    conf.append(a)
                f.write(json.dumps(a) + "\n")
                seen.add((a["station"], a["time"], a["level"]))
                n_new += 1
    state["ingested"] = sorted(done)
    write_json(sp + ".tmp", state)
    os.replace(sp + ".tmp", sp)
    newest = max(state["newest"].values()) if state["newest"] else -1
    print(f"update: {len(new)} new files, {n_new} new alarm lines, newest interval "
          f"{(T0 + pd.Timedelta(minutes=5 * newest)).strftime('%Y-%m-%d %H:%M')} Pacific, {round(time.time() - t0, 1)} s")


if __name__ == "__main__":
    if "--loop" in sys.argv:                      # one process, an update every 4 minutes (starting Python is slow)
        import traceback
        while True:
            try:
                update()
            except Exception:
                traceback.print_exc()
            sys.stdout.flush()
            time.sleep(240)
    elif "--update" in sys.argv:
        update()
    else:
        print(__doc__)
