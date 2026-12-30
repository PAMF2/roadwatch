"""Live run of the profile-free model on the open PeMS 5-minute files (plan.md section 13).

  python live.py --update      read the files collected so far, score the new steps, append new alarms

Safe to run every few minutes: it only reads files it has not read, only scores steps it has not scored, never
writes an alarm twice, and exits at once if another update is running. Everything is frozen from 2017
(frozen_live.json); nothing here looks at incidents."""
import glob
import gzip
import io
import json
import os
import pickle
import re
import sys
import time

import numpy as np
import pandas as pd

from common import ROOT, WORK, QUIET, write_json
from pf import pf_features, chain, FF_MAX, HIST

SRC = os.path.normpath(os.path.join(ROOT, "..", "..", "local", "pems_live"))
STATE = os.path.join(ROOT, "live_state")
ALARMS = os.path.join(ROOT, "alarms.jsonl")
EPOCH = pd.Timestamp("2026-12-30 00:00")       # Pacific wall clock; global step g = 5-minute intervals since then
DISTRICTS = (3, 4, 5, 6, 7, 8, 10, 11, 12)
MAX_GAP_MI = 5.0                                # a neighbour further than this is treated as absent
LEVELS = ("day", "week", "month")


def stations():
    """Mainline stations of the collected districts, with neighbours. Built once from the station table."""
    p = os.path.join(STATE, "stations.csv")
    if os.path.exists(p):
        return pd.read_csv(p)
    t = gzip.open(os.path.join(SRC, "vds_config.xml.gz"), "rt", encoding="utf-8", errors="replace").read()
    rows = []
    for dm in re.finditer(r'<district id="(\d+)"[^>]*>(.*?)</district>', t, flags=re.S):
        if int(dm.group(1)) not in DISTRICTS:
            continue
        for m in re.finditer(r"<vds ([^>]*?)/>", dm.group(2)):
            a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
            if a.get("type") == "ML":
                rows.append({"id": int(a["id"]), "district": int(dm.group(1)), "fwy": int(a["freeway_id"]),
                             "dir": a["freeway_dir"], "abs_pm": float(a["abs_pm"]), "lat": float(a["latitude"] or "nan"),
                             "lon": float(a["longitude"] or "nan"), "lanes": int(a["lanes"] or 0)})
    s = pd.DataFrame(rows).drop_duplicates("id").sort_values("id").reset_index(drop=True)
    nb = chain(s.fwy.values, s["dir"].to_numpy(dtype=object), s.abs_pm.values, np.ones(len(s), bool))
    for k, j in nb.items():
        far = (j >= 0) & (np.abs(s.abs_pm.values[np.maximum(j, 0)] - s.abs_pm.values) > MAX_GAP_MI * (int(k[-1])))
        j[far] = -1
    nb["dn2"][nb["dn1"] < 0] = -1
    nb["up2"][nb["up1"] < 0] = -1
    for k, j in nb.items():
        s[k] = j
    s.to_csv(p, index=False, lineterminator="\n")
    return s


def day_path(kind, day):
    return os.path.join(STATE, f"{kind}_{(EPOCH + pd.Timedelta(days=int(day))).strftime('%Y%m%d')}.npy")


def load_day(kind, day, n):
    p = day_path(kind, day)
    if os.path.exists(p):
        return np.load(p)
    return np.zeros((288, n), np.uint8) if kind == "obs" else np.full((288, n), np.nan, np.float32)


def save_day(kind, day, a):
    p = day_path(kind, day)
    np.save(p + ".tmp.npy", a)
    os.replace(p + ".tmp.npy", p)


def load_range(kind, g0, g1, n):
    """Rows for global steps g0..g1-1 (days before the epoch are empty)."""
    d0, d1 = g0 // 288, (g1 - 1) // 288
    a = np.concatenate([load_day(kind, d, n) for d in range(d0, d1 + 1)], 0)
    return a[g0 - d0 * 288:g1 - d0 * 288]


def flags(sc, th, k):
    f = sc >= th
    if k == 2:
        g = f.copy()
        g[1:] &= f[:-1]
        g[0] = False
        f = g
    return f


def onsets(f):
    c = np.cumsum(f, axis=0, dtype=np.int32)
    c = np.vstack([np.zeros((1, f.shape[1]), np.int32), c])
    prev = c[:-1].copy()
    prev[QUIET:] -= c[:-1 - QUIET]
    return f & (prev == 0)


def update():
    os.makedirs(STATE, exist_ok=True)
    lock = os.path.join(STATE, "update.lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 900:
        print("another update is running; nothing done")
        return
    open(lock, "w").write(str(os.getpid()))
    try:
        _update()
    finally:
        os.remove(lock)


def _update():
    t0 = time.time()
    st = stations()
    n = len(st)
    col = pd.Index(st.id.values)
    sp = os.path.join(STATE, "state.json")
    state = json.load(open(sp)) if os.path.exists(sp) else {"ingested": [], "last_scored": {}, "newest": {}}
    done = set(state["ingested"])
    frozen = json.load(open(os.path.join(ROOT, "frozen_live.json"), encoding="utf-8"))

    # ---- 1. read the files not read yet
    new = sorted(f for f in (os.path.basename(p) for p in glob.glob(os.path.join(SRC, "data", "D*_*.gz")))
                 if f not in done)
    touched, days = {}, {}
    for f in new:
        try:
            txt = gzip.open(os.path.join(SRC, "data", f), "rt").read()
        except (OSError, EOFError):
            continue                                   # still being written; next time
        head, _, body = txt.partition("\n")
        try:
            ts = pd.to_datetime(head.strip(), format="%m/%d/%Y %H:%M:%S")
        except ValueError:
            done.add(f)
            continue
        g = int((ts - EPOCH) / pd.Timedelta(minutes=5))
        d = pd.read_csv(io.StringIO(body), header=None, usecols=[0, 3, 10], names=["id", "speed", "obs"])
        j = col.get_indexer(d.id.values)
        ok = (j >= 0) & d.speed.notna().values & (d.speed.values > 0)
        day, s = divmod(g, 288)
        if day < 0:
            done.add(f)
            continue
        if day not in days:
            days[day] = [load_day("speed", day, n), load_day("obs", day, n)]
        days[day][0][s, j[ok]] = d.speed.values[ok]
        days[day][1][s, j[ok]] = np.clip(np.nan_to_num(d.obs.values[ok]), 0, 100).astype(np.uint8)
        dist = int(f[1:3])
        touched[dist] = max(touched.get(dist, -1), g)
        state["newest"][str(dist)] = max(state["newest"].get(str(dist), -1), g)
        done.add(f)
    for day, (a, b) in days.items():
        save_day("speed", day, a)
        save_day("obs", day, b)

    # ---- 2. score the new steps, district by district
    gb = pickle.load(open(os.path.join(WORK, f"model_{frozen['model']}.pkl"), "rb"))
    nb = {k: st[k].values for k in ("dn1", "up1", "dn2", "up2")}
    lines = []
    for dist in DISTRICTS:
        newest = state["newest"].get(str(dist), -1)
        last = state["last_scored"].get(str(dist), -1)
        if newest <= last:
            continue
        first = max(last + 1, newest - 3 * 288)        # never look back more than 3 days in one go
        cols = np.nonzero(st.district.values == dist)[0]
        g0 = first - FF_MAX - QUIET - 2
        V = load_range("speed", max(g0, 0), newest + 1, n)
        off = max(g0, 0)
        O = load_range("obs", first, newest + 1, n)
        present = ~np.isnan(V)
        run = np.zeros(V.shape, np.int16)              # consecutive present steps ending here
        acc = np.zeros(n, np.int16)
        for i in range(V.shape[0]):
            acc = np.where(present[i], acc + 1, 0)
            run[i] = acc
        gs = np.arange(first, newest + 1)
        ti = np.repeat(gs - off, len(cols))
        si = np.tile(cols, len(gs))
        H = run[ti, si]
        keep = H >= HIST
        ti, si, H = ti[keep], si[keep], np.minimum(H[keep], FF_MAX)
        z = np.full((len(gs), n), np.nan, np.float32)
        if len(ti):
            when = EPOCH + pd.to_timedelta((ti + off) * 5, unit="m")
            X = pf_features(V, ti, si, nb, st.abs_pm.values, st.lanes.values, (ti + off) % 288,
                            np.asarray(when.dayofweek), H, frozen["with_ff"])
            z[ti + off - first, si] = gb.decision_function(X)
        for day in range(first // 288, newest // 288 + 1):
            a = load_day("score", day, n)
            lo, hi = max(first, day * 288), min(newest, day * 288 + 287)
            a[lo - day * 288:hi - day * 288 + 1, cols] = z[lo - first:hi - first + 1, cols]
            save_day("score", day, a)
        # ---- 3. alarms = starts of runs, for each level; on all scored steps and on measuring steps only
        back = QUIET + 2
        S = load_range("score", max(first - back, 0), newest + 1, n)[:, cols]
        Ob = load_range("obs", max(first - back, 0), newest + 1, n)[:, cols]
        o0 = first - max(first - back, 0)
        Sm = np.where(Ob > 0, S, np.nan)
        for lv in LEVELS:
            th, k = frozen["levels"][lv]["th"], frozen["levels"][lv]["k"]
            on_all = onsets(flags(S, th, k))[o0:]
            on_mea = onsets(flags(Sm, th, k))[o0:]
            for r, c in zip(*np.nonzero(on_all | on_mea)):
                j = cols[c]
                g = first + r
                t = EPOCH + pd.Timedelta(minutes=5 * int(g))
                lines.append({"station": int(st.id.values[j]), "district": dist, "time": t.strftime("%Y-%m-%d %H:%M"),
                              "alarm_time": (t + pd.Timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M"),
                              "level": lv, "score": round(float(S[o0 + r, c]), 4),
                              "speed_mph": round(float(V[g - off, j]), 1), "observed_pct": int(Ob[o0 + r, c]),
                              "measuring": bool(on_mea[r, c]), "with_imputed": bool(on_all[r, c]),
                              "route": int(st.fwy.values[j]), "direction": st["dir"].values[j],
                              "abs_pm": float(st.abs_pm.values[j]), "lat": float(st.lat.values[j]),
                              "lon": float(st.lon.values[j])})
        state["last_scored"][str(dist)] = int(newest)

    # ---- 4. append alarms once, then remember what was done
    if lines:
        seen = set()
        if os.path.exists(ALARMS):
            for ln in open(ALARMS, encoding="utf-8"):
                a = json.loads(ln)
                seen.add((a["station"], a["time"], a["level"]))
        with open(ALARMS, "a", encoding="utf-8", newline="\n") as f:
            for a in lines:
                if (a["station"], a["time"], a["level"]) not in seen:
                    f.write(json.dumps(a) + "\n")
    state["ingested"] = sorted(done)
    write_json(sp + ".tmp", state)
    os.replace(sp + ".tmp", sp)
    newest = max(state["newest"].values()) if state["newest"] else -1
    print(f"update: {len(new)} new files, {len(lines)} new alarm lines, newest interval "
          f"{(EPOCH + pd.Timedelta(minutes=5 * newest)).strftime('%Y-%m-%d %H:%M')} Pacific, "
          f"{round(time.time() - t0, 1)} s")


if __name__ == "__main__":
    if "--update" in sys.argv:
        update()
    else:
        print(__doc__)
