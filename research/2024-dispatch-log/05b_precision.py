"""High-precision operating level (plan.md addition 3).

  python 05b_precision.py grid GB|GBnf   November: every setting of the grid -> work/prec_grid_<score>.json
  python 05b_precision.py choose         frozen_precision.json + validation_precision.md (November only)
  python 05b_precision.py test           December, frozen settings -> results_precision.json, false_events.md
                                         (called once by 06_test.py open; needs test_opened.json)
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

from common import (ROOT, WORK, SPANS, EPOCH, T_ALL, WEEK, alarm_keys, incidents, mm, near_pairs, sensors,
                    write_json, write_text)
from evalx import NB, Cands, ci, context, load_score, measure, member, share

M = 1_000_000.0                 # key = sensor * M + minutes
GAP_MI = 3.0 / 1.609344
CONFS = ("none", "nb", "sig", "drop", "slow", "nb+drop", "nb+slow")
TARGETS_P = (0.9, 0.8, 0.7)
MIN_EVENTS = 100


class P:
    """Everything that does not depend on the setting, for one span."""

    def __init__(self, span):
        self.span = span
        self.g0, self.g1 = SPANS[span]
        self.T = self.g1 - self.g0
        s = self.s = sensors()
        self.N = len(s)
        self.c = context(span, build=True)
        self.grp = pd.factorize(s.fwy.astype(str) + s["dir"].astype(str))[0]
        inc = self.inc = incidents()
        ii, ss, _ = near_pairs(inc, s, 3000.0, False)
        ok = inc.fwy.values[ii] == s.fwy.values[ss]                 # same route number, either direction
        self.pi, self.ps = ii[ok], ss[ok]
        t = inc.tmin.values[self.pi] + 1000.0
        self.K_any = np.sort(self.ps * M + t)
        col = inc["col"].values[self.pi] == 1
        self.K_col = np.sort(self.ps[col] * M + t[col])
        # incidents logged in the span, and whether a measuring sensor of the route is within 3 km
        self.in_span = (inc.tmin.values >= self.g0 * 5) & (inc.tmin.values < self.g1 * 5)
        alive = self.c.rep_s / self.T >= 0.5
        self.cover = np.bincount(self.pi, alive[self.ps], minlength=len(inc)) > 0
        m = self.in_span[self.pi] & alive[self.ps]
        self.ri, self.rs = self.pi[m], self.ps[m]                   # pairs used for recall
        self.masks = {}

    def load(self, score, cut):
        """Candidate steps of a score (>= cut) and, for each, the three confirmation bits. Sparse: little memory."""
        sp = self.span
        cd = self.cd = Cands(score, sp, cut)
        T = self.T
        t, sn = cd.key % T, cd.key // T
        bits = np.zeros(len(cd.key), np.uint8)
        R1, R2, C1, C3 = (load_score(nm, sp) for nm in ("R1", "R2", "CA1", "CA3"))
        order = np.argsort(t, kind="stable")
        bounds = np.searchsorted(t[order], np.arange(0, T + 720, 720))
        with np.errstate(invalid="ignore"):
            for i, a in enumerate(range(0, T, 720)):
                m = order[bounds[i]:bounds[i + 1]]
                if not len(m):
                    continue
                tt, ss = t[m] - a, sn[m]
                a1 = max(a - 1, 0)
                r2 = np.asarray(R2[a1:a + 720], np.float32) >= 8.0
                d = r2[tt + (a - a1), ss]
                prev = np.where(tt + (a - a1) - 1 >= 0, r2[np.maximum(tt + (a - a1) - 1, 0), ss], False)
                b_ = (d | prev).astype(np.uint8)
                b_ |= ((np.asarray(R1[a:a + 720], np.float32)[tt, ss] >= 0.30).astype(np.uint8) << 1)
                sig = (np.asarray(C1[a:a + 720], np.float32)[tt, ss] >= 0.08) & \
                      (np.asarray(C3[a:a + 720], np.float32)[tt, ss] >= 0.10)
                b_ |= (sig.astype(np.uint8) << 2)
                bits[m] = b_
        self.bits = bits

    def mask_fn(self, name, th):
        """Confirmation rule as a function of flagged keys (None for 'none')."""
        if name == "none":
            return None
        cd, T = self.cd, self.T
        parts = name.split("+")
        nbk = cd.keys_ge(th - 1.0) if "nb" in parts else None
        up1, dn1 = self.s.up1.values, self.s.dn1.values

        def fn(key):
            ok = np.ones(len(key), bool)
            b = self.bits[np.searchsorted(cd.key, key)]
            for part in parts:
                if part == "nb":
                    sn, t = key // T, key % T
                    m = np.zeros(len(key), bool)
                    for nb in (up1, dn1):
                        ns = nb[sn]
                        for j in (0, 1, 2):
                            m |= (ns >= 0) & (t - j >= 0) & member(nbk, np.maximum(ns, 0) * T + t - j)
                    ok &= m
                else:
                    ok &= (b >> {"drop": 0, "slow": 1, "sig": 2}[part]) & 1 > 0
            return ok

        return fn

    def events(self, keys):
        """Merge alarms into events. Returns station and absolute alarm minute of each event's first alarm."""
        T = self.T
        if not len(keys):
            return np.zeros(0, np.int64), np.zeros(0)
        s, t = keys // T, keys % T
        o = np.lexsort((t, self.grp[s]))
        gs, ts, pm = self.grp[s][o], t[o], self.s.abs_pm.values[s][o]
        n = len(o)
        rows, cols = [], []
        d = 1
        while d < n:
            same = (gs[d:] == gs[:-d]) & (ts[d:] - ts[:-d] <= 3)
            if not same.any():
                break
            i = np.nonzero(same & (np.abs(pm[d:] - pm[:-d]) <= GAP_MI))[0]
            rows.append(i)
            cols.append(i + d)
            d += 1
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        r = np.concatenate(rows) if rows else np.zeros(0, np.int64)
        c_ = np.concatenate(cols) if cols else np.zeros(0, np.int64)
        _, lab = connected_components(coo_matrix((np.ones(len(r), bool), (r, c_)), shape=(n, n)), directed=False)
        first = np.lexsort((ts, lab))                               # by event, then time
        keep = first[np.r_[True, lab[first][1:] != lab[first][:-1]]]
        return s[o][keep], 5.0 * (self.g0 + ts[keep] + 1)

    def matched(self, K, es, ea, shift=0.0):
        lo = np.searchsorted(K, es * M + ea + shift - 30.0 + 1000.0, "left")
        hi = np.searchsorted(K, es * M + ea + shift + 60.0 + 1000.0, "right")
        return hi > lo

    def chance(self, K, es, ea):
        h = n = 0
        for k in (-3, -2, -1, 1, 2, 3):
            sh = k * WEEK * 5.0
            ok = (ea + sh - 30 >= 0) & (ea + sh + 60 <= T_ALL * 5.0)
            h += self.matched(K, es[ok], ea[ok], sh).sum()
            n += ok.sum()
        return float(h / n) if n else float("nan")

    def found(self, es, ea):
        """Per incident of the whole log: matched by some event (same rule, seen from the incident)."""
        E = np.sort(es * M + ea)
        t = self.inc.tmin.values[self.ri]
        lo = np.searchsorted(E, self.rs * M + t - 60.0, "left")
        hi = np.searchsorted(E, self.rs * M + t + 30.0, "right")
        return np.bincount(self.ri, hi > lo, minlength=len(self.inc)) > 0

    def delay(self, K, es, ea):
        """Event time minus logged minute of the matched incident nearest in time (NaN if unmatched)."""
        q = es * M + ea + 1000.0
        j = np.searchsorted(K, q)
        out = np.full(len(es), np.nan)
        for jj in (j - 1, j):
            jj = np.clip(jj, 0, len(K) - 1)
            d = q - K[jj]                                    # positive: alarm after the log
            ok = (d >= -60.0) & (d <= 30.0)
            better = ok & (np.isnan(out) | (np.abs(d) < np.abs(out)))
            out[better] = d[better]
        return out

    def stats(self, keys, full=False):
        es, ea = self.events(keys)
        n = len(es)
        ma, mb = self.matched(self.K_col, es, ea), self.matched(self.K_any, es, ea)
        f = self.found(es, ea)
        col = self.inc["col"].values == 1
        sp = self.in_span
        o = {"alarms": int(len(keys)), "events": int(n), "events_per_day": n / (self.T / 288.0),
             "prec_a": float(ma.mean()) if n else float("nan"), "prec_b": float(mb.mean()) if n else float("nan"),
             "matched_a": int(ma.sum()), "matched_b": int(mb.sum()),
             "found_col_coverable": float(f[sp & col & self.cover].mean()),
             "found_col_all": float(f[sp & col].sum() / max((sp & col).sum(), 1)),
             "found_inc_coverable": float(f[sp & self.cover].mean()),
             "found_inc_all": float(f[sp].sum() / max(sp.sum(), 1))}
        if full:
            o["chance_a"], o["chance_b"] = self.chance(self.K_col, es, ea), self.chance(self.K_any, es, ea)
            day = ((ea / 5.0 - self.g0) // 288).astype(int)
            nd = self.T // 288
            rng = np.random.default_rng(3)
            idx = rng.integers(0, nd, (NB, nd))
            tot = np.bincount(day, minlength=nd).astype(float)
            for nm, mt in (("a", ma), ("b", mb)):
                k = np.bincount(day, mt.astype(float), minlength=nd)
                o[f"prec_{nm}_ci"] = ci(k[idx].sum(1) / np.maximum(tot[idx].sum(1), 1))
            o["events_per_day_ci"] = ci(tot[idx].mean(1))
            for nm, K in (("col", self.K_col), ("any", self.K_any)):
                d = self.delay(K, es, ea)
                d = d[np.isfinite(d)]
                if len(d):
                    o[f"delay_{nm}_q"] = [float(x) for x in np.percentile(d, [25, 50, 75])]
                    o[f"delay_{nm}_before_log"] = float((d < 0).mean())
            r = measure(keys, self.c)
            sel = self.c.inr & self.c.col
            o["main_share"] = share(r["det"], sel)
            o["main_fa_rate"], o["main_strict_rate"] = float(r["fa_rate"]), float(r["strict_rate"])
            o["n_col_logged"], o["n_col_coverable"] = int((sp & col).sum()), int((sp & col & self.cover).sum())
            o["n_inc_logged"], o["n_inc_coverable"] = int(sp.sum()), int((sp & self.cover).sum())
        return o, (es, ea, ma, mb)


def th_grid(S):
    x = np.asarray(S[::6]).ravel()
    x = x[np.isfinite(x)].astype(np.float32)
    return np.unique(np.quantile(x, 1.0 - np.geomspace(3e-3, 1e-5, 12)))


def keys_for(p, cfg):
    return p.cd.alarms(cfg["th"], cfg["k"], p.mask_fn(cfg["conf"], cfg["th"]))


def grid(score):
    p = P("val")
    ths = th_grid(load_score(score, "val"))
    p.load(score, float(ths.min()) - 1.0)
    confs = [c for c in CONFS if not (score == "GBnf" and "slow" in c)]     # 'slow' needs the usual profile
    rows = []
    t0 = time.time()
    for th in ths:
        for k in (1, 2, 3):
            for cf in confs:
                cfg = {"score": score, "th": float(th), "k": k, "conf": cf}
                o, _ = p.stats(keys_for(p, cfg))
                rows.append(dict(cfg, **o))
        print(score, "th", round(float(th), 3), round(time.time() - t0), "s", flush=True)
    write_json(os.path.join(WORK, f"prec_grid_{score}.json"), rows)


def choose():
    out = {"chosen_on": "November 2024 (validation)", "min_events": MIN_EVENTS, "settings": {}}
    L = ["# High-precision level: choice on November 2024\n",
         "Definitions: plan.md addition 3. For each target, the setting with the most matched events among those "
         f"with November precision >= target and at least {MIN_EVENTS} events. `a` = a collision, `b` = any "
         "incident, on the same route within 3 km, from 30 min before to 60 min after the event.\n",
         "| score | kind | target | reached | threshold | k | confirmation | events in November | precision a | "
         "precision b | collisions found (coverable) | incidents found (coverable) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for score in ("GB", "GBnf"):
        pth = os.path.join(WORK, f"prec_grid_{score}.json")
        if not os.path.exists(pth):
            continue
        rows = [r for r in json.load(open(pth)) if r["events"] >= MIN_EVENTS]
        best = {}
        for kind in ("b", "a"):
            top = max(rows, key=lambda r: r[f"prec_{kind}"])
            L.append(f"| {score} | {kind} | highest seen | | {top['th']:.3f} | {top['k']} | {top['conf']} | "
                     f"{top['events']} | {100 * top['prec_a']:.1f}% | {100 * top['prec_b']:.1f}% | "
                     f"{100 * top['found_col_coverable']:.2f}% | {100 * top['found_inc_coverable']:.2f}% |")
            for tg in TARGETS_P:
                ok = [r for r in rows if r[f"prec_{kind}"] >= tg]
                name = f"{score}_{kind}{int(100 * tg)}"
                if ok:
                    r = max(ok, key=lambda r: r[f"matched_{kind}"])
                    out["settings"][name] = dict(r, target=tg, kind=kind, reached=True)
                else:
                    r = top
                    out["settings"][name] = dict(r, target=tg, kind=kind, reached=False)
                L.append(f"| {score} | {kind} | {int(100 * tg)}% | {'yes' if ok else '**no**: highest precision kept'} | "
                         f"{r['th']:.3f} | {r['k']} | {r['conf']} | {r['events']} | {100 * r['prec_a']:.1f}% | "
                         f"{100 * r['prec_b']:.1f}% | {100 * r['found_col_coverable']:.2f}% | "
                         f"{100 * r['found_inc_coverable']:.2f}% |")
        # the family used for the confirmation curve in the figure: k and confirmation of the b-80% setting
        fam = out["settings"].get(f"{score}_b80")
        out.setdefault("curve_family", {})[score] = {"k": fam["k"], "conf": fam["conf"]}
    L.append("")
    out["frozen_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    p = os.path.join(ROOT, "frozen_precision.json")
    if os.path.exists(p):
        raise SystemExit("frozen_precision.json exists; not overwritten")
    write_json(p, out)
    write_text(os.path.join(ROOT, "validation_precision.md"), "\n".join(L) + "\n")
    print("\n".join(L))


def describe_false(p, es, ea, mb, n=30):
    """30 false events (seed 1) with what the data says about each. Written to false_events.md."""
    s, inc = p.s, p.inc
    V, O, PV = mm("V"), mm("O"), mm("PV")
    rng = np.random.default_rng(1)
    idx = np.nonzero(~mb)[0]
    idx = np.sort(rng.permutation(idx)[:n])
    from common import xyz
    ixyz = xyz(inc.lat.values, inc.lon.values)
    sxyz = xyz(s.lat.values, s.lon.values)
    low = inc.desc.astype(str).str.lower()
    works = (low.str.contains("construction") | low.str.contains("maintenance") | low.str.contains("closure")).values
    L, tally = [], {}
    for e in idx:
        s0, a = int(es[e]), float(ea[e])
        g = int(a / 5.0) - 1
        d_km = np.linalg.norm(ixyz - sxyz[s0], axis=1) / 1000.0
        dt = inc.tmin.values - a
        same = inc.fwy.values == s.fwy.values[s0]
        notes = []
        m = same & (d_km <= 10) & (np.abs(dt) <= 120)
        if m.any():
            j = np.nonzero(m)[0][np.argmin(np.abs(dt[m]) / 60.0 + d_km[m] / 5.0)]
            notes.append(f"same route: `{inc.desc[j]}` {d_km[j]:.1f} km away, logged {dt[j]:+.0f} min from the alarm")
        m2 = ~same & (d_km <= 3) & (dt >= -30) & (dt <= 60)
        if m2.any():
            j = np.nonzero(m2)[0][np.argmin(d_km[m2])]
            notes.append(f"other route within 3 km: `{inc.desc[j]}` {d_km[j]:.1f} km, {dt[j]:+.0f} min")
        m3 = works & (d_km <= 10) & (np.abs(dt) <= 360)
        if m3.any():
            j = np.nonzero(m3)[0][np.argmin(d_km[m3])]
            notes.append(f"works or closure logged: `{inc.desc[j]}` {d_km[j]:.1f} km, {dt[j]:+.0f} min")
        v = np.asarray(V[g - 6:g + 7, s0], np.float32)
        o = np.asarray(O[g - 6:g + 7, s0], np.float32)
        u = np.asarray(PV[g - 6:g + 7, s0], np.float32)
        ufree = np.nanmax(np.asarray(PV[g - g % 288:g - g % 288 + 288, s0], np.float32)) if np.isfinite(u).any() else np.nan
        prev = [np.nanmin(np.asarray(V[g - k * WEEK:g - k * WEEK + 4, s0], np.float32)) for k in (1, 2, 3, 4)
                if g - k * WEEK >= 0]
        rec = int(np.sum(np.array(prev) <= 0.8 * ufree)) if np.isfinite(ufree) else 0
        nbv = []
        for nbk in ("up1", "dn1"):
            j = int(s[nbk].values[s0])
            if j >= 0:
                nv = np.asarray(V[g:g + 3, j], np.float32)
                nu = np.asarray(PV[g:g + 3, j], np.float32)
                nbv.append((nbk, float(np.nanmean(nv)), float(np.nanmean(nu))))
        lone = len(nbv) == 2 and all(np.isfinite(x[1]) and np.isfinite(x[2]) and x[1] >= 0.9 * x[2] for x in nbv)
        odd = bool(np.nanmin(v[6:]) < 3) or bool((np.nanmax(o[6:]) > 0.9))
        if any(n_.startswith("same route") for n_ in notes):
            kind = "incident logged on the route, but farther than 3 km or outside -30..+60 min"
        elif any(n_.startswith("other route") for n_ in notes):
            kind = "incident logged within 3 km on another route"
        elif any(n_.startswith("works") for n_ in notes):
            kind = "works or closure logged nearby"
        elif rec >= 2 or (np.isfinite(u[6]) and np.isfinite(ufree) and u[6] <= 0.8 * ufree):
            kind = "recurring congestion (the same slowdown at this clock in earlier weeks)"
        elif odd:
            kind = "possible sensor fault (speed under 3 mph or occupancy over 0.9)"
        elif lone:
            kind = "lone sensor: both neighbours at their usual speed (possible sensor fault or very local event)"
        else:
            kind = "nothing in the log: unknown (unlogged event, or congestion not seen in earlier weeks)"
        tally[kind] = tally.get(kind, 0) + 1
        when = EPOCH + pd.Timedelta(minutes=a)
        L.append(f"### {when:%a %d %b %H:%M}, route {int(s.fwy[s0])} {s['dir'][s0]}, sensor {int(s.id[s0])} "
                 f"(district {int(s.district[s0])})\n")
        L.append(f"- class: **{kind}**")
        for n_ in notes:
            L.append(f"- {n_}")
        L.append(f"- slow at this clock in {rec} of the last {len(prev)} weeks; usual speed now "
                 f"{u[6]:.0f}, free speed {ufree:.0f} mph")
        L.append("- speed -30..+30 min: " + " ".join("%.0f" % x for x in v))
        L.append("- usual:              " + " ".join("%.0f" % x for x in u))
        L.append("- occupancy x100:     " + " ".join("%.0f" % (100 * x) for x in o))
        for nbk, nv, nu in nbv:
            L.append(f"- {nbk}: speed {nv:.0f} (usual {nu:.0f})")
        L.append("")
    return L, tally


def test():
    if not os.path.exists(os.path.join(ROOT, "test_opened.json")):
        raise SystemExit("run by 06_test.py open")
    fz = json.load(open(os.path.join(ROOT, "frozen_precision.json"), encoding="utf-8"))
    p = P("test")
    res = {"span": "test", "settings": {}, "curves": {}}
    strict_name = "GB_b90"
    false_pack = None
    for score in ("GB", "GBnf"):
        sets = {n: c for n, c in fz["settings"].items() if c["score"] == score}
        if not sets and score not in fz.get("curve_family", {}):
            continue
        S = load_score(score, "test")
        x = np.asarray(S[::6]).ravel()
        x = x[np.isfinite(x)].astype(np.float32)
        ths = np.unique(np.quantile(x, 1.0 - np.geomspace(2e-2, 1e-5, 18)))
        del x
        p.load(score, min([float(ths.min())] + [c["th"] for c in sets.values()]) - 1.0)
        for name, cfg in sorted(sets.items()):
            o, pack = p.stats(keys_for(p, cfg), full=True)
            res["settings"][name] = {"setting": {k: cfg[k] for k in ("score", "th", "k", "conf", "target", "kind", "reached")},
                                     "november": {k: cfg[k] for k in ("events", "prec_a", "prec_b", "found_col_coverable",
                                                                      "found_inc_coverable")},
                                     "december": o}
            if name == strict_name:
                false_pack = pack
            print(name, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in o.items()
                         if k in ("events", "prec_a", "prec_b", "chance_b", "found_col_coverable")}, flush=True)
        if score in fz.get("curve_family", {}):
            fam = fz["curve_family"][score]
            for label, k, cf in (("plain", 1, "none"), ("family", fam["k"], fam["conf"])):
                pts = []
                for th in ths:
                    cfg = {"th": float(th), "k": k, "conf": cf}
                    o, (es, ea, ma, mb) = p.stats(keys_for(p, cfg))
                    o["chance_b"] = p.chance(p.K_any, es, ea)
                    o["chance_a"] = p.chance(p.K_col, es, ea)
                    pts.append(dict(cfg, **o))
                res["curves"][f"{score}_{label}"] = pts
                print("curve", score, label, flush=True)
    if false_pack is not None:
        es, ea, ma, mb = false_pack
        L, tally = describe_false(p, es, ea, mb)
        head = ["# 30 false alarm events of the strictest frozen level (GB, target 90% under b), December 2024\n",
                f"Drawn with seed 1 from the {int((~mb).sum())} events with no incident of any type on the same "
                "route within 3 km from 30 min before to 60 min after. The class is a mechanical first guess from "
                "the rules in `05b_precision.py`; the series are printed so that each can be read.\n",
                "| class (mechanical) | events |", "|---|---|"]
        head += [f"| {k} | {v} |" for k, v in sorted(tally.items(), key=lambda kv: -kv[1])] + [""]
        write_text(os.path.join(ROOT, "false_events.md"), "\n".join(head + L) + "\n")
        res["false_tally"] = tally
    write_json(os.path.join(ROOT, "results_precision.json"), res)


if __name__ == "__main__":
    if sys.argv[1] == "grid":
        grid(sys.argv[2])
    elif sys.argv[1] == "choose":
        choose()
    else:
        test()
