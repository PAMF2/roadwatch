"""The frozen corridor network on the live PeMS 5-minute files (read-only folder of the collector).

  python score_live.py            read the new files, score the new steps, append new alarms to alarms.jsonl
  loop:  while true; do python score_live.py; sleep 240; done

Safe to run again: a file is read once, a step is scored once, an alarm is written once. Nothing here looks at
incidents. Model and thresholds: frozen.json, entry "live" (the network alone with its own validation thresholds:
the live file has no lane values, so the base's booster cannot run on it).
Usual profile of a live day: the three most recent archive days with the same weekday (base plan section 3), from
the base's arrays. Neighbours: the base's current station table. The network was fitted on district 04 only; it
uses no station identity, so it also runs on the other districts, where it has not been tested.
An alarm line means "unusual slowdown at this station", never "collision"."""
import glob
import gzip
import io
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import torch

import nx
from nx import ROOT, WORK, BWORK, DAY, NT, OBS_MIN, HISTW, NBK, Net, make_channels, mm, read_json, write_json

LIVE = "../../local/pems_live/data"
STATE = os.path.join(ROOT, "live_state")
ALARMS = os.path.join(ROOT, "alarms.jsonl")
T0 = pd.Timestamp("2026-11-01 00:00")
QUIET = 6
KINDS = ("speed", "flow", "occ", "obs", "score")
DISTRICTS = (3, 4, 5, 6, 7, 8, 10, 11, 12)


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


def usual_day(day, S):
    """Usual speed, occupancy, flow [288, N] of a live day: median of the measuring values of the three most recent
    archive days with the same weekday, slot +-2 steps (the base's definition). Cached in live_state/."""
    p = os.path.join(STATE, f"usual_{(T0 + pd.Timedelta(days=int(day))).strftime('%Y%m%d')}.npz")
    if os.path.exists(p):
        z = np.load(p)
        return {k: z[k] for k in ("speed", "occ", "flow")}
    N = len(S)
    have = np.load(os.path.join(BWORK, "have.npy"))
    ndays = have.shape[1]
    out = {k: np.full((DAY, N), np.nan, np.float32) for k in ("speed", "occ", "flow")}
    used = {}
    for di, dist in enumerate(DISTRICTS):
        cand = [d for d in range(min(day - 7, ndays - 1), 0, -1) if (day - d) % 7 == 0 and have[di, d]][:3]
        used[str(dist)] = [(T0 + pd.Timedelta(days=d)).strftime("%Y-%m-%d") for d in cand]
        cols = np.nonzero(S.district.values == dist)[0]
        if not cand or len(cols) == 0:
            continue
        c0, c1 = int(cols[0]), int(cols[-1]) + 1
        for field in ("speed", "occ", "flow"):
            parts = []
            for r in cand:
                a, b = r * DAY - 2, min((r + 1) * DAY + 2, NT)
                x = np.full(((r + 1) * DAY + 2 - a, c1 - c0), np.nan, np.float32)
                v = np.asarray(mm(field, n=N)[a:b, c0:c1], dtype=np.float32)
                v[np.asarray(mm("obs", dtype=np.uint8, n=N)[a:b, c0:c1]) < OBS_MIN] = np.nan
                x[:b - a] = v
                parts += [x[k:k + DAY] for k in range(5)]
            with np.errstate(all="ignore"):
                import warnings
                warnings.simplefilter("ignore", RuntimeWarning)
                out[field][:, c0:c1] = np.nanmedian(np.stack(parts, 0), 0)
    np.savez(p + ".tmp.npz", **out, used=json.dumps(used))
    os.replace(p + ".tmp.npz", p)
    return out


def neighbours(S, own):
    """Local indices [len(own), 7] into (ext stations + blank), static inputs [len(own), 7], ext."""
    e = set(own.tolist())
    for k in NBK:
        if k:
            j = S[k].values[own]
            e |= set(j[j >= 0].tolist())
    ext = np.array(sorted(e))
    loc = np.full(len(S), -1, np.int64)
    loc[ext] = np.arange(len(ext))
    nb = np.full((len(own), 7), len(ext), np.int64)
    dist = np.ones((len(own), 6), np.float32)
    pm = S.abs_pm.values
    q = 0
    for c, k in enumerate(NBK):
        if k is None:
            nb[:, c] = loc[own]
            continue
        j = S[k].values[own]
        ok = j >= 0
        nb[ok, c] = loc[j[ok]]
        dist[ok, q] = np.minimum(np.abs(pm[j[ok]] - pm[own[ok]]) / 5.0, 1.0)
        q += 1
    stat = np.concatenate([np.minimum(S.lanes.values[own, None] / 5.0, 2.0).astype(np.float32), dist], 1)
    return nb, stat, ext, loc


def main():
    t_start = time.time()
    os.makedirs(STATE, exist_ok=True)
    lock = os.path.join(STATE, "update.lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 900:
        print("another update is running; nothing done")
        return
    open(lock, "w").write(str(os.getpid()))
    try:
        run(t_start)
    finally:
        os.remove(lock)


def run(t_start):
    frozen = read_json(os.path.join(ROOT, "frozen.json"))
    fm = frozen["live"]
    net = Net()
    net.load_state_dict(torch.load(os.path.join(ROOT, fm["net_file"])))
    net.eval()
    S = pd.read_csv(os.path.join(BWORK, "stations.csv"))
    n = len(S)
    col = pd.Index(S.id.values)
    sp = os.path.join(STATE, "state.json")
    state = read_json(sp) if os.path.exists(sp) else {"ingested": [], "last_scored": {}, "newest": {}}
    done = set(state["ingested"])

    # ---- 1. read the files not read yet (columns: 0 station, 1 flow, 2 occupancy, 3 speed, 10 % observed)
    new = sorted(f for f in (os.path.basename(p) for p in glob.glob(os.path.join(LIVE, "D*_*.gz"))) if f not in done)
    days = {}
    for f in new:
        try:
            txt = gzip.open(os.path.join(LIVE, f), "rt").read()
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
    lines, n_scored, t_score = [], 0, 0.0
    levels = fm["levels"]
    back = HISTW - 1 + 13
    for dist in DISTRICTS:
        newest = state["newest"].get(str(dist), -1)
        last = state["last_scored"].get(str(dist), -1)
        if newest <= last:
            continue
        first = max(last + 1, newest - DAY)             # never look back more than a day in one go
        own = np.nonzero(S.district.values == dist)[0]
        nb, stat, ext, loc = neighbours(S, own)
        g0, g1 = first - back, newest + 1
        t1 = time.time()
        raw = {k: load_range(k, g0, g1, n)[:, ext] for k in ("speed", "flow", "occ", "obs")}
        us = {k: np.concatenate([usual_day(d, S)[k] for d in range(g0 // DAY, (g1 - 1) // DAY + 1)], 0)
              [g0 - (g0 // DAY) * DAY:g1 - (g0 // DAY) * DAY][:, ext] for k in ("speed", "occ", "flow")}
        ch, scor = make_channels(raw["speed"], raw["occ"], raw["flow"], raw["obs"], us["speed"], us["occ"], us["flow"])
        Z = np.concatenate([ch, np.zeros((ch.shape[0], 1, ch.shape[2]), np.float32)], 1)      # blank column last
        T = g1 - first
        sc = np.full((T, len(own)), np.nan, np.float32)
        steps = np.arange(first, g1)
        tod = (steps % DAY) * (2 * np.pi / DAY)
        st_t = np.stack([np.sin(tod), np.cos(tod), (((steps // DAY) + 6) % 7 >= 5)], 0).astype(np.float32)
        with torch.no_grad():
            for a in range(0, len(own), 256):
                so = np.arange(a, min(a + 256, len(own)))
                x = torch.from_numpy(Z[13:][:, nb[so]]).permute(1, 3, 2, 0).contiguous()      # [S, C, 7, T + 18]
                st = np.empty((len(so), nx.NSTAT, T), np.float32)
                st[:, :3] = st_t[None]
                st[:, 3:] = stat[so][:, :, None]
                sc[:, so] = net(x, torch.from_numpy(st)).numpy().T
        ok = scor[back:][:, loc[own]]
        sc[~ok] = np.nan
        t_score += time.time() - t1
        n_scored += int(ok.sum())
        # scores are kept so that a run (alarm = first flagged step, 30 min quiet ends a run) carries over
        for d in range(first // DAY, newest // DAY + 1):
            a = load_day("score", d, n)
            lo, hi = max(first, d * DAY), min(g1, (d + 1) * DAY)
            a[lo - d * DAY:hi - d * DAY, own] = sc[lo - first:hi - first]
            save_day("score", d, a)
        look = QUIET + 2
        h0 = max(first - look, 0)
        hist = load_range("score", h0, g1, n)[:, own]
        on_any = {}
        for lv, v in levels.items():
            F = hist >= v["th"]
            if int(v["k"]) == 2:
                F[1:] &= hist[:-1] >= v["th"]
                F[0] = False
            c = np.cumsum(F, axis=0, dtype=np.int32)
            c = np.vstack([np.zeros((1, F.shape[1]), np.int32), c])
            prev = c[:-1].copy()
            prev[QUIET:] -= c[:-1 - QUIET]
            on = F & (prev == 0)
            on[:first - h0] = False
            for t, j in zip(*np.nonzero(on)):
                on_any.setdefault((int(t) + h0, int(j)), []).append(lv)
        V = load_range("speed", first, g1, n)[:, own]
        U = np.concatenate([usual_day(d, S)["speed"] for d in range(first // DAY, newest // DAY + 1)], 0)[
            first - (first // DAY) * DAY:g1 - (first // DAY) * DAY][:, own]
        Ob = load_range("obs", first, g1, n)[:, own]
        for (g, j), lvs in sorted(on_any.items()):
            r = S.iloc[own[j]]
            u = float(U[g - first, j])
            lines.append({"alarm_time_local": str(T0 + pd.Timedelta(minutes=5 * (g + 1))),
                          "interval_start_local": str(T0 + pd.Timedelta(minutes=5 * g)),
                          "station": int(r.id), "district": int(r.district), "route": int(r.fwy), "direction": r["dir"],
                          "abs_pm": float(r.abs_pm), "lat": float(r.lat), "lon": float(r.lon),
                          "levels": [lv for lv in ("day", "week", "month") if lv in lvs],
                          "score": round(float(hist[g - h0, j]), 3), "speed_mph": round(float(V[g - first, j]), 1),
                          "usual_mph": None if not np.isfinite(u) else round(u, 1),
                          "observed_pct": int(Ob[g - first, j]), "meaning": "unusual slowdown, not a confirmed collision",
                          "model": fm["net_file"], "tested_district": bool(int(r.district) in frozen["districts"])})
        state["last_scored"][str(dist)] = newest
    if lines:
        with open(ALARMS, "a", encoding="utf-8", newline="\n") as f:
            for ln in lines:
                f.write(json.dumps(ln) + "\n")
    state["ingested"] = sorted(done)
    write_json(sp, state)
    print(time.strftime("%H:%M:%S"), "files read", len(new), "station-steps scored", n_scored, "new alarms", len(lines),
          "scoring s", round(t_score, 1), "station-steps per s", round(n_scored / max(t_score, 1e-9)),
          "total s", round(time.time() - t_start, 1), flush=True)


if __name__ == "__main__":
    main()
