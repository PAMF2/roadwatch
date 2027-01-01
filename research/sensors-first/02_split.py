"""Same event or coincidence, and what the never-followed alarms are (plan.md section 6).

  python 02_split.py nov|dec      -> work/split_<span>.json, work/cases_<span>.md (series of the drawn cases)
"""
import os
import sys

import numpy as np
import pandas as pd

from lib import (OUT, SPANS, DAY, WEEK, T_ALL, KM, M, SLOW, Log, boot_idx, ci, near_pairs, read_json, road_pairs,
                 rows, sensors, write_json, write_text)

G = 5.0
SUB = ("farther along the same road (up to 15 km downstream), logged in the 2 hours before the alarm",
       "farther along the same road, logged in the hour after",
       "within 3 km on another road or direction or beyond 800 m, in the 2 hours after")
LEVELS = ("month", "p70", "op", "p80", "pc")
F_CLASSES = ("cannot tell", "head at the entry, fresh", "head at the entry, standing",
             "inside the queue of an incident already logged farther on",
             "inside a queue, head farther downstream, nothing logged there", "at the tail", "no slowdown at the place")
N_CLASSES = ("logged, but not at this place", "roadwork or closure in the log", "sensor fault: flat or impossible values",
             "sensor fault: one station alone", "weather or a wide slowdown", "tail of usual congestion", "brief dip",
             "sustained slowdown starting here, nothing logged", "other")


class Ser:
    def __init__(self, span):
        self.span = span
        self.g0, self.g1, _ = SPANS[span]
        self.gA = self.g0 - 4 * WEEK - 12
        self.gB = min(self.g1 + 24, T_ALL)
        self.gP = self.g0 - 12
        self.V = rows("V", self.gA, self.gB)
        self.PV = rows("PV", self.gP, self.gB)
        self.O = rows("O", self.gP, self.gB)

    def v(self, g, s):
        """Speed at absolute steps g (array or scalar) of station s; NaN outside the loaded range."""
        g = np.asarray(g)
        ok = (g >= self.gA) & (g < self.gB)
        return np.where(ok, self.V[np.clip(g - self.gA, 0, len(self.V) - 1), s], np.nan)

    def u(self, g, s):
        g = np.asarray(g)
        ok = (g >= self.gP) & (g < self.gB)
        return np.where(ok, self.PV[np.clip(g - self.gP, 0, len(self.PV) - 1), s], np.nan)

    def o(self, g, s):
        g = np.asarray(g)
        ok = (g >= self.gP) & (g < self.gB)
        return np.where(ok, self.O[np.clip(g - self.gP, 0, len(self.O) - 1), s], np.nan)

    def slow(self, g, s):
        with np.errstate(invalid="ignore"):
            return self.v(g, s) <= SLOW * self.u(g, s)

    def meas(self, g, s):
        return np.isfinite(self.v(g, s))

    def free(self, g, s):
        """Highest usual speed of the day of step g."""
        d0 = (g // DAY) * DAY
        x = self.PV[max(d0 - self.gP, 0):d0 + DAY - self.gP, s]
        return float(np.nanmax(x)) if np.isfinite(x).any() else float("nan")


def district_slow(ser, sen):
    """Share of each district's measuring stations that are slow, per step of the span: (T, districts)."""
    T = ser.g1 - ser.g0
    ds = np.sort(sen.district.unique())
    out = np.zeros((T, len(ds)), np.float32)
    for a in range(0, T, DAY):
        v = ser.V[ser.g0 - ser.gA + a:ser.g0 - ser.gA + a + DAY]
        u = ser.PV[ser.g0 - ser.gP + a:ser.g0 - ser.gP + a + DAY]
        with np.errstate(invalid="ignore"):
            sl, ms = v <= SLOW * u, np.isfinite(v) & np.isfinite(u)
        for j, d in enumerate(ds):
            m = sen.district.values == d
            out[a:a + DAY, j] = sl[:, m].sum(1) / np.maximum(ms[:, m].sum(1), 1)
    return ds, out


class Geo:
    def __init__(self, sen, log):
        self.sen, self.log = sen, log
        self.way = np.where(np.isin(sen["dir"].values, ("N", "E")), 1.0, -1.0)
        self.pos = sen.abs_pm.values * self.way                          # miles along the direction of travel
        self.chain = {}
        self.where = np.zeros(len(sen), np.int64)
        for key, idx in sen.groupby(["fwy", "dir"]).indices.items():
            o = idx[np.argsort(self.pos[idx])]
            self.chain[key] = o
        inc = log.inc
        t = inc.tmin.values
        ri, rs = road_pairs(inc, sen, 1.0, 15.0)
        self.Kr15 = np.sort(rs * M + t[ri] + 1000.0)
        pm_i = inc.abs_pm.values[ri] * self.way[rs]
        far = (pm_i - self.pos[rs]) * KM > 3.0                           # 3 to 15 km downstream
        self.Kfar = np.sort(rs[far] * M + t[ri[far]] + 1000.0)
        rw = inc[inc.grp.isin(("roadwork", "closure"))].reset_index(drop=True)
        ii, ss, _ = near_pairs(rw, sen, 10000.0)
        ok = rw.fwy.values[ii] == sen.fwy.values[ss]
        self.Krw = np.sort(ss[ok] * M + rw.tmin.values[ii[ok]] + 1000.0)
        we = inc[inc.grp == "weather"].reset_index(drop=True)
        ii, ss, _ = near_pairs(we, sen, 25000.0)
        self.Kwe = np.sort(ss * M + we.tmin.values[ii] + 1000.0)

    def sides(self, ser, s, g, x_e):
        """Nearest measuring station on the upstream side and on the downstream side of postmile position x_e."""
        ch = self.chain[(self.sen.fwy.values[s], self.sen["dir"].values[s])]
        p = self.pos[ch]
        ms = ser.meas(g, ch)
        up = ch[(p >= x_e - 3.0) & (p <= x_e + 0.15) & ms]
        dn = ch[(p > x_e + 0.15) & (p <= x_e + 3.0) & ms]
        return (int(up[-1]) if len(up) else -1), (int(dn[0]) if len(dn) else -1)


def followed_class(ser, geo, s, t, j):
    """Class of one followed alarm (station s, step t in the span, first entry = incident row j)."""
    inc = geo.log.inc
    g = ser.g0 + t
    a = 5.0 * (g + 1)
    x_e = inc.abs_pm.values[j] * geo.way[s]
    up, dn = geo.sides(ser, s, g, x_e)
    info = {"up": up, "dn": dn, "x_e": float(x_e)}
    if up < 0 or dn < 0:
        return 0, info
    su, sd = bool(ser.slow(g, up)), bool(ser.slow(g, dn))
    info.update(up_slow=su, dn_slow=sd)
    if su and not sd:
        fresh = bool(ser.meas(g - 6, up)) and not bool(ser.slow(g - 6, up))
        return (1 if fresh else 2), info
    if su and sd:
        n, _ = geo.log.count(geo.Kfar, [s], a - 120.0, a)
        return (3 if n[0] > 0 else 4), info
    if sd:
        return 5, info
    return 6, info


def never_class(ser, geo, s, t, dslow_now, dthr):
    sen, log = geo.sen, geo.log
    g = ser.g0 + t
    a = 5.0 * (g + 1)
    one = [s]
    if log.count(log.K3, one, a + G, a + 120.0, lo_open=True)[0][0] or log.count(geo.Kr15, one, a - 120.0, a + 60.0)[0][0]:
        return 0
    if log.count(geo.Krw, one, a - 360.0, a + 120.0)[0][0]:
        return 1
    w = np.arange(g - 3, g + 7)
    v = ser.v(w, s)
    run = best = 1
    for i in range(1, len(v)):
        run = run + 1 if np.isfinite(v[i]) and v[i] == v[i - 1] else 1
        best = max(best, run)
    v0, o0 = float(ser.v(g, s)), float(ser.o(g, s))
    if best >= 4 or (np.isfinite(v0) and v0 <= 5.0 and np.isfinite(o0) and o0 <= 0.02):
        return 2
    up1, dn1 = int(sen.up1.values[s]), int(sen.dn1.values[s])
    if up1 >= 0 and dn1 >= 0:
        alone = True
        for nb in (up1, dn1):
            x, ref = ser.v(np.arange(g, g + 3), nb), float(ser.v(g - 3, nb))
            if not (np.isfinite(x).all() and np.isfinite(ref)) or ser.slow(np.arange(g, g + 3), nb).any() \
                    or (np.abs(x - ref) >= 5.0).any():
                alone = False
        if alone:
            return 3
    if log.count(geo.Kwe, one, a - 180.0, a + 60.0)[0][0] or dslow_now > dthr:
        return 4
    free = ser.free(g, s)
    if np.isfinite(free):
        rec = seen = 0
        for k in (1, 2, 3, 4):
            x = ser.v(np.arange(g - k * WEEK - 2, g - k * WEEK + 3), s)
            if np.isfinite(x).any():
                seen += 1
                rec += bool(np.nanmin(x) <= SLOW * free)
        u0 = float(ser.u(g, s))
        if rec >= 3 or (np.isfinite(u0) and u0 <= SLOW * free):
            return 5
    if dn1 >= 0 and bool(ser.slow(g - 3, dn1)):
        return 5
    nx = np.arange(g + 1, g + 4)
    with np.errstate(invalid="ignore"):
        if (ser.v(nx, s) >= 0.9 * ser.u(nx, s)).any():
            return 6
    if ser.slow(np.arange(g + 1, g + 7), s).sum() >= 4 and dn1 >= 0 and bool(ser.meas(g, dn1)) and not bool(ser.slow(g, dn1)):
        return 7
    return 8


def shares(cls, day, names, nd, idx):
    k = len(names)
    per = np.zeros((nd, k))
    np.add.at(per, (day, cls), 1)
    tot = per.sum()
    b = per[idx].sum(1)                                            # (NBOOT, k)
    bt = np.maximum(b.sum(1, keepdims=True), 1e-9)
    return {"n": int(tot), "classes": {nm: {"n": int(per[:, j].sum()), "share": [float(per[:, j].sum() / max(tot, 1))] +
                                            ci(b[:, j] / bt[:, 0])} for j, nm in enumerate(names)}}


def fmt(x, d=0):
    return " ".join("." if not np.isfinite(v) else f"{v:.{d}f}" for v in x)


def case_text(ser, geo, s, t, j, cls, info, lead):
    sen, inc = geo.sen, geo.log.inc
    g = ser.g0 + t
    w = np.arange(g - 6, g + 13)
    when = pd.Timestamp("2024-09-01") + pd.Timedelta(minutes=5.0 * (g + 1))
    off = (info["x_e"] - geo.pos[s]) * KM
    L = [f"### {when:%a %d %b %H:%M}, route {sen.fwy.values[s]} {sen['dir'].values[s]}, sensor {sen.id.values[s]} "
         f"(district {sen.district.values[s]})",
         f"- entry: `{inc.desc.values[j]}` logged +{lead:.0f} min, {abs(off):.1f} km "
         f"{'downstream' if off > 0 else 'upstream'} of the sensor; log open {inc.duration.values[j]} min",
         f"- rule class: **{F_CLASSES[cls]}**",
         f"- alarm sensor speed -30..+60: {fmt(ser.v(w, s))}",
         f"- usual:                       {fmt(ser.u(w, s))}",
         f"- occupancy x100:              {fmt(100 * ser.o(w, s))}"]
    for nm, c in (("upstream side of the entry", info["up"]), ("downstream side of the entry", info["dn"])):
        if c >= 0 and c != s:
            L.append(f"- {nm} ({(geo.pos[c] - info['x_e']) * KM:+.1f} km from it): {fmt(ser.v(w, c))} | usual now "
                     f"{float(ser.u(g, c)):.0f}")
        elif c == s:
            L.append(f"- {nm}: the alarm sensor itself")
        else:
            L.append(f"- {nm}: no measuring station within 3 miles")
    return "\n".join(L) + "\n"


def run(span):
    sen = sensors()
    log = Log(sen)
    ser = Ser(span)
    geo = Geo(sen, log)
    T = ser.g1 - ser.g0
    nd = T // DAY
    idx = boot_idx(nd)
    ds, dsl = district_slow(ser, sen)
    thr_path = os.path.join(OUT, "district_p95_nov.json")
    if span == "nov":
        write_json(thr_path, {int(d): float(np.percentile(dsl[:, j], 95)) for j, d in enumerate(ds)})
    thr = {int(k): v for k, v in read_json(thr_path).items()}
    dcol = {int(d): j for j, d in enumerate(ds)}
    out = {"span": span, "followed": {}, "never": {}}
    cases = []
    for lv in LEVELS:
        z = np.load(os.path.join(OUT, f"al_{span}_{lv}.npz"))
        sil = z["sil"]
        es, et = z["es"][sil], z["et"][sil]
        lead, first, f60, f120 = z["lead"], z["first"], z["f60"], z["f120"]
        day = et // DAY
        # ---- followed within 60 minutes
        fi = np.nonzero(f60)[0]
        cls, infos = [], []
        for i in fi:
            c_, info = followed_class(ser, geo, int(es[i]), int(et[i]), int(first[i]))
            cls.append(c_)
            infos.append(info)
        cls = np.array(cls, np.int64)
        out["followed"][lv] = shares(cls, day[fi], F_CLASSES, nd, idx) if len(fi) else {"n": 0}
        if len(fi):
            g = ser.g0 + et[fi]
            out["followed"][lv]["alarm_station_slow"] = float(np.mean([bool(ser.slow(int(gg), int(s))) for gg, s in zip(g, es[fi])]))
            out["followed"][lv]["entry_downstream_of_sensor"] = float(np.mean([info["x_e"] > geo.pos[int(s)] for info, s in zip(infos, es[fi])]))
        if lv == "month":
            pick = np.sort(np.random.default_rng(1).permutation(len(fi))[:30])
            for p in pick:
                i = fi[p]
                cases.append(case_text(ser, geo, int(es[i]), int(et[i]), int(first[i]), int(cls[p]), infos[p], lead[i]))
        # ---- never followed within 120 minutes
        ni = np.nonzero(~f120)[0]
        nc = np.array([never_class(ser, geo, int(es[i]), int(et[i]),
                                   float(dsl[int(et[i]), dcol[int(sen.district.values[es[i]])]]),
                                   thr[int(sen.district.values[es[i]])]) for i in ni], np.int64)
        out["never"][lv] = shares(nc, day[ni], N_CLASSES, nd, idx) if len(ni) else {"n": 0}
        out["never"][lv]["silent"] = int(len(es))
        # added later (description inside class 1): where and when the other entry is
        sub = []
        for i in ni[nc == 0]:
            s1, a1 = [int(es[i])], 5.0 * (ser.g0 + int(et[i]) + 1)
            if log.count(geo.Kr15, s1, a1 - 120.0, a1)[0][0]:
                sub.append(0)
            elif log.count(geo.Kr15, s1, a1, a1 + 60.0, lo_open=True)[0][0]:
                sub.append(1)
            else:
                sub.append(2)
        if sub:
            e = shares(np.array(sub, np.int64), day[ni[nc == 0]], SUB, nd, idx)
            tot = max(len(ni), 1)
            out["never"][lv]["logged_elsewhere"] = {nm: {"n": c["n"], "share_of_never": c["n"] / tot}
                                                    for nm, c in e["classes"].items()}
        print(lv, "followed", len(fi), "never", len(ni), flush=True)
    write_json(os.path.join(OUT, f"split_{span}.json"), out)
    write_text(os.path.join(OUT, f"cases_{span}.md"), "\n".join(cases))


if __name__ == "__main__":
    run(sys.argv[1])
