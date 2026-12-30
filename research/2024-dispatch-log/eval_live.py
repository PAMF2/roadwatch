"""Live alarms of score_live.py against the live CHP incident feed. Same measures as plan.md where the short
live span allows; differences are stated in the output. Writes live_results.md and live_results.json.
PRELIMINARY by construction: thresholds come from 2024, nothing is tuned here.

  python eval_live.py
"""
import glob
import json
import os
import re
import time

import numpy as np
import pandas as pd

from common import (ROOT, D_NEAR, D_ANY, PRE, POST, ANY_MIN, STRICT_MIN, QUIET, TARGETS, is_collision, near_pairs,
                    paint, win_steps, write_json, write_text)
from evalx import NB, ci, measure, share
from score_live import (LEVELS, P_LEVELS, LIVE_EPOCH, STATE, flag_onsets, level_flags, live_neighbours, load_range,
                        load_profile_range, stations)
from common import xyz

CAMS = "../../local/cams/data2"
ROUTE = re.compile(r"\b(?:I|US|SR|HWY|CA)[\s\-]?(\d{1,3})\b(?:\s+([NSEW])B?\b)?", re.I)
L2_LIVE = ("collision", "hit and run", "sig alert", "traffic break", "closure", "car fire", "spinout", "fatality",
           "jumper", "traffic control")
SHIFT_H = [-36, -24, -18, -12, 12, 18, 24, 36]            # steps: 1 to 3 hours either way
NEED = 100


class C:
    pass


def pct(x):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.1f}%"


def main():
    st = stations()
    n = len(st)
    fz = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
    mm_ = fz["model"]
    days = sorted(int((pd.Timestamp(os.path.basename(p)[2:10]) - LIVE_EPOCH) / pd.Timedelta(days=1))
                  for p in glob.glob(os.path.join(STATE, "V_*.npy")))
    if not days:
        print("no live scores yet: run python score_live.py first")
        return
    g0, g1 = days[0] * 288, (days[-1] + 1) * 288
    T = g1 - g0
    SC = {m: load_range("score_" + m, g0, g1, n) for m in ("GB", "GBnf") if m in fz["detectors"]}
    OB = np.nan_to_num(load_range("obs", g0, g1, n))
    Vv, Oo, PVv = load_range("V", g0, g1, n), load_range("O", g0, g1, n), load_profile_range(g0, g1, n)
    state = json.load(open(os.path.join(STATE, "state.json")))
    nb, _, _ = live_neighbours(st, state, n)
    fpp = os.path.join(ROOT, "frozen_precision.json")
    fp = json.load(open(fpp, encoding="utf-8")) if os.path.exists(fpp) else None
    other = "GBnf" if "GBnf" in SC else mm_
    use_main = np.isfinite(SC[mm_])
    scored = use_main | np.isfinite(SC[other])
    meas = scored & (OB > 0)
    # scored span of each station's district
    span_lo, span_hi = np.full(n, T, np.int64), np.full(n, -1, np.int64)
    for d in np.unique(st.district.values):
        cols = st.district.values == d
        x = np.nonzero(scored[:, cols].any(1))[0]
        if len(x):
            span_lo[cols], span_hi[cols] = x[0], x[-1]
    if (span_hi < 0).all():
        print("nothing scored yet (60 minutes of values are needed)")
        return
    ar = np.arange(T)[:, None]
    in_span = (ar >= span_lo[None]) & (ar <= span_hi[None])
    first, last = int(span_lo[span_hi >= 0].min()), int(span_hi.max())

    # ---- incidents
    inc = pd.read_json(os.path.join(CAMS, "incidents.jsonl"), lines=True).drop_duplicates("incident")
    when = pd.to_datetime(inc.logged.str.replace(r"\s+", " ", regex=True), format="%b %d %Y %I:%M%p", errors="coerce")
    inc["tmin"] = (when - LIVE_EPOCH) / pd.Timedelta(minutes=1) - g0 * 5.0
    inc = inc[inc.tmin.notna() & np.isfinite(inc.lat) & np.isfinite(inc.lon)].reset_index(drop=True)
    feed_end = (pd.to_datetime(inc["first seen"].max(), unit="s") - pd.Timedelta(hours=8) - LIVE_EPOCH
                ) / pd.Timedelta(minutes=1) - g0 * 5.0
    places = {}
    pp = os.path.join(CAMS, "places.jsonl")
    if os.path.exists(pp):
        for ln in open(pp, encoding="utf-8"):
            try:
                a = json.loads(ln)
                places[a["incident"]] = a.get("place", "")
            except ValueError:
                pass
    inc["place"] = inc.incident.map(places)
    inc["col"] = is_collision(inc.type.astype(str))
    low = inc.type.astype(str).str.lower()
    inc["l2"] = np.any([low.str.contains(w, regex=False).values for w in L2_LIVE], 0)
    settle_g = int(np.floor((feed_end - ANY_MIN) / 5.0)) - 1          # last step whose +90 min the feed covers

    # ---- masks
    rel = inc[(inc.tmin > first * 5 - ANY_MIN - 10) & (inc.tmin < (last + 1) * 5 + ANY_MIN + 10)].reset_index(drop=True)
    ii, ss, _ = near_pairs(rel, st, D_ANY, False)
    busy = np.zeros((T, n), bool)
    lo, hi = win_steps(rel.tmin.values[ii], -ANY_MIN, ANY_MIN)
    paint(busy, ss, lo, hi)

    def road_pairs(df):
        """Pairs within 800 m on the same route and direction; the route comes from the place line."""
        ii, ss, dd = near_pairs(df.assign(fwy=-1, dir=np.nan), st, D_NEAR, False)
        rts = [[(int(a), b.upper()) for a, b in ROUTE.findall(p)] if isinstance(p, str) else [] for p in df.place]
        ok = np.zeros(len(ii), bool)
        sf, sd = st.fwy.values, st["dir"].values
        for j, (i, s) in enumerate(zip(ii.tolist(), ss.tolist())):
            ok[j] = any(r == sf[s] and (d == "" or d == sd[s]) for r, d in rts[i])
        has_place = np.array([isinstance(p, str) and len(p) > 0 for p in df.place])
        has_route = np.array([len(r) > 0 for r in rts])
        return ii[ok], ss[ok], dd[ok], has_place, has_route

    cols_ = rel[rel["col"]].reset_index(drop=True)
    ii, ss, _, _, _ = road_pairs(cols_)
    nearcol = np.zeros((T, n), bool)
    lo, hi = win_steps(cols_.tmin.values[ii], -STRICT_MIN, STRICT_MIN)
    paint(nearcol, ss, lo, hi)

    out = {"built": time.strftime("%Y-%m-%d %H:%M:%S"), "model": mm_, "variants": {}}
    L = ["# Live test of the XTraffic-trained detector: PRELIMINARY\n",
         f"Built {out['built']} machine time by `eval_live.py`. Model and thresholds frozen on 2024 data "
         f"(`frozen.json`); nothing is tuned on live data. Alarms: `alarms.jsonl` (written by `score_live.py`).\n"]
    t_first = LIVE_EPOCH + pd.Timedelta(minutes=5 * (g0 + first))
    t_last = LIVE_EPOCH + pd.Timedelta(minutes=5 * (g0 + last + 1))
    hours = float(np.median((span_hi - span_lo + 1)[span_hi >= 0])) / 12.0
    L.append(f"- Scored span: {t_first:%Y-%m-%d %H:%M} to {t_last:%Y-%m-%d %H:%M} Pacific (median {hours:.1f} hours "
             f"per district; the first hour of files only fills the 60-minute history). Mainline stations: {n}; "
             f"scored at some step: {int(scored.any(0).sum())}; measuring (not estimated by PeMS, % observed > 0): "
             f"{int(meas.any(0).sum())}; scored with the profile model (GB): {int(use_main.any(0).sum())}, "
             f"the rest with the profile-free model (GBnf).")
    L.append(f"- CHP feed read up to {LIVE_EPOCH + pd.Timedelta(minutes=float(feed_end + g0 * 5)):%Y-%m-%d %H:%M} "
             f"Pacific. An alarm is settled when the feed covers 90 minutes after it.")
    L.append("- Differences from the 2024 test, forced by the live data: the route and direction of an incident "
             "come from its place line (no place line or no route in it: left out); the second label has no "
             "duration, so plain traffic hazards are not in it; \"other weeks\" does not exist yet, so the no-skill "
             "line moves the collisions by 1 to 3 hours either way (same place, same alarms); intervals are a "
             "bootstrap over collisions grouped by clock hour.\n")

    ev = inc[inc.l2 & (inc.tmin >= first * 5) & (inc.tmin < (last + 1) * 5)].reset_index(drop=True)
    ii, ss, dd, has_place, has_route = road_pairs(ev)
    lo, hi = win_steps(ev.tmin.values[ii], -PRE, POST)
    lo0, _ = win_steps(ev.tmin.values[ii], 0.0, POST)
    covered = (lo >= span_lo[ss]) & (hi <= span_hi[ss])
    for vname, mask in (("measuring", meas),):
        cs = np.vstack([np.zeros((1, n), np.int32), np.cumsum(mask, 0, dtype=np.int32)])
        loc, hic = np.clip(lo, 0, T - 1), np.clip(hi, 0, T - 1)
        live = covered & (cs[hic + 1, ss] - cs[loc, ss] >= 6)
        c = C()
        c.T, c.N = T, n
        c.pe, c.ps, c.lo, c.lo0, c.hi = ii[live], ss[live], lo[live], lo0[live], hi[live]
        e = ev.copy()
        e["trel"] = e.tmin.values
        e["day"] = (e.tmin.values // 60).astype(int)
        near_s = np.full(len(e), -1, np.int64)
        order = np.argsort(-dd[live])
        near_s[c.pe[order]] = c.ps[order]
        e["nearest"] = near_s
        c.ev = e
        c.span_lo, c.span_hi = span_lo, span_hi
        inr = np.bincount(c.pe, minlength=len(e)) > 0
        col = inr & e["col"].values
        settled = mask & in_span & (np.arange(T)[:, None] <= settle_g)
        c.busy = busy | ~settled                       # unsettled alarms are not counted as false
        c.nearcol = nearcol
        nd = T // 288
        c.rep_day = (mask & in_span).reshape(nd, 288, n).sum((1, 2)) / 288.0
        c.clear_day = (settled & ~busy).reshape(nd, 288, n).sum((1, 2)) / 288.0
        c.rep_s = (mask & in_span).sum(0)
        n_col_all = int((ev["col"] & (ev.tmin >= first * 5)).sum())
        res = {"collisions_logged_in_span": n_col_all,
               "collisions_without_place_line": int((ev["col"].values & ~has_place).sum()),
               "collisions_place_without_route": int((ev["col"].values & has_place & ~has_route).sum()),
               "collisions_in_range": int(col.sum()), "l2_in_range": int(inr.sum()),
               "sensor_days": float(c.rep_day.sum()), "clear_settled_sensor_days": float(c.clear_day.sum()),
               "levels": {}}
        L.append("## Measuring stations (values estimated by PeMS are treated as missing, as in training)\n")
        L.append(f"Collisions logged in the span: {n_col_all}; without a place line: "
                 f"{res['collisions_without_place_line']}; place line without a route: "
                 f"{res['collisions_place_without_route']}; **in range** (station within 800 m, same route and "
                 f"direction, window covered): **{res['collisions_in_range']}**. Second-label incidents in range: "
                 f"{res['l2_in_range']}. Sensor-days: {res['sensor_days']:.0f}; clear and settled: "
                 f"{res['clear_settled_sensor_days']:.0f}.\n")
        L.append("| level (2024 threshold) | collisions | found -15..+30 min (interval) | found 0..+30 | no skill: "
                 "moved 1-3 h | no skill: random times | second label found | false alarms per sensor per day, "
                 "main, settled (allowed) | strict rate | alarms; matched a near collision | delay quartiles min |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for lv in LEVELS:
            f, _ = level_flags(lv, fz, fp, SC, Vv, Oo, PVv, nb)
            f = f & mask
            a = flag_onsets(f)
            s_, t_ = np.nonzero(a.T)
            keys = s_.astype(np.int64) * T + t_
            r = measure(keys, c, SHIFT_H)
            o = {"n": int(col.sum()), "found": int(r["det"][col].sum()), "share": share(r["det"], col),
                 "share0": share(r["det0"], col),
                 "a2": float(r["a2h"][col].sum() / max(r["a2n"][col].sum(), 1)), "a2_n": int(r["a2n"][col].sum()),
                 "a1": float(r["a1"][col].mean()) if col.any() else float("nan"),
                 "l2_share": share(r["det"], inr), "fa_rate": float(r["fa_rate"]) if c.clear_day.sum() > 0 else None,
                 "strict_rate": float(r["strict_rate"]), "alarms": int(r["n_alarms"]),
                 "alarm_rate": float(r["alarm_rate"]), "match_col": int(r["match_col"]),
                 "settled_alarms": int(settled[t_, s_].sum()), "false_main": int(r["fa_day"].sum())}
            d = r["delay"][col]
            d = d[np.isfinite(d)]
            if len(d):
                o["delay_q"] = [float(x) for x in np.percentile(d, [25, 50, 75])]
                o["before_log"] = float((d < 0).mean())
            if col.sum() >= 2:
                rng = np.random.default_rng(7)
                grp = e.day.values[col]
                u, inv = np.unique(grp, return_inverse=True)
                k = np.bincount(inv, r["det"][col].astype(float), minlength=len(u))
                m_ = np.bincount(inv, minlength=len(u)).astype(float)
                idx = rng.integers(0, len(u), (NB, len(u)))
                o["ci"] = ci(k[idx].sum(1) / np.maximum(m_[idx].sum(1), 1))
            res["levels"][lv] = o
            L.append(f"| {lv} | {o['n']} | {o['found']} = **{pct(o['share'])}**"
                     f"{' (' + pct(o['ci'][0]) + ' to ' + pct(o['ci'][1]) + ')' if 'ci' in o else ''} | "
                     f"{pct(o['share0'])} | {pct(o['a2'])} (n={o['a2_n']}) | {pct(o['a1'])} | {pct(o['l2_share'])} | "
                     f"{'n/a' if o['fa_rate'] is None else '%.3f' % o['fa_rate']} ({TARGETS[lv]:.3f}); "
                     f"{o['false_main']} of {o['settled_alarms']} settled alarms | {o['strict_rate']:.3f} | "
                     f"{o['alarms']}; {o['match_col']} | "
                     f"{' / '.join('%.0f' % x for x in o['delay_q']) if 'delay_q' in o else 'n/a'} |")
        L.append("")
        out["variants"][vname] = res
    # ---- high-precision levels (plan addition 3): alarm events against the feed
    if fp is not None:
        rts = [[(int(a), b.upper()) for a, b in ROUTE.findall(p)] if isinstance(p, str) else [] for p in inc.place]
        ixyz, sxyz = xyz(inc.lat.values, inc.lon.values), xyz(st.lat.values, st.lon.values)
        iroutes = [set(r for r, _ in x) for x in rts]
        settle_p = feed_end - 60.0
        L.append("## High-precision levels (thresholds and confirmation rules frozen on November 2024)\n")
        L.append("Alarm events = alarms on the same route and direction, at most 3 km and 15 minutes apart, merged. "
                 "Matched = (a) a collision, (b) any incident, with a place line naming the same route, within 3 km, "
                 "logged from 30 min before to 60 min after the event. Only events the feed covers for 60 minutes "
                 "are counted. Chance = the same events against the log moved by 1 to 3 hours either way.\n")
        L.append("| level | alarm events (settled) | events per day | matched any incident (b) | chance b | matched "
                 "collision (a) | chance a | collisions in range found (main measure) |")
        L.append("|---|---|---|---|---|---|---|---|")
        out["precision"] = {}
        for lv in P_LEVELS:
            f, _ = level_flags(lv, fz, fp, SC, Vv, Oo, PVv, nb)
            if f is None:
                continue
            a = flag_onsets(f & meas)
            t_, s_ = np.nonzero(a)
            order = np.argsort(t_)
            t_, s_ = t_[order], s_[order]
            lab = -np.ones(len(t_), int)
            ne = 0
            for i in range(len(t_)):                         # few alarms live: plain loop
                if lab[i] < 0:
                    lab[i] = ne
                    ne += 1
                j = i + 1
                while j < len(t_) and t_[j] - t_[i] <= 3:
                    if (st.fwy.values[s_[i]] == st.fwy.values[s_[j]] and st["dir"].values[s_[i]] == st["dir"].values[s_[j]]
                            and abs(st.abs_pm.values[s_[i]] - st.abs_pm.values[s_[j]]) <= 3.0 / 1.609344):
                        if lab[j] < 0:
                            lab[j] = lab[i]
                        elif lab[j] != lab[i]:
                            lab[lab == lab[j]] = lab[i]
                    j += 1
            ev_s, ev_a = [], []
            for e in np.unique(lab):
                k = np.nonzero(lab == e)[0][0]
                ev_s.append(s_[k])
                ev_a.append(5.0 * (t_[k] + 1))
            ev_s, ev_a = np.array(ev_s, int), np.array(ev_a, float)
            keep = ev_a <= settle_p
            ev_s, ev_a = ev_s[keep], ev_a[keep]

            def match(shift, only_col):
                m = np.zeros(len(ev_s), bool)
                for i, (s0, a0) in enumerate(zip(ev_s, ev_a)):
                    dt = inc.tmin.values + shift - a0
                    c_ = np.nonzero((dt >= -30) & (dt <= 60) & (inc["col"].values if only_col else True))[0]
                    if not len(c_):
                        continue
                    d = np.linalg.norm(ixyz[c_] - sxyz[s0], axis=1)
                    m[i] = any(d[q] <= 3000.0 and st.fwy.values[s0] in iroutes[c_[q]] for q in range(len(c_)))
                return m

            mb, ma = match(0.0, False), match(0.0, True)
            cb = np.mean([match(sh * 5.0, False).mean() for sh in SHIFT_H]) if len(ev_s) else float("nan")
            ca = np.mean([match(sh * 5.0, True).mean() for sh in SHIFT_H]) if len(ev_s) else float("nan")
            days_span = max((min(last, settle_p / 5.0) - first + 1) / 288.0, 1e-9)
            s2, t2 = np.nonzero(a.T)
            c.busy = busy | ~settled
            r = measure(s2.astype(np.int64) * T + t2, c, SHIFT_H)
            o = {"events": int(len(ev_s)), "events_per_day": float(len(ev_s) / days_span),
                 "matched_b": int(mb.sum()), "matched_a": int(ma.sum()),
                 "prec_b": float(mb.mean()) if len(ev_s) else None, "prec_a": float(ma.mean()) if len(ev_s) else None,
                 "chance_b": float(cb), "chance_a": float(ca), "main_share": share(r["det"], col),
                 "main_found": int(r["det"][col].sum()), "n_col": int(col.sum())}
            out["precision"][lv] = o
            L.append(f"| {lv} | {o['events']} | {o['events_per_day']:.0f} | {o['matched_b']} = {pct(o['prec_b'])} | "
                     f"{pct(o['chance_b'])} | {o['matched_a']} = {pct(o['prec_a'])} | {pct(o['chance_a'])} | "
                     f"{o['main_found']} of {o['n_col']} = {pct(o['main_share'])} |")
        L.append("")
    nmain = out["variants"]["measuring"]["collisions_in_range"]
    L.append(f"**Reading**: {nmain} collisions in range on measuring stations. "
             + ("Fewer than %d: no verdict; the shares above are not yet evidence either way." % NEED if nmain < NEED
                else "At least %d: the shares can be read against the no-skill columns." % NEED))
    L.append("Add about 8-10 minutes (publication delay of the feed, seen by the first version) to every delay.\n")
    write_text(os.path.join(ROOT, "live_results.md"), "\n".join(L) + "\n")
    write_json(os.path.join(ROOT, "live_results.json"), out)
    print("\n".join(L))


if __name__ == "__main__":
    main()
