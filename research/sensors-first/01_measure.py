"""Silent alarms and what follows them (plan.md sections 3-5, 7).

  python 01_measure.py nov     November: the seven levels, the grid, the choice -> frozen_first.json, work/meas_nov.json
  python 01_measure.py dec     December with everything frozen (refuses without frozen_first.json) -> work/meas_dec.json
"""
import os
import sys
import time

import numpy as np
import pandas as pd

from lib import (OUT, ROOT, SPANS, DAY, WEEK, LOG_END, HS, GS, SHIFTS, GROUPS, SLOW, Cands, Log, boot_idx, ci,
                 day_sums, events, frozen_levels, read_json, rows, sensors, write_json)

HW = (60, 90)                         # wide rule
GRID_TH = (1.9580078125, 2.5, 3.0, 3.5, 4.0, 4.41796875, 4.912734830133559, 5.5, 6.0)
GRID_K = (1, 2, 3)
GRID_CONF = ("none", "nb", "sig", "drop", "slow")
MIN_SILENT = 30
B_DAYS, B_TOL = 5, 0.05


def busy_mask(log, span, G):
    """bool (N, T): True where the log is NOT silent for an alarm at that station and step."""
    g0, g1, _ = SPANS[span]
    T, N = g1 - g0, len(log.sen)
    s = (log.K3 // 1_000_000.0).astype(np.int64)
    t = log.K3 - s * 1_000_000.0 - 1000.0
    # alarm time a = 5 (g0 + j + 1); not silent when t - G <= a <= t + 90
    lo = np.ceil((t - G) / 5.0).astype(np.int64) - 1 - g0
    hi = np.floor((t + 90.0) / 5.0).astype(np.int64) - 1 - g0
    ok = (hi >= 0) & (lo < T) & (hi >= lo)
    s, lo, hi = s[ok], np.clip(lo[ok], 0, T), np.clip(hi[ok] + 1, 0, T)
    d = np.zeros((N, T + 1), np.int32)
    np.add.at(d, (s, lo), 1)
    np.add.at(d, (s, hi), -1)
    return np.cumsum(d, 1)[:, :T] > 0


class Ctx:
    def __init__(self, span):
        self.span = span
        self.g0, self.g1, _ = SPANS[span]
        self.T = self.g1 - self.g0
        self.nd = self.T // DAY
        self.sen = sensors()
        self.grp = pd.factorize(self.sen.fwy.astype(str) + self.sen["dir"].astype(str))[0]
        self.log = Log(self.sen)
        self.cd = Cands(span, 0.46826171875, self.sen)
        V, PV = rows("V", self.g0, self.g1), rows("PV", self.g0, self.g1)
        with np.errstate(invalid="ignore", divide="ignore"):
            self.R = np.ascontiguousarray((V / PV).T)               # (N, T) speed over usual, NaN = not both
        del V, PV
        self.busy5 = busy_mask(self.log, span, 5)
        self.idx = boot_idx(self.nd)


def controls_B(c, keys_flag, es, et, rng):
    """Equally slow, silent, not flagged moments of the same station on other days. Returns (alarm, station, step)."""
    T = c.T
    fl = np.zeros((len(c.sen), T), bool)
    fl[keys_flag // T, keys_flag % T] = True
    rec = fl.copy()
    for k in range(1, 7):
        rec[:, k:] |= fl[:, :-k]
    del fl
    tmax = int((LOG_END - 120.0) / 5.0) - 1 - c.g0                 # last step whose 120-minute window is in the log
    steps = np.arange(T)
    dayv = steps // DAY
    inlog = steps <= tmax
    ai, cs, ct = [], [], []
    r_al = c.R[es, et]
    for i in np.nonzero(np.isfinite(r_al))[0]:
        s, t = int(es[i]), int(et[i])
        with np.errstate(invalid="ignore"):
            el = (np.abs(c.R[s] - r_al[i]) <= B_TOL) & ~rec[s] & ~c.busy5[s] & inlog & (dayv != t // DAY)
        st = np.nonzero(el)[0]
        if not len(st):
            continue
        st = st[rng.permutation(len(st))]
        _, first = np.unique(dayv[st], return_index=True)           # one random step per day
        pick = st[first]
        if len(pick) > B_DAYS:
            pick = rng.choice(pick, B_DAYS, replace=False)
        ai.append(np.full(len(pick), i))
        cs.append(np.full(len(pick), s))
        ct.append(pick)
    if not ai:
        z = np.zeros(0, np.int64)
        return z, z, z, r_al
    return np.concatenate(ai), np.concatenate(cs), np.concatenate(ct), r_al


def level_stats(c, th, k, conf, G=5, full=True, save=None, seed=11):
    """Everything for one level, one span, one grace period G."""
    log, T, g0, nd, idx = c.log, c.T, c.g0, c.nd, c.idx
    keys = c.cd.alarms(th, k, conf)
    es, et = events(keys, T, c.sen, c.grp)
    a = 5.0 * (g0 + et + 1)
    day = et // DAY
    sil = log.silent(es, a, G)
    ev_d, sil_d = day_sums(day, nd, np.ones(len(es)), sil)
    o = {"setting": {"th": float(th), "k": int(k), "conf": conf}, "G": G, "days": nd,
         "station_alarms": int(len(keys)), "events": int(len(es)), "silent": int(sil.sum()),
         "events_day": [len(es) / nd] + ci(ev_d[idx].mean(1)),
         "silent_day": [float(sil.sum()) / nd] + ci(sil_d[idx].mean(1)),
         "silent_share": [float(sil.mean()) if len(es) else float("nan")] + ci(sil_d[idx].sum(1) / np.maximum(ev_d[idx].sum(1), 1))}
    S, A, D = es[sil], a[sil], day[sil]
    n = len(S)
    one = np.ones(n)
    kinds = {"any": log.Kf}
    kinds.update(log.Kg)
    kinds["wide_any"], kinds["wide_collision"] = log.Kw, log.Kw_col
    fol = {kd: {H: log.followed(K, S, A, G, H) for H in (HS + (90,) if kd.startswith("wide") else HS)}
           for kd, K in kinds.items()}
    # ---- baseline A: the same station and clock on other weeks, log silent there too
    cA_n = np.zeros(n)
    cA_f = {kd: {H: np.zeros(n) for H in fol[kd]} for kd in kinds}
    for sh in SHIFTS:
        a2 = A + sh * WEEK * 5.0
        ok = (a2 - 90.0 >= -180.0) & (a2 + 120.0 <= LOG_END)
        ok &= log.silent(S, a2, G)
        cA_n += ok
        for kd, K in kinds.items():
            for H in fol[kd]:
                cA_f[kd][H] += ok & log.followed(K, S, a2, G, H)
    hasA = cA_n > 0
    # ---- baseline B: equally slow, not flagged
    hasB = np.zeros(n, bool)
    cB_n = np.zeros(n)
    cB_f = {kd: {H: np.zeros(n) for H in fol[kd]} for kd in kinds}
    r_al = np.full(n, np.nan)
    if full and G == 5 and n:
        rng = np.random.default_rng(seed)
        kf = c.cd.alarms(th, k, conf, flagged=True)
        bi, bs, bt, r_al = controls_B(c, kf, S, et[sil], rng)
        ba = 5.0 * (g0 + bt + 1)
        cB_n = np.bincount(bi, minlength=n).astype(float)
        hasB = cB_n > 0
        for kd, K in kinds.items():
            for H in fol[kd]:
                cB_f[kd][H] = np.bincount(bi, log.followed(K, bs, ba, G, H), minlength=n).astype(float)
    o["controls"] = {"A_alarms": int(hasA.sum()), "A_moments": int(cA_n.sum()),
                     "B_alarms": int(hasB.sum()), "B_moments": int(cB_n.sum()),
                     "with_usual_speed": int(np.isfinite(r_al).sum())}
    o["follow"] = {}
    for kd in kinds:
        o["follow"][kd] = {}
        for H in fol[kd]:
            f = fol[kd][H].astype(float)
            n_d, f_d = day_sums(D, nd, one, f)
            e = {"n": n, "followed": int(f.sum()), "share": [float(f.mean()) if n else float("nan")] +
                 ci(f_d[idx].sum(1) / np.maximum(n_d[idx].sum(1), 1e-9)) if n else [float("nan")] * 3}
            for nm, has, cn, cf in (("A", hasA, cA_n, cA_f[kd][H]), ("B", hasB, cB_n, cB_f[kd][H])):
                if not has.any():
                    continue
                per = np.where(has, cf / np.maximum(cn, 1), 0.0)            # per-alarm share of its controls
                m_d, fo_d, b_d = day_sums(D, nd, has, f * has, per)
                fo, b, m = fo_d[idx].sum(1), b_d[idx].sum(1), np.maximum(m_d[idx].sum(1), 1e-9)
                obs, base = float(f[has].mean()), float(per[has].mean())
                with np.errstate(divide="ignore", invalid="ignore"):
                    lift = fo / b
                lift[~np.isfinite(lift)] = np.nan
                e[nm] = {"alarms": int(has.sum()), "share": obs, "base": base, "base_ci": ci(b / m),
                         "diff": obs - base, "diff_ci": ci(fo / m - b / m),
                         "lift": obs / base if base > 0 else float("nan"), "lift_ci": ci(lift)}
            o["follow"][kd][H] = e
    # ---- lead: minutes from the alarm to the first entry (800 m, same way)
    lead, first = log.first(S, A, G, 120.0)
    o["lead"] = {}
    for H in (60, 120):
        m = np.isfinite(lead) & (lead <= H)
        x = lead[m]
        e = {"n": int(m.sum())}
        if len(x):
            e["q"] = [float(v) for v in np.percentile(x, [25, 50, 75])]
            dm = D[m]
            med = []
            for row in idx[:500]:
                w = np.bincount(row, minlength=nd)[dm]
                if w.sum():
                    med.append(np.median(np.repeat(x, w)))
            e["median_ci"] = ci(med)
        o["lead"][H] = e
    # ---- added later (plan addition 1): the road rule, baseline A only
    nr, _ = log.count(log.Kr, es, a - 120.0, a + G)
    rs = sil & (nr == 0)
    S2, A2, D2 = es[rs], a[rs], day[rs]
    n2 = len(S2)
    o["road"] = {"road_silent": int(n2), "road_silent_day": [n2 / nd] + ci(day_sums(day, nd, rs)[0][idx].mean(1))}
    for kd, K in (("any", log.Kr), ("collision", log.Kr_col)):
        o["road"][kd] = {}
        for H in HS + (90,):
            f = log.followed(K, S2, A2, G, H).astype(float)
            cn, cf = np.zeros(n2), np.zeros(n2)
            for sh in SHIFTS:
                a2 = A2 + sh * WEEK * 5.0
                ok = (a2 - 120.0 >= -180.0) & (a2 + 120.0 <= LOG_END) & log.silent(S2, a2, G)
                ok &= log.count(log.Kr, S2, a2 - 120.0, a2 + G)[0] == 0
                cn += ok
                cf += ok & log.followed(K, S2, a2, G, H)
            has = cn > 0
            e = {"n": int(n2), "followed": int(f.sum())}
            if n2:
                n_d, f_d = day_sums(D2, nd, np.ones(n2), f)
                e["share"] = [float(f.mean())] + ci(f_d[idx].sum(1) / np.maximum(n_d[idx].sum(1), 1e-9))
            if has.any():
                per = np.where(has, cf / np.maximum(cn, 1), 0.0)
                m_d, fo_d, b_d = day_sums(D2, nd, has, f * has, per)
                fo, b, m = fo_d[idx].sum(1), b_d[idx].sum(1), np.maximum(m_d[idx].sum(1), 1e-9)
                with np.errstate(divide="ignore", invalid="ignore"):
                    lift = fo / b
                lift[~np.isfinite(lift)] = np.nan
                obs, base = float(f[has].mean()), float(per[has].mean())
                e["A"] = {"alarms": int(has.sum()), "share": obs, "base": base, "base_ci": ci(b / m),
                          "diff": obs - base, "diff_ci": ci(fo / m - b / m),
                          "lift": obs / base if base > 0 else float("nan"), "lift_ci": ci(lift)}
            o["road"][kd][H] = e
    if save:
        np.savez(os.path.join(OUT, f"al_{c.span}_{save}.npz"), es=es, et=et, sil=sil, rs=rs, lead=lead, first=first,
                 r=r_al, hasA=hasA, hasB=hasB,
                 **{f"f{H}": fol["any"][H] for H in HS}, **{f"c{H}": fol["collision"][H] for H in HS},
                 w60=fol["wide_any"][60], w90=fol["wide_any"][90])
    return o


def quick(c, th, k, conf, G=5):
    """Grid: silent alarms and the share followed within 60 minutes (main and wide rule)."""
    keys = c.cd.alarms(th, k, conf)
    es, et = events(keys, c.T, c.sen, c.grp)
    a = 5.0 * (c.g0 + et + 1)
    sil = c.log.silent(es, a, G)
    S, A = es[sil], a[sil]
    f = c.log.followed(c.log.Kf, S, A, G, 60.0)
    fc = c.log.followed(c.log.Kg["collision"], S, A, G, 60.0)
    w = c.log.followed(c.log.Kw, S, A, G, 60.0)
    n = int(sil.sum())
    return {"th": float(th), "k": int(k), "conf": conf, "events": int(len(es)), "silent": n,
            "followed": int(f.sum()), "share": float(f.mean()) if n else float("nan"),
            "followed_col": int(fc.sum()), "followed_wide": int(w.sum()),
            "share_wide": float(w.mean()) if n else float("nan")}


def choose(grid, key_share, key_n):
    ok = [r for r in grid if r["silent"] >= MIN_SILENT]
    half = [r for r in ok if r[key_share] >= 0.5]
    if half:
        return dict(max(half, key=lambda r: r[key_n]), reached=True)
    return dict(max(ok, key=lambda r: r[key_share]), reached=False)


def run(span):
    fz_path = os.path.join(ROOT, "frozen_first.json")
    if span == "dec" and not os.path.exists(fz_path):
        raise SystemExit("December is computed only after frozen_first.json exists")
    t0 = time.time()
    c = Ctx(span)
    print("context", round(time.time() - t0), "s; candidate steps", len(c.cd.key), flush=True)
    levels = frozen_levels()
    out = {"span": span, "built": time.strftime("%Y-%m-%d %H:%M:%S"), "levels": {}, "grace": {}}
    if span == "nov" and not os.path.exists(fz_path):
        grid = []
        for name, (th, k, conf) in levels.items():
            grid.append(dict(quick(c, th, k, conf), name=name))
        for th in GRID_TH:
            for k in GRID_K:
                for conf in GRID_CONF:
                    grid.append(dict(quick(c, th, k, conf), name=f"g_{th:.3f}_{k}_{conf}"))
        op, opw = choose(grid, "share", "followed"), choose(grid, "share_wide", "followed_wide")
        fz = {"chosen_on": "1-30 November 2024", "rule": "plan.md section 7", "min_silent": MIN_SILENT,
              "levels": {n_: {"th": v[0], "k": v[1], "conf": v[2]} for n_, v in levels.items()},
              "op": op, "op_wide": opw, "frozen_at": time.strftime("%Y-%m-%d %H:%M:%S")}
        write_json(fz_path, fz)
        write_json(os.path.join(OUT, "grid_nov.json"), grid)
        print("op", op, "\nop_wide", opw, flush=True)
    fz = read_json(fz_path)
    levels = {n_: (v["th"], v["k"], v["conf"]) for n_, v in fz["levels"].items()}
    levels["op"] = (fz["op"]["th"], fz["op"]["k"], fz["op"]["conf"])
    levels["op_wide"] = (fz["op_wide"]["th"], fz["op_wide"]["k"], fz["op_wide"]["conf"])
    for name, (th, k, conf) in levels.items():
        out["levels"][name] = level_stats(c, th, k, conf, 5, True, save=name)
        out["grace"][name] = {G: level_stats(c, th, k, conf, G, False) for G in GS if G != 5}
        e = out["levels"][name]
        f = e["follow"]["any"][60]
        print(name, "events", e["events"], "silent", e["silent"], "followed60 %.3f" % f["share"][0],
              "A %.3f" % f.get("A", {}).get("base", float("nan")), "B %.3f" % f.get("B", {}).get("base", float("nan")),
              round(time.time() - t0), "s", flush=True)
        write_json(os.path.join(OUT, f"meas_{span}.json"), out)


if __name__ == "__main__":
    run(sys.argv[1])
