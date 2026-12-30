"""Frozen model on the open Caltrans PeMS 5-minute files. Appends new alarms to alarms.jsonl.

  python score_live.py

Loop (safe to repeat; every run reads only files not read yet, scores only steps not scored yet and never
writes an alarm twice):

  while true; do python score_live.py; python eval_live.py; sleep 240; done

Model and thresholds: frozen.json (fitted on XTraffic Sep-Oct 2024, thresholds from November 2024); nothing here
looks at incidents. Where a usual-value profile can be built for a station (same weekday and step in the
previous 6 weeks, at least 3 present, from the open daily archive in ../../local/pems_arch/data and from the
days already collected live) the model with profile (GB) is used when it is the frozen model; elsewhere the
profile-free model (GBnf) with its own frozen thresholds."""
import glob
import gzip
import io
import json
import os
import re
import sys
import time
import warnings

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pylib"))
from common import ROOT, WORK, HIST, QUIET, PROF_WEEKS, PROF_MIN, chain, features, write_json

SRC = "../../local/pems_live"
ARCH = "../../local/pems_arch/data"
STATE = os.path.join(ROOT, "live_state")
ALARMS = os.path.join(ROOT, "alarms.jsonl")
LIVE_EPOCH = pd.Timestamp("2026-12-28 00:00")     # a Monday; Pacific wall clock; step g = 5-minute intervals since
DISTRICTS = (3, 4, 5, 6, 7, 8, 10, 11, 12)
LEVELS = ("day", "week", "month")
KINDS = ("V", "O", "Q")


def stations():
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
            if a.get("type") == "ML" and a.get("latitude") and a.get("longitude"):
                rows.append({"id": int(a["id"]), "district": int(dm.group(1)), "fwy": int(a["freeway_id"]),
                             "dir": a["freeway_dir"], "abs_pm": float(a["abs_pm"]), "lat": float(a["latitude"]),
                             "lon": float(a["longitude"])})
    s = pd.DataFrame(rows).drop_duplicates("id").sort_values(["fwy", "dir", "abs_pm", "id"]).reset_index(drop=True)
    nb = chain(s.fwy.values, s["dir"].values, s.abs_pm.values)
    for k, j in nb.items():
        s[k] = j
    for k, c in (("up1", "dist_up"), ("dn1", "dist_dn")):
        j = s[k].values
        s[c] = np.where(j >= 0, np.abs(s.abs_pm.values[np.maximum(j, 0)] - s.abs_pm.values), np.nan)
    s.to_csv(p, index=False, lineterminator="\n")
    return s


def day_str(day):
    return (LIVE_EPOCH + pd.Timedelta(days=int(day))).strftime("%Y%m%d")


def load_day(kind, day, n):
    p = os.path.join(STATE, f"{kind}_{day_str(day)}.npy")
    if os.path.exists(p):
        return np.load(p)
    return np.full((288, n), np.nan, np.float32)


def save_day(kind, day, a):
    p = os.path.join(STATE, f"{kind}_{day_str(day)}.npy")
    np.save(p + ".tmp.npy", a)
    os.replace(p + ".tmp.npy", p)


def load_range(kind, g0, g1, n):
    d0, d1 = g0 // 288, (g1 - 1) // 288
    a = np.concatenate([load_day(kind, d, n) for d in range(d0, d1 + 1)], 0)
    return a[g0 - d0 * 288:g1 - d0 * 288]


def archive_day(date, dist, col):
    """(3, 288, n) speed, occupancy, flow of one district-day from the open daily archive, or None."""
    p = os.path.join(ARCH, f"d{dist:02d}_text_station_5min_{date:%Y_%m_%d}.txt.gz")
    if not os.path.exists(p):
        return None
    try:
        d = pd.read_csv(p, header=None, usecols=[0, 1, 8, 9, 10, 11], names=["t", "id", "obs", "q", "o", "v"])
    except (OSError, EOFError, ValueError):
        return None
    t = pd.to_datetime(d.t, format="%m/%d/%Y %H:%M:%S")
    step = ((t - pd.Timestamp(date)) / pd.Timedelta(minutes=5)).astype(int).values
    j = col.get_indexer(d.id.values)
    ok = (j >= 0) & (step >= 0) & (step < 288) & (d.v.values > 0) & (d.obs.values > 0)   # measured values only
    out = np.full((3, 288, len(col)), np.nan, np.float32)
    for i, k in enumerate(("v", "o", "q")):
        out[i, step[ok], j[ok]] = d[k].values[ok]
    return out


def profile_day(day, st, col, log):
    """Usual values (3, 288, n) for a live day: median of the same weekday in the previous 6 weeks (archive, or
    days collected live), at least 3 present, 3-step running mean. Cached; rebuilt when more source days exist."""
    n = len(st)
    date = LIVE_EPOCH + pd.Timedelta(days=int(day))
    src = []
    for k in range(1, PROF_WEEKS + 1):
        dk = date - pd.Timedelta(days=7 * k)
        for dist in DISTRICTS:
            if os.path.exists(os.path.join(ARCH, f"d{dist:02d}_text_station_5min_{dk:%Y_%m_%d}.txt.gz")):
                src.append(f"{dk:%Y%m%d}:{dist}")
        if os.path.exists(os.path.join(STATE, f"V_{dk:%Y%m%d}.npy")):
            src.append(f"{dk:%Y%m%d}:live")
    p = os.path.join(STATE, f"profile_{day_str(day)}.npy")
    meta = p + ".json"
    if os.path.exists(p) and os.path.exists(meta) and json.load(open(meta)) == src:
        return np.load(p)
    stack = []
    for k in range(1, PROF_WEEKS + 1):
        dk = date - pd.Timedelta(days=7 * k)
        a = np.full((3, 288, n), np.nan, np.float32)
        lv = os.path.join(STATE, f"V_{dk:%Y%m%d}.npy")
        if os.path.exists(lv):
            dd = int((dk - LIVE_EPOCH) / pd.Timedelta(days=1))
            a = np.stack([load_day(kd, dd, n) for kd in KINDS])
        for dist in DISTRICTS:
            b = archive_day(dk, dist, col)
            if b is not None:
                a = np.where(np.isfinite(b), b, a)
        stack.append(a)
    stack = np.stack(stack)                                   # (6, 3, 288, n)
    cnt = np.isfinite(stack).sum(0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        med = np.nanmedian(stack, 0)
        med[cnt < PROF_MIN] = np.nan
        pad = np.concatenate([med[:, :1], med, med[:, -1:]], 1)
        sm = np.nanmean(np.stack([pad[:, :-2], pad[:, 1:-1], pad[:, 2:]]), 0)
    sm[np.isnan(med)] = np.nan
    np.save(p, sm.astype(np.float32))
    write_json(meta, src)
    log.append(f"profile for {day_str(day)}: {len(src)} source district-days, stations with a profile "
               f"{int(np.isfinite(sm[0]).any(0).sum())} of {n}")
    return sm


P_LEVELS = ("p70", "p80", "p90")     # high-precision levels (plan addition 3, kind b: any incident)


def setting_of(lv, model, fz, fp):
    if lv in LEVELS:
        e = fz["detectors"][model][lv]
        return {"th": e["th"], "k": e.get("k", 1), "conf": "none"}
    e = (fp or {}).get("settings", {}).get(f"{model}_b{lv[1:]}")
    return None if e is None else {"th": e["th"], "k": e["k"], "conf": e["conf"]}


def one_flags(S, cfg, V, O, PV, nb):
    """Flagged steps for one score array and one frozen setting (threshold, persistence, confirmation rule).
    The confirmation rules are those of 05b_precision.py, computed from the live arrays."""
    with np.errstate(invalid="ignore", divide="ignore"):
        f = S >= cfg["th"]
        g = f.copy()
        for j in range(1, cfg["k"]):
            g[j:] &= f[:-j]
            g[:j] = False
        f = g
        for part in [p for p in cfg["conf"].split("+") if p != "none"]:
            if part == "nb":
                a = S >= cfg["th"] - 1.0
                b = a.copy()
                b[1:] |= a[:-1]
                b[2:] |= a[:-2]
                m = np.zeros_like(b)
                for key in ("up1", "dn1"):
                    j = nb[key]
                    c = b[:, np.maximum(j, 0)]
                    c[:, j < 0] = False
                    m |= c
            elif part == "drop":
                d = np.zeros_like(f)
                d[2:] = (V[:-2] - V[2:]) >= 8.0
                m = d.copy()
                m[1:] |= d[:-1]
            elif part == "slow":
                m = (1.0 - V / PV) >= 0.30
            elif part == "sig":
                j = nb["dn1"]
                Od = O[:, np.maximum(j, 0)]
                Od[:, j < 0] = np.nan
                m = (O - Od) >= 0.08
                fall = np.zeros_like(m)
                fall[2:] = (Od[:-2] - Od[2:]) / np.maximum(Od[:-2], 1e-3) >= 0.10
                m &= fall
            else:
                raise ValueError(part)
            f = f & m
    return f


def level_flags(lv, fz, fp, SC, V, O, PV, nb):
    """Flags of a level: the frozen model where it has a score (a profile exists), else the profile-free model."""
    main, other = fz["model"], ("GBnf" if "GBnf" in SC else fz["model"])
    use_main = np.isfinite(SC[main])
    cm, co = setting_of(lv, main, fz, fp), setting_of(lv, other, fz, fp)
    if cm is None or co is None:
        return None, use_main
    f = np.where(use_main, one_flags(SC[main], cm, V, O, PV, nb), one_flags(SC[other], co, V, O, PV, nb))
    return f, use_main


def live_neighbours(st, state, n):
    """Neighbours = next stations that measured at some step of the last two collected days."""
    g_new = max([v for v in state["newest"].values()] + [0])
    valid = np.isfinite(load_range("V", max(g_new - 576, 0), g_new + 1, n)).any(0)
    nb = chain(st.fwy.values, st["dir"].values, st.abs_pm.values, valid)
    pmv = st.abs_pm.values
    dist_up = np.where(nb["up1"] >= 0, np.abs(pmv[np.maximum(nb["up1"], 0)] - pmv), np.nan)
    dist_dn = np.where(nb["dn1"] >= 0, np.abs(pmv[np.maximum(nb["dn1"], 0)] - pmv), np.nan)
    return nb, dist_up, dist_dn


def load_profile_range(g0, g1, n):
    """Usual speed for stored days (NaN where no profile file exists)."""
    out = []
    for d in range(g0 // 288, (g1 - 1) // 288 + 1):
        p = os.path.join(STATE, f"profile_{day_str(d)}.npy")
        out.append(np.load(p)[0] if os.path.exists(p) else np.full((288, n), np.nan, np.float32))
    return np.concatenate(out, 0)[g0 - (g0 // 288) * 288:][:g1 - g0]


def flag_onsets(f):
    recent = np.zeros_like(f)
    for k in range(1, QUIET + 1):
        recent[k:] |= f[:-k]
    return f & ~recent


def main():
    import lightgbm as lgb
    os.makedirs(STATE, exist_ok=True)
    lock = os.path.join(STATE, "update.lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 900:
        print("another run is active; nothing done")
        return
    open(lock, "w").write(str(os.getpid()))
    try:
        run(lgb)
    finally:
        os.remove(lock)


def run(lgb):
    t0 = time.time()
    log = []
    st = stations()
    n = len(st)
    col = pd.Index(st.id.values)
    sp = os.path.join(STATE, "state.json")
    state = json.load(open(sp)) if os.path.exists(sp) else {"ingested": [], "last_scored": {}, "newest": {}}
    done = set(state["ingested"])
    fz = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
    main_model = fz["model"]

    # ---- 1. read the files not read yet
    new = sorted(f for f in (os.path.basename(p) for p in glob.glob(os.path.join(SRC, "data", "D*_*.gz")))
                 if f not in done)
    days = {}
    for f in new:
        try:
            txt = gzip.open(os.path.join(SRC, "data", f), "rt").read()
        except (OSError, EOFError):
            continue                                   # still being written; next time
        head, _, body = txt.partition("\n")
        try:
            ts = pd.to_datetime(head.strip(), format="%m/%d/%Y %H:%M:%S")
            d = pd.read_csv(io.StringIO(body), header=None, usecols=[0, 1, 2, 3, 10],
                            names=["id", "q", "o", "v", "obs"])
        except (ValueError, pd.errors.EmptyDataError):
            done.add(f)
            continue
        g = int((ts - LIVE_EPOCH) / pd.Timedelta(minutes=5))
        day, s = divmod(g, 288)
        if day < 0:
            done.add(f)
            continue
        j = col.get_indexer(d.id.values)
        seen = (j >= 0) & d.v.notna().values & (d.v.values > 0)
        ok = seen & (np.nan_to_num(d.obs.values) > 0)   # "% observed" 0 = estimated by PeMS = treated as missing
        if day not in days:
            days[day] = {k: load_day(k, day, n) for k in KINDS + ("obs",)}
        for k, c_ in (("V", "v"), ("O", "o"), ("Q", "q")):
            days[day][k][s, j[ok]] = d[c_].values[ok]
        days[day]["obs"][s, j[seen]] = np.nan_to_num(d.obs.values[seen])
        dist = str(int(f[1:3]))
        state["newest"][dist] = max(state["newest"].get(dist, -1), g)
        state.setdefault("oldest", {})[dist] = min(state.get("oldest", {}).get(dist, g), g)
        done.add(f)
    for day, dd in days.items():
        for k, a in dd.items():
            save_day(k, day, a)

    # ---- 2. score the new steps, district by district
    models = {m: lgb.Booster(model_file=os.path.join(WORK, f"model_{m}.txt")) for m in ("GB", "GBnf")
              if m in fz["detectors"]}
    # neighbours as in training, where they are sensors that really measure
    nb, dist_up, dist_dn = live_neighbours(st, state, n)
    scored_any = False
    for dist in DISTRICTS:
        newest = state["newest"].get(str(dist), -1)
        last = state["last_scored"].get(str(dist), -1)
        if newest <= last:
            continue
        first = max(last + 1, newest - 3 * 288, state.get("oldest", {}).get(str(dist), 0))
        cols = np.nonzero(st.district.values == dist)[0]
        base = first - (HIST - 1)                               # global step of row 0 (may be before the epoch)
        a = max(base, 0)
        V, O, Q = (load_range(k, a, newest + 1, n) for k in KINDS)
        P = np.concatenate([profile_day(dd, st, col, log) for dd in range(a // 288, newest // 288 + 1)], 1)
        P = P[:, a % 288:a % 288 + (newest + 1 - a)]
        if base < 0:
            V, O, Q = (np.vstack([np.full((-base, n), np.nan, np.float32), x]) for x in (V, O, Q))
            P = np.concatenate([np.full((3, -base, n), np.nan, np.float32), P], 1)
        nt = newest + 1 - first
        ok = np.isfinite(V)
        hist_ok = np.ones((nt, n), bool)
        for k in range(HIST):
            hist_ok &= ok[HIST - 1 - k:HIST - 1 - k + nt]
        sel = np.zeros((nt, n), bool)
        sel[:, cols] = hist_ok[:, cols]                         # 60 minutes of own values, this district
        ti, si = np.nonzero(sel)
        gs = np.arange(first, newest + 1)
        z = {m: np.full((nt, n), np.nan, np.float32) for m in models}
        if len(ti):
            X = features(V, O, Q, (P[0], P[1], P[2]), nb, dist_up, dist_dn, gs % 288, (gs // 288) % 7, (ti, si))
            for m, gbm in models.items():
                zz = gbm.predict(X[:, :gbm.num_feature()], raw_score=True, num_threads=4)
                if m == "GB":
                    zz = np.where(np.isfinite(P[0][HIST - 1:][ti, si]), zz, np.nan)   # only with a profile
                z[m][ti, si] = zz
        for day in range(first // 288, newest // 288 + 1):
            lo, hi = max(first, day * 288), min(newest, day * 288 + 287)
            for m in models:
                A = load_day("score_" + m, day, n)
                A[lo - day * 288:hi - day * 288 + 1, cols] = z[m][lo - first:hi - first + 1, cols]
                save_day("score_" + m, day, A)
        state["last_scored"][str(dist)] = int(newest)
        scored_any = True

    # ---- 3. alarms from the stored scores (deterministic), append the ones not written yet
    written = set()
    if os.path.exists(ALARMS):
        for ln in open(ALARMS, encoding="utf-8"):
            try:
                a = json.loads(ln)
                written.add((a["station"], a["time"], a["level"]))
            except (ValueError, KeyError):
                pass
    ndays = sorted(int((pd.Timestamp(os.path.basename(p)[2:10]) - LIVE_EPOCH) / pd.Timedelta(days=1))
                   for p in glob.glob(os.path.join(STATE, "V_*.npy")))
    lines = []
    if ndays and models:
        g0, g1 = ndays[0] * 288, (ndays[-1] + 1) * 288
        SC = {m: load_range("score_" + m, g0, g1, n) for m in models}
        OB = load_range("obs", g0, g1, n)
        SP = load_range("V", g0, g1, n)
        OC = load_range("O", g0, g1, n)
        PV = load_profile_range(g0, g1, n)
        fpp = os.path.join(ROOT, "frozen_precision.json")
        fp = json.load(open(fpp, encoding="utf-8")) if os.path.exists(fpp) else None
        other = "GBnf" if "GBnf" in SC else main_model
        for lv in LEVELS + P_LEVELS:
            f, use_main = level_flags(lv, fz, fp, SC, SP, OC, PV, nb)
            if f is None:
                continue
            ti, si = np.nonzero(flag_onsets(f))
            for t, s in zip(ti.tolist(), si.tolist()):
                stamp = LIVE_EPOCH + pd.Timedelta(minutes=5 * (g0 + t))
                key = (int(st.id.values[s]), stamp.strftime("%Y-%m-%d %H:%M"), lv)
                if key in written:
                    continue
                m = main_model if use_main[t, s] else other
                lines.append(json.dumps({
                    "station": key[0], "district": int(st.district.values[s]), "time": key[1],
                    "alarm_time": (stamp + pd.Timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M"), "level": lv,
                    "score": round(float(SC[m][t, s]), 4), "model": m, "speed_mph": round(float(SP[t, s]), 1),
                    "observed_pct": int(np.nan_to_num(OB[t, s])), "measuring": bool(np.nan_to_num(OB[t, s]) > 0),
                    "route": int(st.fwy.values[s]), "direction": st["dir"].values[s],
                    "abs_pm": float(st.abs_pm.values[s]), "lat": float(st.lat.values[s]),
                    "lon": float(st.lon.values[s])}))
    if lines:
        with open(ALARMS, "a", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
    state["ingested"] = sorted(done)
    write_json(sp, state)
    msg = (f"{time.strftime('%Y-%m-%d %H:%M:%S')} files read {len(new)}, districts scored "
           f"{'yes' if scored_any else 'no'}, new alarm lines {len(lines)}, {time.time() - t0:.0f} s; " + "; ".join(log))
    with open(os.path.join(STATE, "update.log"), "a", encoding="utf-8", newline="\n") as fh:
        fh.write(msg + "\n")
    print(msg)


if __name__ == "__main__":
    main()
