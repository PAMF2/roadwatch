"""All hypothesis tables for one period. Usage: python h_all.py disc|conf   -> tables_<period>.json
Discovery also writes frozen_disc.json (cut points and station lists used by confirmation)."""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial import cKDTree

import hl
from hl import W, ROOT, NDAYS, coll, alarms, expo, daily, boot, pval, share_row, diff2, ratio

per = sys.argv[1]
FZ_PATH = os.path.join(ROOT, "frozen_disc.json")
FZ = {} if per == "disc" else __import__("json").load(open(FZ_PATH))
OUT = {}
LEV = "week"


def xyz(lat, lon):
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return 6371000.0 * np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)


def put(h, base, title, groups=None, primary=None, secondary=None, note=None, role="primary"):
    OUT.setdefault(h, {})[base] = {"title": title, "groups": groups or [], "primary": primary, "secondary": secondary or [],
                                   "note": note, "role": role}
    p = primary or {}
    print(f"{h} {base} [{role}] {p.get('label', '')}: {p.get('est', float('nan')):.4f} "
          f"({p.get('lo', float('nan')):.4f} to {p.get('hi', float('nan')):.4f}) p={p.get('p', float('nan')):.2g}", flush=True)


STA_A = pd.read_csv("../2026-crash-reports/work/stations.csv")
SEN_B = pd.read_csv("../2024-dispatch-log/work/sensors.csv")
INC_B = pd.read_csv("../2024-dispatch-log/work/incidents.csv")
G0_B = {"disc": (30 + 31) * 288, "conf": (30 + 31 + 30) * 288}[per]

for base in ("B", "A"):
    D = NDAYS[(base, per)]
    c = coll(base, per)
    y = c["det_" + LEV].values.astype(float)
    dy = c.dayi.values
    al = alarms(base, per, LEV)
    ex = expo(base, per)
    ad = al["dayi"]
    fa = al["clear"].astype(float)
    tot_fa, tot_clear = fa.sum(), ex["clear_day"].sum()
    print(f"== {base} {per}: collisions {len(c)}, found {y.mean():.4f}, weekly alarms {len(fa)}, "
          f"false {int(tot_fa)}, rate {tot_fa / tot_clear:.4f}", flush=True)

    # ---------------- H1 traffic state
    st = c.state.values
    g = [share_row(hl.STATES[k], dy, D, y, st == k, {"no_skill": float(np.nanmean(c["base_" + LEV].values[st == k])),
                                                     "found_day": float(c.det_day.values[st == k].mean()),
                                                     "found_month": float(c.det_month.values[st == k].mean())})
         for k in range(4)]
    sec = [diff2(dy, D, y, st == 2, st == 1, "dense minus free"), diff2(dy, D, y, st == 2, st == 0, "dense minus sparse"),
           diff2(dy, D, y, st == 2, st == 3, "dense minus congested"), diff2(dy, D, y, st == 1, st == 0, "free minus sparse"),
           diff2(dy, D, y - np.nan_to_num(c["base_" + LEV].values), st == 2, np.isin(st, [0, 1, 3]),
                 "dense minus other states, found share above no-skill")]
    put("H1", base, "traffic state before the crash", g, diff2(dy, D, y, st == 2, np.isin(st, [0, 1, 3]), "dense minus other states"),
        sec, role="primary" if base == "B" else "secondary")

    # ---------------- H2 severity
    if base == "B":
        ds = c.desc.fillna("")
        amb, noinj, unk, hr = ds.str.startswith("1179").values, ds.str.startswith("1182").values, ds.str.startswith("1183").values, ds.str.startswith("2000").values
        g = [share_row(n_, dy, D, y, m) for n_, m in (("1179 ambulance en route", amb), ("1183 unknown injury", unk),
                                                      ("1182 no injury", noinj), ("hit and run", hr))]
        dur = c.duration.values
        if per == "disc":
            FZ["B_dur_terc"] = [float(x) for x in np.nanpercentile(dur, [33.33, 66.67])]
        q1, q2 = FZ["B_dur_terc"]
        g += [share_row(f"duration <= {q1:.0f} min", dy, D, y, dur <= q1), share_row(f"duration {q1:.0f}-{q2:.0f} min", dy, D, y, (dur > q1) & (dur <= q2)),
              share_row(f"duration > {q2:.0f} min", dy, D, y, dur > q2), share_row("SIG alert or traffic break near, after", dy, D, y, c.sig.values == 1),
              share_row("no SIG alert or break", dy, D, y, c.sig.values == 0)]
        sec = [diff2(dy, D, y, dur > q2, dur <= q1, "longest third of durations minus shortest"),
               diff2(dy, D, y, c.sig.values == 1, c.sig.values == 0, "SIG alert or break minus none"),
               diff2(dy, D, y, amb, ~amb, "ambulance en route minus all other collisions")]
        put("H2", base, "severity", g, diff2(dy, D, y, amb, noinj, "ambulance en route minus no injury"), sec)
    else:
        sev = (c.inj.fillna(0).values + c.killed.fillna(0).values) > 0
        tow = c.tow.values == 1
        hrn = c.hitrun.fillna("").isin(["M", "F"]).values
        g = [share_row("injured or killed", dy, D, y, sev), share_row("no injury", dy, D, y, ~sev), share_row("tow away", dy, D, y, tow),
             share_row("no tow", dy, D, y, ~tow), share_row("hit and run", dy, D, y, hrn), share_row("not hit and run", dy, D, y, ~hrn),
             share_row("injury and tow away", dy, D, y, sev & tow), share_row("neither", dy, D, y, ~sev & ~tow)]
        sec = [diff2(dy, D, y, tow, ~tow, "tow away minus no tow"), diff2(dy, D, y, hrn, ~hrn, "hit and run minus not"),
               diff2(dy, D, y, sev & tow, ~sev & ~tow, "injury and tow minus neither")]
        put("H2", base, "severity", g, diff2(dy, D, y, sev, ~sev, "injured or killed minus none"), sec, role="secondary")

    # ---------------- H3 distance
    x = c.dist.values
    bins = [(0, 200), (200, 400), (400, 600), (600, 800.01)]
    g = [share_row(f"{a}-{int(b)} m", dy, D, y, (x >= a) & (x < b)) for a, b in bins]
    dl = daily(dy, D, np.ones(len(x)), x, y, x * y, x * x)

    def slope(s):
        n, sx, sy, sxy, sxx = s.T
        return 100.0 * (sxy - sx * sy / n) / (sxx - sx * sx / n)          # points... share per 100 m
    est, lo, hi, b = boot(dl, slope)
    prim = {"label": "slope of found share per 100 m (0-800 m)", "est": est, "lo": lo, "hi": hi, "p": pval(est, b, D - 1), "unit": "share per 100 m"}
    sec = [diff2(dy, D, y, x < 200, x >= 600, "0-200 m minus 600-800 m")]
    if base == "A":
        f = pd.read_csv(os.path.join(W, f"A_{hl.SPAN[per]}_far.csv"))
        fd = (f.day - hl.DAY0_A[per]).values
        for a, b_ in ((800, 1500), (1500, 3000)):
            g.append(share_row(f"{a}-{b_} m (nearest measuring station of the route; outside the 800 m rule)", fd, D,
                               f.det_week.values, (f.dist >= a) & (f.dist < b_)))
        allx = np.r_[x, f.dist.values]
        ally = np.r_[y, f.det_week.values]
        alld = np.r_[dy, fd]
        dl2 = daily(alld, D, np.ones(len(allx)), allx, ally, allx * ally, allx * allx)
        e2, l2, h2, b2 = boot(dl2, slope)
        sec.append({"label": "slope per 100 m over 0-3000 m", "est": e2, "lo": l2, "hi": h2, "p": pval(e2, b2, D - 1), "unit": "share per 100 m"})
    put("H3", base, "distance to the nearest measuring station", g, prim, sec, role="primary" if base == "B" else "secondary")

    # ---------------- H4 lanes / road type
    if base == "A":
        ln = c.lanes.values
        g = [share_row(f"{k} lanes", dy, D, y, ln == k) for k in (2, 3, 4, 5)] + [share_row("6+ lanes", dy, D, y, ln >= 6)]
        put("H4", base, "lanes at the nearest station", g, diff2(dy, D, y, ln >= 4, (ln >= 2) & (ln <= 3), "4+ lanes minus 2-3 lanes"),
            [diff2(dy, D, y, ln >= 5, ln <= 3, "5+ lanes minus up to 3")])
    else:
        meta = pd.read_csv("../2024-dispatch-log/data/sensor_meta_feature.csv", sep="\t", usecols=["station_id", "Population", "Road Width", "Lane Width"])
        meta = meta.drop_duplicates("station_id").set_index("station_id")
        sid = SEN_B.id.values[c.nearest.values]
        pop = meta.Population.reindex(sid).fillna("").values
        rw = pd.to_numeric(meta["Road Width"].reindex(sid).astype(str).str.extract(r"([\d.]+)")[0], errors="coerce").values
        lw = pd.to_numeric(meta["Lane Width"].reindex(sid).astype(str).str.extract(r"([\d.]+)")[0], errors="coerce").values
        with np.errstate(invalid="ignore", divide="ignore"):
            ln = np.round(rw / lw)
        urb = pop == "Urbanized"
        g = [share_row("urbanized", dy, D, y, urb), share_row("not urbanized (" + ", ".join(sorted(set(pop[~urb]))[:4]) + ")", dy, D, y, ~urb),
             share_row("road width / lane width <= 3", dy, D, y, ln <= 3), share_row("road width / lane width >= 4", dy, D, y, ln >= 4)]
        put("H4", base, "road type", g, diff2(dy, D, y, urb, ~urb, "urbanized minus not"),
            [diff2(dy, D, y, ln >= 4, ln <= 3, "4+ lanes (width ratio) minus up to 3")], role="secondary")

    # ---------------- H5 clock
    ru, sun = c.rush.values == 1, c.daylight.values == 1
    hour = (c.trel.values % 1440) // 60
    g = [share_row("rush hour", dy, D, y, ru, {"no_skill": float(np.nanmean(c["base_" + LEV].values[ru]))}),
         share_row("other hours", dy, D, y, ~ru, {"no_skill": float(np.nanmean(c["base_" + LEV].values[~ru]))}),
         share_row("daylight", dy, D, y, sun), share_row("night", dy, D, y, ~sun)]
    g += [share_row(f"{a:02d}-{b_:02d} h", dy, D, y, (hour >= a) & (hour < b_)) for a, b_ in ((0, 5), (5, 10), (10, 15), (15, 19), (19, 24))]
    put("H5", base, "clock", g, diff2(dy, D, y, ru, ~ru, "rush hour minus other hours"),
        [diff2(dy, D, y, sun, ~sun, "daylight minus night"),
         diff2(dy, D, y - np.nan_to_num(c["base_" + LEV].values), ru, ~ru, "rush minus other, found share above no-skill")],
        role="primary" if base == "B" else "secondary")

    # ---------------- H6 weather
    cell_of, wetf, wet, off = hl.wet_lookup(base, per)
    S_ = SEN_B if base == "B" else STA_A
    scell = cell_of(S_.lat.values, S_.lon.values)                       # per station row
    a_wet = wetf(scell[al["s"]], al["trel"])
    clear = np.load(os.path.join(W, f"{base}_{hl.SPAN[per]}_clear.npy"))
    cols = ex["cidx"] if base == "A" else np.arange(len(SEN_B))
    wet_days = np.zeros(D)
    for d_ in range(D):
        wh = wet[:, off + d_ * 24:off + (d_ + 1) * 24]                  # [cells, 24]
        wm = np.where(scell[cols][None, :] >= 0, wh.T[:, np.maximum(scell[cols], 0)], False)   # [24, stations]
        wet_days[d_] = (clear[d_ * 288:(d_ + 1) * 288].reshape(24, 12, -1).sum(1) * wm).sum() / 288.0
    del clear
    dl = np.stack([np.bincount(ad[a_wet], fa[a_wet], minlength=D)[:D], wet_days,
                   np.bincount(ad[~a_wet], fa[~a_wet], minlength=D)[:D], ex["clear_day"] - wet_days], 1)
    prim = ratio(dl, "false-alarm rate, wet hours / dry hours", D)
    c_wet = wetf(scell[c.nearest.values], (c.trel.values // 5).astype(int))
    g = [share_row("collisions in wet hours (archive rain)", dy, D, y, c_wet), share_row("collisions in dry hours", dy, D, y, ~c_wet)]
    sec = [diff2(dy, D, y, c_wet, ~c_wet, "found share, wet minus dry (archive rain)")]
    if base == "A":
        rw_ = (c.weather.fillna("") == "RAINING").values | (c.surface.fillna("") == "B").values
        g += [share_row("report: raining or wet surface", dy, D, y, rw_), share_row("report: dry", dy, D, y, ~rw_)]
        sec.append(diff2(dy, D, y, rw_, ~rw_, "found share, report wet minus dry"))
    put("H6", base, "weather", g, prim, sec, note=f"wet share of clear station time {wet_days.sum() / ex['clear_day'].sum():.3f}",
        role="primary" if base == "B" else "secondary")

    # ---------------- H7 type, H8 clock (A only)
    if base == "A":
        ct = c.ctype.fillna("").values
        g = [share_row(k.lower(), dy, D, y, ct == k) for k in ("REAR END", "SIDE SWIPE", "HIT OBJECT", "BROADSIDE", "OVERTURNED")]
        put("H7", base, "collision type", g, diff2(dy, D, y, ct == "REAR END", ct == "HIT OBJECT", "rear end minus hit object"),
            [diff2(dy, D, y, ct == "REAR END", ct == "SIDE SWIPE", "rear end minus sideswipe"),
             diff2(dy, D, y, ct == "SIDE SWIPE", ct == "HIT OBJECT", "sideswipe minus hit object")])
        # H8: windows anchored on the two clocks
        z = np.load("../2026-crash-reports/work/pairs.npz")
        loc = np.full(len(STA_A), -1)
        loc[ex["cidx"]] = np.arange(len(ex["cidx"]))
        row = pd.Series(np.arange(len(c)), index=c.ci.values)
        keep = np.isin(z["ci"], c.ci.values) & (loc[z["si"]] >= 0)
        pr, ps_ = row.reindex(z["ci"][keep]).values, loc[z["si"]][keep]
        meas = np.load(os.path.join(W, f"A_{hl.SPAN[per]}_meas.npy"))
        nT = meas.shape[0]
        on = np.zeros(meas.shape, bool)
        on[al["trel"], al["sl"]] = True
        scm = np.full(meas.shape, -np.inf, np.float32)
        scm[al["trel"], al["sl"]] = al["score"]
        tn = c.tnmin.values - hl.DAY0_A[per] * 1440.0
        tc = c.trel.values

        def anchored(t_anchor):
            ta = t_anchor[pr]
            lo = np.ceil((ta - 5) / 5.0) - 1
            hi = np.floor((ta + 30) / 5.0) - 1
            Wn = lo[:, None] + np.arange(8)[None]
            ok = (Wn <= hi[:, None]) & (Wn >= 0) & (Wn < nT) & np.isfinite(ta)[:, None]
            Wc = np.clip(np.nan_to_num(Wn), 0, nT - 1).astype(int)
            valid = (meas[Wc, ps_[:, None]] & ok).sum(1) >= 4
            hit = (on[Wc, ps_[:, None]] & ok).any(1) & valid
            return np.bincount(pr, hit, minlength=len(c)) > 0, np.bincount(pr, valid, minlength=len(c)) > 0
        d_rec, v_rec = anchored(tc)
        d_not, v_not = anchored(tn)
        both = v_rec & v_not & np.isfinite(tn) & (np.abs(tn - tc) <= 180)
        dl = daily(dy[both], D, d_not[both], d_rec[both], np.ones(both.sum()))
        est, lo, hi, b = boot(dl, lambda s: (s[:, 0] - s[:, 1]) / s[:, 2])
        prim = {"label": "found share, window on the notification time minus window on the recorded time (paired)", "est": est, "lo": lo,
                "hi": hi, "p": pval(est, b, D - 1), "unit": "pts", "n1": int(both.sum())}
        # spread of the strongest weekly alarm within +-60 min of the recorded time, against each clock
        tcp = tc[pr]
        best_s, best_t = np.full(len(c), -np.inf), np.full(len(c), np.nan)
        for l in range(-13, 12):
            w = np.floor(tcp / 5.0).astype(int) + l
            okk = (w >= 0) & (w < nT)
            s_ = np.where(okk, scm[np.clip(w, 0, nT - 1), ps_], -np.inf)
            for i_ in np.nonzero(s_ > best_s[pr])[0]:
                if s_[i_] > best_s[pr[i_]]:
                    best_s[pr[i_]], best_t[pr[i_]] = s_[i_], (w[i_] + 1) * 5.0
        hv = np.isfinite(best_t) & both
        dr, dn_ = best_t[hv] - tc[hv], best_t[hv] - tn[hv]
        iqr = lambda v: float(np.subtract(*np.percentile(v, [75, 25])))
        lag = (tn - tc)[both]
        g = [share_row("window on the recorded time", dy, D, d_rec, both), share_row("window on the notification time", dy, D, d_not, both)]
        sec = [{"label": f"strongest alarm within 60 min (n={int(hv.sum())}): alarm minus recorded time, median / IQR / MAD",
                "est": float(np.median(dr)), "lo": iqr(dr), "hi": float(np.median(np.abs(dr - np.median(dr)))), "unit": "min"},
               {"label": "same, alarm minus notification time, median / IQR / MAD", "est": float(np.median(dn_)), "lo": iqr(dn_),
                "hi": float(np.median(np.abs(dn_ - np.median(dn_)))), "unit": "min"},
               {"label": "notification minus recorded time: quartiles 25 / 50 / 75", "est": float(np.percentile(lag, 50)),
                "lo": float(np.percentile(lag, 25)), "hi": float(np.percentile(lag, 75)), "unit": "min"}]
        put("H8", base, "notification time as the clock", g, prim, sec,
            note=f"collisions with a notification time within 3 h of the recorded time and both windows measurable: {int(both.sum())} of {len(c)}; "
                 f"notification earlier than recorded: {float((lag < 0).mean()):.3f}, equal: {float((lag == 0).mean()):.3f}")
        del meas, on, scm

    # ---------------- H9 station identity
    key = "sl" if base == "A" else "s"
    ns_ = len(ex["clear_sta"])
    fa_sta = np.bincount(al[key][al["clear"]], minlength=ns_).astype(float)
    cs = ex["clear_sta"]
    has = cs > 0
    gid = ex["cidx"] if base == "A" else np.arange(ns_)                 # stable station id across periods
    if per == "disc":
        rate = np.where(has, fa_sta / np.maximum(cs, 1e-9), 0)
        order = np.lexsort((-rate, -fa_sta))
        order = order[has[order]]
        ntop = int(round(0.05 * has.sum()))
        FZ[f"{base}_worst5"] = gid[order[:ntop]].tolist()
        FZ[f"{base}_rank"] = gid[order].tolist()
        FZ[f"{base}_fa_disc"] = {int(k): float(v) for k, v in zip(gid[order[:ntop]], fa_sta[order[:ntop]])}
        # split-half persistence inside discovery
        h1 = ad < D // 2
        f1 = np.bincount(al[key][al["clear"] & h1], minlength=ns_)
        o1 = np.argsort(-f1, kind="stable")[:ntop]
        top = np.zeros(ns_, bool)
        top[o1] = True
        note = f"split-half inside discovery: worst 5% of the first {D // 2} days give {top[al[key][al['clear'] & ~h1]].mean():.3f} of the false alarms of the other days"
    else:
        top = np.isin(gid, FZ[f"{base}_worst5"])
        note = None
    a_top = top[al[key]]
    dl = daily(ad, D, fa * a_top, fa)
    exp_share = float(cs[top].sum() / cs.sum())
    est, lo, hi, b = boot(dl, lambda s: s[:, 0] / s[:, 1])
    srt = np.sort(fa_sta[has])[::-1]
    cum = np.cumsum(srt) / max(srt.sum(), 1)
    q = lambda f_: float(cum[max(int(round(f_ * len(srt))) - 1, 0)])
    g = [{"group": "worst 5% of discovery" + (" (same period: optimistic)" if per == "disc" else ""), "n": int(top.sum()), "share": est, "lo": lo, "hi": hi,
          "extra": f"their share of clear station-days {exp_share:.3f}; rate {fa[a_top].sum() / max(cs[top].sum(), 1e-9):.3f} against {fa[~a_top].sum() / cs[~top].sum():.3f} per day elsewhere"},
         {"group": "same-period concentration: top 1% / 5% / 10% / 20% of stations", "n": int(has.sum()), "share": q(0.05), "lo": q(0.01), "hi": q(0.10),
          "extra": f"top 20%: {q(0.20):.3f}; stations with no false alarm: {float((fa_sta[has] == 0).mean()):.3f}"}]
    put("H9", base, "station identity", g, {"label": "share of false alarms from the discovery worst 5% of stations", "est": est, "lo": lo, "hi": hi,
                                           "p": pval(est, b, D - 1, exp_share), "unit": "share", "null": exp_share}, note=note,
        role="primary" if base == "A" else "secondary")
    if per == "conf":
        rk = pd.Series(np.arange(len(FZ[f"{base}_rank"])), index=FZ[f"{base}_rank"]).reindex(gid).values
        o_ = np.argsort(np.where(np.isfinite(rk), rk, 1e9), kind="stable")
        o_ = o_[has[o_]]
        np.savez(os.path.join(W, f"{base}_conc.npz"), same=cum, oos=np.cumsum(fa_sta[o_]) / fa_sta[o_].sum(),
                 expo=np.cumsum(cs[o_]) / cs[o_].sum())

    # ---------------- H10 bottleneck hours
    bt = al["bott"].astype(bool)
    dl = np.stack([np.bincount(ad[bt], fa[bt], minlength=D)[:D], ex["clear_bott"],
                   np.bincount(ad[~bt], fa[~bt], minlength=D)[:D], ex["clear_day"] - ex["clear_bott"]], 1)
    cb = c.bott.values == 1
    put("H10", base, "recurring bottleneck hours", [share_row("collisions in a bottleneck hour: found share", dy, D, y, cb),
                                                     share_row("collisions elsewhere: found share", dy, D, y, ~cb)],
        ratio(dl, "false-alarm rate, bottleneck hours / elsewhere", D),
        note=f"bottleneck hours are {ex['clear_bott'].sum() / ex['clear_day'].sum():.3f} of clear station time and hold {fa[bt].sum() / fa.sum():.3f} of the false alarms",
        role="primary" if base == "A" else "secondary")

    # ---------------- H12 holidays
    wd = (hl.WD0[(base, per)] + np.arange(D)) % 7
    hol = np.isin(np.arange(D), hl.HOLI[(base, per)])
    fad = np.bincount(ad, fa, minlength=D)[:D]
    if hol.any():
        use = hol | (wd < 5)
        dl = np.stack([fad * hol, ex["clear_day"] * hol, fad * (~hol), ex["clear_day"] * (~hol)], 1)[use]
        prim = ratio(dl, "false-alarm rate, holiday days / other weekdays", D if base == "B" else D, strata=hol[use].astype(int))
        prim["p"] = pval(prim["est"], boot(dl, lambda s: (s[:, 0] / s[:, 1]) / (s[:, 2] / s[:, 3]), strata=hol[use].astype(int))[3],
                         int(use.sum()) - 2, 1.0, log=True)
        ch, cw = np.isin(dy, np.nonzero(hol)[0]), np.isin(dy, np.nonzero(~hol & (wd < 5))[0])
        g = [share_row("collisions on holiday days: found share", dy, D, y, ch), share_row("collisions on other weekdays: found share", dy, D, y, cw)]
        g += [{"group": f"day {d_ + 1} of the period ({'holiday' if hol[d_] else 'weekday' if wd[d_] < 5 else 'weekend'})", "n": int(fad[d_]),
               "share": float(fad[d_] / ex["clear_day"][d_]), "lo": np.nan, "hi": np.nan} for d_ in np.nonzero(hol)[0]]
        g.append({"group": "weekend days (rate)", "n": int(fad[wd >= 5].sum()), "share": float(fad[(wd >= 5) & ~hol].sum() / ex["clear_day"][(wd >= 5) & ~hol].sum()), "lo": np.nan, "hi": np.nan})
        put("H12", base, "holidays", g, prim, role="primary" if base == "B" else "secondary")
    else:
        put("H12", base, "holidays", [], None, note="no holiday in this period", role="secondary")

    # ---------------- H13 sensor health (A), neighbours disagree (both)
    strict = al["strict"].astype(float)
    hasnb = al["has_dn"] | al["has_up"]
    lone = hasnb & ~al["nb_slow_now"]
    with_ = hasnb & al["nb_slow_now"]
    dl = np.concatenate([daily(ad[lone], D, strict[lone], np.ones(lone.sum())), daily(ad[with_], D, strict[with_], np.ones(with_.sum()))], 1)
    sec = [ratio(dl, "share of alarms matching a collision: neighbours not slow / a neighbour slow", D)]
    g = [{"group": "alarms with both neighbours not slow", "n": int(lone.sum()), "share": float(strict[lone].mean()), "lo": np.nan, "hi": np.nan},
         {"group": "alarms with a neighbour slow", "n": int(with_.sum()), "share": float(strict[with_].mean()), "lo": np.nan, "hi": np.nan}]
    if base == "A":
        pt = al["obs"] < 100
        dl = np.stack([np.bincount(ad[pt], fa[pt], minlength=D)[:D], ex["clear_part"],
                       np.bincount(ad[~pt], fa[~pt], minlength=D)[:D], ex["clear_day"] - ex["clear_part"]], 1)
        put("H13", base, "sensor health", g, ratio(dl, "false-alarm rate, 50-99% observed / 100% observed", D), sec,
            note=f"partly observed steps are {ex['clear_part'].sum() / ex['clear_day'].sum():.3f} of clear station time")
    else:
        put("H13", base, "sensor health (neighbours only; no percent observed in this base)", g, sec[0], role="secondary")

    # ---------------- H14 secondary crashes
    if base == "B":
        S_f, S_d, S_pm = SEN_B.fwy.values, SEN_B["dir"].values, SEN_B.abs_pm.values
        C_ = INC_B[INC_B["col"] == 1]
        C_f, C_d, C_pm, C_t = C_.fwy.values, C_["dir"].fillna("").values, C_.abs_pm.values, C_.tmin.values - G0_B * 5.0
    else:
        S_f, S_d, S_pm = STA_A.fwy.values, STA_A["dir"].values, STA_A.abs_pm.values
        C_ = pd.read_csv("../2026-crash-reports/work/crashes.csv", keep_default_na=False)
        C_ = C_[(C_.route > 0) & (C_["dir"] != "")]
        ok_s = np.isfinite(STA_A.lat.values)
        cpm = np.full(len(C_), np.nan)
        cx = xyz(C_.lat.values, C_.lon.values)
        for (f_, d_), idx in C_.reset_index(drop=True).groupby(["route", "dir"]).groups.items():
            m = np.nonzero((S_f == f_) & (S_d == d_) & ok_s)[0]
            if len(m) == 0:
                continue
            dd, j = cKDTree(xyz(STA_A.lat.values[m], STA_A.lon.values[m])).query(cx[idx])
            cpm[idx] = np.where(dd <= 2000, S_pm[m[j]], np.nan)
        C_f, C_d, C_pm, C_t = C_.route.values, C_["dir"].values, cpm, C_.tmin.values - hl.DAY0_A[per] * 1440.0
    a_min = (al["trel"] + 1) * 5.0
    a_s = al["s"]
    Tm = D * 1440.0
    _in = (C_t > -100) & (C_t < Tm + 100)
    C_f, C_d, C_pm, C_t = C_f[_in], C_d[_in], C_pm[_in], C_t[_in]
    shifts = [k * 10080.0 for k in (-3, -2, -1, 1, 2, 3)]
    grp = pd.Series(np.arange(len(C_t))).groupby([C_f, C_d]).groups
    cnt = {w: np.zeros(len(a_min)) for w in ("30-60", "10-30")}
    ref = {w: np.zeros(len(a_min)) for w in ("30-60", "10-30")}
    nref = np.zeros(len(a_min))
    for sh in shifts:
        nref += (a_min + sh >= 0) & (a_min + sh + 60 < Tm)
    akey = pd.Series(np.arange(len(a_min))).groupby([S_f[a_s], S_d[a_s]]).groups
    for k_, ai in akey.items():
        if k_ not in grp:
            continue
        ai, ci_ = np.asarray(ai), np.asarray(grp[k_])
        sg = 1.0 if k_[1] in ("N", "E") else -1.0
        for a0 in range(0, len(ai), 1000):
            aa = ai[a0:a0 + 1000]
            up = (S_pm[a_s[aa]][:, None] - C_pm[ci_][None]) * sg                 # miles upstream of the station
            zone = (up >= 0.5) & (up <= 5.0)
            dt = C_t[ci_][None] - a_min[aa][:, None]
            for w, (t0, t1) in (("30-60", (30, 60)), ("10-30", (10, 30))):
                cnt[w][aa] = (zone & (dt > t0) & (dt <= t1)).sum(1)
                for sh in shifts:
                    v = (a_min[aa] + sh >= 0) & (a_min[aa] + sh + 60 < Tm)
                    ref[w][aa] += (zone & (dt - sh > t0) & (dt - sh <= t1)).sum(1) * v
    st_ = al["strict"].astype(bool)

    def h14(w, m, label):
        dl = daily(ad[m], D, cnt[w][m], np.ones(m.sum()), ref[w][m], nref[m])
        r = ratio(dl, label, D)
        r["per100"] = 100 * r["rate1"]
        r["per100_ref"] = 100 * r["rate0"]
        return r
    allm = np.ones(len(a_min), bool)
    prim = h14("30-60", allm, "collisions 0.5-5 mi upstream, 30-60 min after an alarm / same place and clock in other weeks")
    sec = [h14("30-60", ~st_, "same, alarms with no recorded collision near them"), h14("30-60", st_, "same, alarms that match a collision"),
           h14("10-30", allm, "10-30 min after, all alarms"), h14("10-30", ~st_, "10-30 min after, alarms with no recorded collision near")]
    g = [{"group": r["label"], "n": int(r["n1"]), "share": r["per100"] / 100, "lo": np.nan, "hi": np.nan,
          "extra": f"{r['per100']:.2f} per 100 alarms against {r['per100_ref']:.2f} in other weeks"} for r in [prim] + sec]
    put("H14", base, "secondary crashes upstream", g, prim, sec, role="primary" if base == "B" else "secondary")

    # ---------------- H15 alarms with nothing logged (B), H16 score and impact (B), H17 side (B)
    if base == "B":
        I_ = INC_B[(INC_B.tmin >= G0_B * 5.0 - 200) & (INC_B.tmin < G0_B * 5.0 + Tm + 200)]
        tree = cKDTree(xyz(SEN_B.lat.fillna(0).values, SEN_B.lon.fillna(0).values))
        res = tree.query_ball_point(xyz(I_.lat.values, I_.lon.values), 3000.0)
        ii = np.repeat(np.arange(len(I_)), [len(r) for r in res])
        ss = np.fromiter((j for r in res for j in r), np.int64, len(ii))
        BIG = 10_000_000.0
        it = I_.tmin.values[ii] - G0_B * 5.0
        icol = I_["col"].values[ii] == 1

        def nextprev(keys_t, keys_s, q_t, q_s):
            k = np.sort(keys_s * BIG + keys_t + 1000.0)
            q = q_s * BIG + q_t + 1000.0
            j = np.searchsorted(k, q, "right")
            nxt = np.where(j < len(k), k[np.minimum(j, len(k) - 1)], np.inf)
            prv = np.where(j > 0, k[np.maximum(j - 1, 0)], -np.inf)
            nxt = np.where(np.floor(nxt / BIG) == q_s, nxt - q, np.inf)
            prv = np.where(np.floor(prv / BIG) == q_s, q - prv, np.inf)
            return nxt, prv
        nx, pv = nextprev(it, ss, a_min, a_s)
        nxc, _ = nextprev(it[icol], ss[icol], a_min, a_s)
        quiet = pv > 90
        fol = quiet & (nx <= 60)
        folc = quiet & (nxc <= 60)
        rq, rf, rfc = np.zeros(len(a_min)), np.zeros(len(a_min)), np.zeros(len(a_min))
        ref_lead = []
        for sh in shifts:
            v = (a_min + sh >= 90) & (a_min + sh + 60 < Tm)
            n2, p2 = nextprev(it, ss, a_min + sh, a_s)
            n2c, _ = nextprev(it[icol], ss[icol], a_min + sh, a_s)
            q2 = v & (p2 > 90)
            rq += q2
            rf += q2 & (n2 <= 60)
            rfc += q2 & (n2c <= 60)
            ref_lead.append(n2[q2 & (n2 <= 60)])
        ref_lead = np.concatenate(ref_lead)
        m = quiet & (a_min >= 90) & (a_min + 60 < Tm)
        dl = daily(ad[m], D, fol[m], np.ones(m.sum()), rf[m], rq[m])
        prim = ratio(dl, "alarms with nothing logged before: followed by a logged incident within 3 km and 60 min / other weeks", D)
        dlc = daily(ad[m], D, folc[m], np.ones(m.sum()), rfc[m], rq[m])
        secc = ratio(dlc, "same, followed by a logged collision", D)
        lead = nx[m & fol]
        qs = lambda v_: [float(x) for x in np.percentile(v_, [25, 50, 75])] if len(v_) else [np.nan] * 3
        g = [{"group": "weekly alarms with no incident within 3 km in the 90 min before", "n": int(m.sum()), "share": float(fol[m].mean()), "lo": prim["lo"] * prim["rate0"],
              "hi": prim["hi"] * prim["rate0"], "extra": f"other weeks {prim['rate0']:.4f}; share of all weekly alarms {m.mean():.3f}"},
             {"group": "of them, followed by a logged collision", "n": int(folc[m].sum()), "share": float(folc[m].mean()), "lo": np.nan, "hi": np.nan,
              "extra": f"other weeks {secc['rate0']:.4f}"},
             {"group": "minutes from alarm to the log, quartiles 25 / 50 / 75", "n": int(len(lead)), "share": qs(lead)[1], "lo": qs(lead)[0], "hi": qs(lead)[2],
              "extra": f"other weeks {qs(ref_lead)}; logged within 15 min: {float((lead <= 15).mean()):.3f} against {float((ref_lead <= 15).mean()):.3f}"}]
        put("H15", base, "alarms with nothing logged before", g, prim, [secc])

        ms, du = c.max_score.values, c.duration.values
        okk = np.isfinite(ms) & np.isfinite(du) & (du >= 0)

        def spear(a, b_, m_):
            ra, rb = stats.rankdata(a[m_]), stats.rankdata(b_[m_])
            dl_ = daily(dy[m_], D, np.ones(m_.sum()), ra, rb, ra * rb, ra * ra, rb * rb)

            def f(s):
                n, sa, sb, sab, saa, sbb = s.T
                return (sab - sa * sb / n) / np.sqrt((saa - sa * sa / n) * (sbb - sb * sb / n))
            return boot(dl_, f)
        est, lo, hi, b = spear(ms, du, okk)
        prim = {"label": "rank correlation of the highest score in the window with the logged duration", "est": est, "lo": lo, "hi": hi,
                "p": pval(est, b, D - 1), "unit": "rho", "n1": int(okk.sum())}
        qa = c.queue_after.values / np.maximum(c.queue_n.values, 1)
        ok2 = np.isfinite(ms)
        e2, l2, h2, b2 = spear(ms, qa, ok2)
        detm = okk & (y == 1)
        e3, l3, h3, b3 = spear(ms, du, detm)
        e4, l4, h4, b4 = spear(ms, qa, ok2 & (y == 1))
        sec = [{"label": "with the queue 30-120 min after (slow station-steps at the nearest station and two upstream)", "est": e2, "lo": l2, "hi": h2, "p": pval(e2, b2, D - 1), "unit": "rho"},
               {"label": "with the duration, found collisions only", "est": e3, "lo": l3, "hi": h3, "p": pval(e3, b3, D - 1), "unit": "rho"},
               {"label": "with the later queue, found collisions only", "est": e4, "lo": l4, "hi": h4, "p": pval(e4, b4, D - 1), "unit": "rho"}]
        if per == "disc":
            FZ["B_score_q"] = [float(x) for x in np.percentile(ms[ok2], [25, 50, 75, 90])]
        qq = [-np.inf] + FZ["B_score_q"] + [np.inf]
        g = [{"group": f"score {['lowest quarter', 'second quarter', 'third quarter', '75-90%', 'top 10%'][i]}", "n": int(((ms > qq[i]) & (ms <= qq[i + 1]) & ok2).sum()),
              "share": float(np.nanmedian(du[(ms > qq[i]) & (ms <= qq[i + 1]) & okk])), "lo": np.nan, "hi": np.nan,
              "extra": f"median duration (min); later queue: mean slow steps per station {np.mean(qa[(ms > qq[i]) & (ms <= qq[i + 1]) & ok2]):.2f} of 18; "
                       f"ambulance en route {np.mean(c.desc.fillna('').str.startswith('1179').values[(ms > qq[i]) & (ms <= qq[i + 1]) & ok2]):.3f}"} for i in range(5)]
        put("H16", base, "score as a measure of impact", g, prim, sec)

        onlyup = (c.n_up.values > 0) & (c.n_dn.values == 0) & (c.n_at.values == 0)
        onlydn = (c.n_dn.values > 0) & (c.n_up.values == 0) & (c.n_at.values == 0)
        both_ = (c.n_dn.values > 0) & (c.n_up.values > 0)
        g = [share_row("sensors only upstream of the collision", dy, D, y, onlyup), share_row("sensors only downstream", dy, D, y, onlydn),
             share_row("sensors on both sides", dy, D, y, both_)]
        put("H17", base, "side of the sensor", g, diff2(dy, D, y, onlyup, onlydn, "only upstream minus only downstream"),
            [diff2(dy, D, y, both_, onlydn, "both sides minus only downstream")])

    # ---------------- H18 misses are invisible
    vis = (c.vis_any.values if base == "B" else c.vis_speed.values) == 1
    miss = y == 0
    dl = daily(dy[miss], D, (~vis)[miss], np.ones(miss.sum()))
    est, lo, hi, b = boot(dl, lambda s: s[:, 0] / s[:, 1])
    g = [share_row("visible change: found share", dy, D, y, vis), share_row("no visible change: found share", dy, D, y, ~vis),
         {"group": "share of collisions with a visible change", "n": int(len(c)), "share": float(vis.mean()), "lo": np.nan, "hi": np.nan},
         share_row("already slow in the 15 min before: found share", dy, D, y, c.slow_before.values == 1),
         share_row("not slow before: found share", dy, D, y, c.slow_before.values == 0)]
    put("H18", base, "misses are collisions that do not change traffic" + ("" if base == "B" else " (speed sign only)"), g,
        {"label": "share of missed collisions with no visible change", "est": est, "lo": lo, "hi": hi, "p": pval(est, b, D - 1, 0.5), "unit": "share", "null": 0.5},
        [diff2(dy, D, y, vis, ~vis, "visible minus not visible")], role="primary" if base == "B" else "secondary")

    # ---------------- H19 districts
    dl_ = ex["dlist"] if base == "B" else np.array([3, 4, 5, 6, 7, 8, 10, 11, 12])
    sd = (SEN_B.district.values if base == "B" else STA_A.district.values)[al["s"]]
    rates = {int(d_): float(fa[sd == d_].sum() / ex["clear_dist_day"][:, i].sum()) for i, d_ in enumerate(dl_)}
    cdist = (SEN_B.district.values if base == "B" else STA_A.district.values)[c.nearest.values]
    g = [{"group": f"district {d_}", "n": int((cdist == d_).sum()), "share": float(y[cdist == d_].mean()) if (cdist == d_).any() else np.nan, "lo": np.nan, "hi": np.nan,
          "extra": f"false alarms per station-day {rates[int(d_)]:.3f}"} for d_ in dl_]
    prim = None
    if per == "disc":
        FZ[f"{base}_dist_rate"] = rates
    else:
        r0 = np.array([FZ[f"{base}_dist_rate"][str(int(d_))] for d_ in dl_])
        r1 = np.array([rates[int(d_)] for d_ in dl_])
        rho = float(stats.spearmanr(r0, r1)[0])
        rng = np.random.default_rng(5)
        perm = np.array([stats.spearmanr(r0, rng.permutation(r1))[0] for _ in range(20000)])
        prim = {"label": "rank correlation of district false-alarm rates, discovery against confirmation", "est": rho, "lo": np.nan, "hi": np.nan,
                "p": float((np.abs(perm) >= abs(rho) - 1e-12).mean()), "unit": "rho", "ratio_max_min": float(r1.max() / r1.min())}
    put("H19", base, "district differences", g, prim, note=f"highest / lowest district rate: {max(rates.values()) / min(rates.values()):.1f}",
        role="primary" if base == "A" else "secondary")

    # ---------------- H20 stations in range
    nsx = c.n_sta.values
    put("H20", base, "measuring stations in range", [share_row("1 station", dy, D, y, nsx == 1), share_row("2 stations", dy, D, y, nsx == 2),
                                                      share_row("3+ stations", dy, D, y, nsx >= 3)],
        diff2(dy, D, y, nsx >= 2, nsx == 1, "2+ stations minus 1"), role="primary" if base == "B" else "secondary")

    # ---------------- H21 corroboration
    nbf = al["nb_flag"].astype(bool)
    m1, m0 = hasnb & nbf, hasnb & ~nbf
    dl = np.concatenate([daily(ad[m1], D, strict[m1], np.ones(m1.sum())), daily(ad[m0], D, strict[m0], np.ones(m0.sum()))], 1)
    g = [{"group": "alarms with a neighbour also over the threshold within 15 min", "n": int(m1.sum()), "share": float(strict[m1].mean()), "lo": np.nan, "hi": np.nan},
         {"group": "isolated alarms", "n": int(m0.sum()), "share": float(strict[m0].mean()), "lo": np.nan, "hi": np.nan}]
    put("H21", base, "corroboration by a neighbour", g, ratio(dl, "share of alarms matching a collision: corroborated / isolated", D),
        role="primary" if base == "A" else "secondary")

    # ---------------- H22 spillback
    hd = al["has_dn"].astype(bool)
    f_, t_ = hd & al["clear"].astype(bool), hd & al["strict"].astype(bool)
    dsb = al["dn_slow_before"].astype(float)
    dl = np.concatenate([daily(ad[f_], D, dsb[f_], np.ones(f_.sum())), daily(ad[t_], D, dsb[t_], np.ones(t_.sum()))], 1)
    est, lo, hi, b = boot(dl, lambda s: s[:, 0] / s[:, 1] - s[:, 2] / s[:, 3])
    g = [{"group": "false alarms: downstream neighbour already slow before", "n": int(f_.sum()), "share": float(dsb[f_].mean()), "lo": np.nan, "hi": np.nan},
         {"group": "alarms matching a collision: downstream neighbour already slow before", "n": int(t_.sum()), "share": float(dsb[t_].mean()), "lo": np.nan, "hi": np.nan}]
    put("H22", base, "spillback from downstream", g, {"label": "downstream already slow: false alarms minus matching alarms", "est": est, "lo": lo, "hi": hi,
                                                      "p": pval(est, b, D - 1), "unit": "pts"}, role="primary" if base == "A" else "secondary")

# ---------------- H11 construction logs (B)
D = NDAYS[("B", per)]
T = D * 288
al = alarms("B", per, LEV)
rep = np.load(f"../2024-dispatch-log/work/ctx_{hl.SPAN[per]}_rep.npy")
L = INC_B[INC_B.desc.str.contains("CZP|MZP", na=False) & INC_B.duration.notna() & (INC_B.duration > 0)]
L = L[(L.tmin >= G0_B * 5.0) & (L.tmin < G0_B * 5.0 + T * 5.0)]
tree = cKDTree(xyz(SEN_B.lat.fillna(0).values, SEN_B.lon.fillna(0).values))
E = np.zeros((T, len(SEN_B)), bool)
for r, t0, du in zip(tree.query_ball_point(xyz(L.lat.values, L.lon.values), 3000.0), L.tmin.values - G0_B * 5.0, np.minimum(L.duration.values, 720)):
    a, b_ = int(t0 // 5), int((t0 + du) // 5) + 1
    if r:
        E[max(a, 0):min(b_, T), r] = True
nostr = ~al["strict"].astype(bool)
ta, sa = al["t"], al["s"]
inE = E[ta, sa]
n1 = np.bincount(ta[inE & nostr] // 288, minlength=D)[:D].astype(float)
e1 = (E & rep).reshape(D, -1).sum(1) / 288.0
n0, e0 = np.zeros(D), np.zeros(D)
for k in (-3, -2, -1, 1, 2, 3):
    sh = k * 2016
    # alarm at step t is a reference for the exposed step t - sh
    src = ta - sh
    v = (src >= 0) & (src < T) & ~inE & nostr
    m = v & E[np.clip(src, 0, T - 1), sa]
    n0 += np.bincount(src[m] // 288, minlength=D)[:D]
    lo_, hi_ = max(0, -sh), min(T, T - sh)
    x = (E[lo_:hi_] & rep[lo_ + sh:hi_ + sh] & ~E[lo_ + sh:hi_ + sh]).sum(1)
    e0 += np.bincount(np.arange(lo_, hi_) // 288, x, minlength=D)[:D] / 288.0
dl = np.stack([n1, e1, n0, e0], 1)
prim = ratio(dl, "alarms matching no collision, near an open construction or maintenance log / same sensors and clock in other weeks", D)
put("H11", "B", "planned works (construction-assist logs)", [
    {"group": "sensor time within 3 km of an open construction or maintenance log", "n": int(n1.sum()), "share": prim["rate1"], "lo": np.nan, "hi": np.nan,
     "extra": f"alarms per sensor-day; other weeks {prim['rate0']:.3f}; logs {len(L)}; share of sensor time {e1.sum() / (rep.sum() / 288.0):.4f}"}], prim)
del E, rep

if per == "disc":
    hl.wj(FZ_PATH, FZ)
hl.wj(os.path.join(ROOT, f"tables_{per}.json"), OUT)
print("written", flush=True)
