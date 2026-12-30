"""Live measures against the California Highway Patrol incident feed (plan.md sections 14 and 15).

  python live_eval.py      writes live_results.md, live_results.json, live.png and prints the short table

Reads only: live_state/ (scores made by live.py), frozen_live.json, the incident and place files. Nothing is tuned
here. No incident text is written anywhere: only counts, types grouped, times and coordinates."""
import glob
import json
import os
import re

import numpy as np
import pandas as pd

from common import ROOT, haversine, write_json, write_text
from live import STATE, SRC, EPOCH, LEVELS, stations, load_day, flags, onsets

CAMS = os.path.normpath(os.path.join(ROOT, "..", "..", "local", "cams", "data2"))
D_NEAR, BUF_M, BUF_MIN, POST, PRE_WIDE = 800.0, 3000.0, 90, 30, 15
ALLOWED = {"day": 1.0, "week": 1.0 / 7.0, "month": 1.0 / 30.4}
SHIFTS_H = (-180, -120, -90, -60, 60, 90, 120, 180)
SHIFTS_D = (-2880, -1440, 1440, 2880)
NBOOT, NEED = 2000, 100
GROUPS = ("collision", "hazard", "weather or flooding", "closure or works", "fire", "other")


def group_of(t):
    t = t.lower()
    if "collision" in t or "hit and run" in t:
        return 0
    if "fire" in t:
        return 4
    if any(w in t for w in ("flood", "mud", "snow", "wind", "fog", "weather", "chain", "rock")):
        return 2
    if any(w in t for w in ("closure", "construction", "maintenance", "traffic control", "traffic break", "sig alert")):
        return 3
    if any(w in t for w in ("hazard", "animal", "wrong way", "signal")):
        return 1
    return 5


ROUTE = re.compile(r"\b(?:I|US|SR|HWY|CA)[\s\-]?(\d{1,3})\b(?:\s+([NSEW])B?\b)?", re.I)


def routes_of(place):
    return [(int(a), b.upper()) for a, b in ROUTE.findall(place or "")]


def sun_up(t, lat, lon):
    """Sun above the horizon; t = Pacific standard time (UTC-8), valid for winter."""
    utc_h = t.hour + t.minute / 60.0 + 8.0
    n = t.dayofyear + utc_h / 24.0
    decl = np.radians(-23.44) * np.cos(2 * np.pi / 365.0 * (n + 10))
    B = 2 * np.pi * (n - 81) / 364.0
    solar = utc_h + lon / 15.0 + (9.87 * np.sin(2 * B) - 7.53 * np.cos(B) - 1.5 * np.sin(B)) / 60.0
    H = np.radians(15.0 * (solar - 12.0))
    la = np.radians(lat)
    return np.degrees(np.arcsin(np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(H))) > -0.833


def pct(x, d=0):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def ci(a, d=0):
    a = np.asarray(a, float)
    if not np.isfinite(a).any():
        return "n/a"
    lo, hi = np.nanpercentile(a, [2.5, 97.5])
    return f"{pct(lo, d)} to {pct(hi, d)}"


def win(t, pre, post):
    """Global step range whose alarm time a = 5 (g + 1) lies in [t - pre, t + post] (t in minutes since EPOCH)."""
    return np.ceil((t - pre) / 5.0).astype(int) - 1, np.floor((t + post) / 5.0).astype(int) - 1


def main():
    st = stations()
    n = len(st)
    frozen = json.load(open(os.path.join(ROOT, "frozen_live.json"), encoding="utf-8"))
    ndays = len(glob.glob(os.path.join(STATE, "score_*.npy")))
    if ndays == 0:
        print("no scores yet: run python live.py --update first")
        return
    SC = np.concatenate([load_day("score", d, n) for d in range(ndays)], 0)
    OB = np.concatenate([load_day("obs", d, n) for d in range(ndays)], 0)
    T = SC.shape[0]
    scored = ~np.isnan(SC)
    # each district has its own scored span (files of the districts arrive at different minutes)
    firstd, lastd = np.full(n, T, int), np.full(n, -1, int)
    spans = []
    for d in sorted(st.district.unique()):
        cols = st.district.values == d
        x = np.nonzero(scored[:, cols].any(1))[0]
        if len(x):
            firstd[cols], lastd[cols] = x[0], x[-1]
            spans.append((x[0], x[-1]))
    if not spans:
        print("no station has 60 minutes of history yet")
        return
    g_first, g_last = min(a for a, _ in spans), max(b for _, b in spans)
    hours = float(np.median([b - a + 1 for a, b in spans])) / 12.0
    amin = lambda g: 5.0 * (g + 1)
    ar = np.arange(T)
    inspan2 = (ar[:, None] >= firstd[None]) & (ar[:, None] <= lastd[None])

    # ---- incidents
    inc = pd.read_json(os.path.join(CAMS, "incidents.jsonl"), lines=True).drop_duplicates("incident")
    inc["t"] = (pd.to_datetime(inc.logged.str.replace(r"\s+", " ", regex=True), format="%b %d %Y %I:%M%p") - EPOCH
                ) / pd.Timedelta(minutes=1)
    inc["grp"] = inc.type.map(group_of)
    inc = inc[np.isfinite(inc.lat) & np.isfinite(inc.lon)].reset_index(drop=True)
    feed_end = (pd.to_datetime(inc["first seen"].max(), unit="s") - pd.Timedelta(hours=8) - EPOCH
                ) / pd.Timedelta(minutes=1)
    settle_g = int(np.floor((feed_end - 5 - BUF_MIN) / 5.0)) - 1     # last step whose +90 min the feed has covered
    places = {}
    pp = os.path.join(CAMS, "places.jsonl")
    if os.path.exists(pp):
        for ln in open(pp, encoding="utf-8"):
            try:
                a = json.loads(ln)
                places[a["incident"]] = a.get("place", "")
            except ValueError:
                pass

    # ---- buffer: any incident within 3 km and 90 minutes; and the nearest incident's type group
    slat, slon = st.lat.values, st.lon.values
    buf = np.zeros((T, n), bool)
    bestd = np.full((T, n), np.inf, np.float32)
    bgrp = np.full((T, n), -1, np.int8)
    rel = inc[(inc.t > amin(g_first) - BUF_MIN - 10) & (inc.t < amin(min(g_last, T - 1)) + BUF_MIN + 10)]
    for lat, lon, t, grp in zip(rel.lat.values, rel.lon.values, rel.t.values, rel.grp.values):
        box = np.nonzero((np.abs(slat - lat) < 0.03) & (np.abs(slon - lon) < 0.04))[0]
        if not len(box):
            continue
        d = haversine(lat, lon, slat[box], slon[box])
        s = box[d <= BUF_M]
        if not len(s):
            continue
        d = d[d <= BUF_M].astype(np.float32)
        lo, hi = win(np.array([t]), BUF_MIN, BUF_MIN)
        lo, hi = max(int(lo[0]), 0), min(int(hi[0]), T - 1)
        if hi < lo:
            continue
        buf[lo:hi + 1, s] = True
        better = d[None, :] < bestd[lo:hi + 1, s]
        bestd[lo:hi + 1, s] = np.where(better, d[None, :], bestd[lo:hi + 1, s])
        bgrp[lo:hi + 1, s] = np.where(better, grp, bgrp[lo:hi + 1, s])

    # ---- collisions in range
    col = inc[inc.grp == 0].copy()
    col = col[(col.t - PRE_WIDE >= amin(g_first) - 5) & (col.t + POST <= amin(g_last))]
    n_span = len(col)
    col["routes"] = [routes_of(places.get(i, "")) for i in col.incident]
    n_noplace = int((~col.incident.isin(places.keys())).sum())
    n_noroute = int((col.routes.map(len) == 0).sum()) - n_noplace
    meas = scored & (OB > 0)
    sfwy, sdir = st.fwy.values, st["dir"].to_numpy(dtype=object)
    pairs_all, pairs_meas = [], []                 # (collision position, station index)
    keep_rows = []
    for pos, (lat, lon, t, rts) in enumerate(zip(col.lat.values, col.lon.values, col.t.values, col.routes.values)):
        if not rts:
            continue
        box = np.nonzero((np.abs(slat - lat) < 0.01) & (np.abs(slon - lon) < 0.013))[0]
        if not len(box):
            continue
        d = haversine(lat, lon, slat[box], slon[box])
        ok = np.zeros(len(box), bool)
        for r, dr in rts:
            ok |= (sfwy[box] == r) & ((sdir[box] == dr) if dr else True)
        s = box[ok & (d <= D_NEAR)]
        lo, hi = win(np.array([t]), PRE_WIDE, POST)
        for j in s:
            if lo[0] < firstd[j] or hi[0] > lastd[j]:
                continue                               # the station's district does not cover the whole window
            if scored[lo[0]:hi[0] + 1, j].any():
                pairs_all.append((pos, j))
            if meas[lo[0]:hi[0] + 1, j].any():
                pairs_meas.append((pos, j))
    tc_all = col.t.values.astype(float)
    when = EPOCH + pd.to_timedelta(tc_all, unit="m")
    hour = np.asarray(when.hour + when.minute / 60.0)
    rush_all = np.asarray(when.dayofweek < 5) & (((hour >= 6) & (hour < 10)) | ((hour >= 15) & (hour < 19)))
    day_all = np.asarray(sun_up(when, col.lat.values, col.lon.values))

    def evaluate(mask, pairs, lv):
        """mask: station-steps that count (measuring, or all scored). Returns the measures for one level."""
        th, k = frozen["levels"][lv]["th"], frozen["levels"][lv]["k"]
        on = onsets(flags(np.where(mask, SC, np.nan), th, k))
        pc = np.array([p for p, _ in pairs], int)
        ps = np.array([j for _, j in pairs], int)
        cids = np.unique(pc)
        nC = len(cids)
        out = {"n": nC, "alarms": int(on.sum())}
        settled = ar <= settle_g
        clear = mask & ~buf
        out["station_days"] = float(mask.sum() / 288.0)
        out["alarms_per_station_day"] = out["alarms"] / max(out["station_days"], 1e-9)
        cs = float((clear & settled[:, None]).sum() / 288.0)
        fs = int((on & clear & settled[:, None]).sum())
        out.update({"settled_alarms": int((on & settled[:, None]).sum()), "false_settled": fs,
                    "clear_station_days_settled": cs, "fa_rate": fs / cs if cs > 0 else np.nan,
                    "unsettled_alarms": int((on & ~settled[:, None]).sum()),
                    "false_provisional": int((on & clear).sum()),
                    "fa_rate_provisional": float((on & clear).sum() / max(clear.sum() / 288.0, 1e-9))})
        g_on, s_on = np.nonzero(on & settled[:, None])
        grp = bgrp[g_on, s_on]
        out["match"] = {GROUPS[i]: int((grp == i).sum()) for i in range(len(GROUPS))}
        out["match"]["none"] = int((grp < 0).sum())
        if nC == 0:
            return out, on
        pcn = np.searchsorted(cids, pc)
        tc = tc_all[cids]

        def hit(shift, pre):
            lo, hi = win(tc[pcn] + shift, pre, POST)
            W = lo[:, None] + np.arange(10)[None]
            ok = (W <= hi[:, None]) & (W >= 0) & (W < T)
            X = on[np.clip(W, 0, T - 1), ps[:, None]] & ok
            h = X.any(1)
            first = np.where(h, W[np.arange(len(pcn)), X.argmax(1)], -1)
            low, _ = win(tc[pcn] + shift, PRE_WIDE, POST)
            covered = (low >= firstd[ps]) & (hi <= lastd[ps])
            valid_pair = (mask[np.clip(W, 0, T - 1), ps[:, None]] & ok).any(1) & covered
            return h & covered, first, valid_pair

        def per_c(x):
            o = np.zeros(nC, bool)
            np.logical_or.at(o, pcn, x)
            return o

        h, _, _ = hit(0.0, 0.0)
        det = per_c(h)
        hw, firstw, _ = hit(0.0, PRE_WIDE)
        detw = per_c(hw)
        dl = np.where(hw, (firstw + 1) * 5.0 - tc[pcn], np.inf)
        mn = np.full(nC, np.inf)
        np.minimum.at(mn, pcn, dl)
        delay = np.where(detw, mn, np.nan)

        def shifted(shifts):
            num, den = np.zeros(nC), np.zeros(nC)
            for sh in shifts:
                hh, _, vp = hit(float(sh), 0.0)
                v = per_c(vp)
                num += per_c(hh) & v
                den += v
            return num, den

        nh, dh = shifted(SHIFTS_H)
        nd, dd = shifted(SHIFTS_D)
        # uniform: every station raises its alarms at random steps among the steps where it counts
        n_s = on.sum(0)
        m_s = np.maximum(mask.sum(0), 1)
        lq = np.zeros(nC)
        np.add.at(lq, pcn, n_s[ps] * np.log1p(-np.minimum(7.0 / m_s[ps], 0.999)))
        det_alarm = np.zeros_like(on)
        lo, hi = win(tc[pcn], 0.0, POST)
        for a, b, j in zip(lo, hi, ps):
            det_alarm[max(a, 0):b + 1, j] = True
        out.update({"cids": cids, "det": det, "detw": detw, "delay": delay, "sh_num": nh, "sh_den": dh,
                    "day_num": nd, "day_den": dd, "uniform": 1 - np.exp(lq),
                    "detecting_alarms": int((on & det_alarm).sum())})
        return out, on

    rng = np.random.default_rng(2026)
    jp = os.path.join(ROOT, "results_pf.json")
    june = json.load(open(jp, encoding="utf-8")) if os.path.exists(jp) else {}
    J = {"span": {"first_interval": str(EPOCH + pd.Timedelta(minutes=5 * g_first)),
                  "last_interval": str(EPOCH + pd.Timedelta(minutes=5 * g_last)), "hours": hours,
                  "stations_mainline": n, "stations_scored_now": int(scored[np.clip(lastd, 0, T - 1), np.arange(n)].sum()),
                  "stations_measuring_now": int(meas[np.clip(lastd, 0, T - 1), np.arange(n)].sum()),
                  "feed_seen_until": str(EPOCH + pd.Timedelta(minutes=float(feed_end))),
                  "collisions_logged_in_span": n_span, "no_place_line": n_noplace, "no_route_in_place": n_noroute},
         "model": frozen["model"], "levels": {}, "levels_with_imputed": {}}
    md = []
    ons = {}
    for label, mask, pairs, key in (("measuring", meas, pairs_meas, "levels"),
                                    ("with imputed", scored, pairs_all, "levels_with_imputed")):
        for lv in LEVELS:
            r, on = evaluate(mask, pairs, lv)
            if key == "levels":
                ons[lv] = on
            o = {k: v for k, v in r.items() if not isinstance(v, np.ndarray)}
            nC = r["n"]
            if nC:
                idx = rng.integers(0, nC, (NBOOT, nC))
                det, detw = r["det"], r["detw"]
                bs = np.where(r["sh_den"] > 0, r["sh_num"] / np.maximum(r["sh_den"], 1), np.nan)
                has = r["sh_den"] > 0
                o.update({"detected": int(det.sum()), "share": float(det.mean()),
                          "share_ci": np.percentile(det[idx].mean(1), [2.5, 97.5]),
                          "detected_wide": int(detw.sum()), "share_wide": float(detw.mean()),
                          "share_wide_ci": np.percentile(detw[idx].mean(1), [2.5, 97.5]),
                          "noskill_uniform": float(r["uniform"].mean()),
                          "noskill_shift_n": int(has.sum()),
                          "noskill_shift": float(np.nanmean(bs)) if has.any() else np.nan,
                          "share_on_same": float(det[has].mean()) if has.any() else np.nan,
                          "noskill_days_n": int((r["day_den"] > 0).sum()),
                          "noskill_days": float((r["day_num"][r["day_den"] > 0] / r["day_den"][r["day_den"] > 0]).mean())
                          if (r["day_den"] > 0).any() else np.nan})
                if has.sum() >= 5:
                    d = np.where(has, det - np.nan_to_num(bs), np.nan)
                    o["diff_shift_ci"] = np.nanpercentile(np.nanmean(d[idx], axis=1), [2.5, 97.5])
                    o["diff_shift"] = float(np.nanmean(d))
                dl = r["delay"][np.isfinite(r["delay"])]
                o["delay"] = {"n": int(len(dl)), "quartiles": np.percentile(dl, [25, 50, 75]) if len(dl) else None,
                              "share_before_log": float((dl < 0).mean()) if len(dl) else np.nan,
                              "hist": {str(int(v)): int((dl == v).sum()) for v in np.arange(-15, 31, 5)}}
                o["splits"] = {}
                for name, m in (("rush hour", rush_all[r["cids"]]), ("other hours", ~rush_all[r["cids"]]),
                                ("day", day_all[r["cids"]]), ("night", ~day_all[r["cids"]])):
                    kk = int(m.sum())
                    o["splits"][name] = {"n": kk, "share": float(det[m].mean()) if kk >= 30 else None,
                                         "ci": np.percentile((det & m)[idx].sum(1) / np.maximum(m[idx].sum(1), 1),
                                                             [2.5, 97.5]) if kk >= 30 else None}
            # rule of plan.md section 15
            if nC < NEED:
                rate = nC / max(hours - (PRE_WIDE + POST) / 60.0, 1 / 12)   # a collision needs 45 min of span
                o["verdict"] = "not known yet"
                o["hours_needed"] = (NEED - nC) / rate if rate > 0 else None
            else:
                fa_ok = np.isfinite(o["fa_rate"]) and o["fa_rate"] <= 1.5 * ALLOWED[lv]
                sk_ok = ("diff_shift_ci" in o and o["share_on_same"] >= 2 * o["noskill_shift"]
                         and o["diff_shift_ci"][0] > 0)
                ref = june.get(frozen["model"], {}).get(lv, {}).get("share")
                if fa_ok and sk_ok:
                    o["verdict"] = ("transfers and matches 2017" if ref is not None and o["share_ci"][1] >= ref
                                    else "transfers")
                else:
                    o["verdict"] = "does not transfer (" + ", ".join(
                        x for x, bad in (("false-alarm rate too high", not fa_ok),
                                         ("not clearly above no skill", not sk_ok)) if bad) + ")"
            J[key][lv] = o

    # ---- publication lag, from the collector's file times (machine clock is UTC-4, Pacific is UTC-8)
    lags = []
    for p in glob.glob(os.path.join(SRC, "data", "D04_*.gz"))[-400:]:
        ts = pd.to_datetime(os.path.basename(p)[4:18], format="%Y%m%d%H%M%S") + pd.Timedelta(minutes=5)
        got = pd.Timestamp(os.path.getmtime(p), unit="s") - pd.Timedelta(hours=8)
        lag = (got - ts) / pd.Timedelta(minutes=1)
        if 0 < lag < 20:
            lags.append(lag)
    J["publication_lag_min"] = {"n": len(lags), "median": float(np.median(lags)) if lags else None}

    # ---- text
    sp = J["span"]
    L = J["levels"]
    nC = L["week"]["n"]
    md.append("# Live test — PRELIMINARY\n")
    md.append(f"Built {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')} machine time. Model `{frozen['model']}` and "
              "thresholds frozen from 2017 (`frozen_live.json`); nothing tuned on live data. Definitions: `plan.md` "
              "sections 13-15.\n")
    md.append(f"- Scored span: {sp['first_interval']} to {sp['last_interval']} Pacific ({hours:.1f} hours). "
              f"Mainline stations: {n}; scored at the last step: {sp['stations_scored_now']}; measuring "
              f"(not imputed): {sp['stations_measuring_now']}.")
    md.append(f"- Highway patrol collisions logged inside the span (with 15 min before and 30 min after covered): "
              f"{n_span}; without a place line: {n_noplace}; place line without a route: {n_noroute}; "
              f"**in range of a measuring mainline station: {nC}** "
              f"(counting imputed stations too: {J['levels_with_imputed']['week']['n']}).")
    lag = J["publication_lag_min"]
    if lag["median"] is not None:
        md.append(f"- A file was on disk a median {lag['median']:.0f} minutes after the end of its interval "
                  f"({lag['n']} District 4 files; the collector looks every 4 minutes, so this is an upper bound). "
                  "Delays below are counted at the end of the interval; add this to get the real alarm time.")
    md.append("")
    if nC < NEED:
        hn = L["week"].get("hours_needed")
        md.append(f"**Rule (plan section 15): not known yet — {nC} collisions in range, 100 needed; at the observed "
                  f"rate ({nC / max(hours - 0.75, 1 / 12):.1f} per hour of usable span) about {hn:.0f} more hours.**\n" if hn is not None else
                  f"**Rule: not known yet — {nC} collisions in range, 100 needed.**\n")
    for key, title in (("levels", "Measuring stations only (the main measure)"),
                       ("levels_with_imputed", "Secondary: imputed station-steps included")):
        md.append(f"## {title}\n")
        md.append("| level (2017 threshold) | collisions in range | detected within 30 min after the log (interval) | "
                  "no skill: same alarms, collisions moved 1-3 h (n) | no skill: moved whole days (n) | no skill: "
                  "uniform | detected from 15 min before the log (interval) | false alarms per station per day, "
                  "settled (allowed) | alarms per station per day | verdict |")
        md.append("|---|---|---|---|---|---|---|---|---|---|")
        for lv in LEVELS:
            o = J[key][lv]
            if o["n"] == 0:
                md.append(f"| 1 per {lv} | 0 | n/a | n/a | n/a | n/a | n/a | "
                          f"{o['fa_rate']:.3f} ({ALLOWED[lv]:.3f}) | {o['alarms_per_station_day']:.3f} | "
                          f"{o['verdict']} |")
                continue
            md.append(f"| 1 per {lv} | {o['n']} | {o['detected']} = **{pct(o['share'], 1)}** ({ci(o['share_ci'], 1)}) | "
                      f"{pct(o['noskill_shift'], 1)} ({o['noskill_shift_n']}) | {pct(o['noskill_days'], 1)} "
                      f"({o['noskill_days_n']}) | {pct(o['noskill_uniform'], 1)} | {o['detected_wide']} = "
                      f"{pct(o['share_wide'], 1)} ({ci(o['share_wide_ci'], 1)}) | "
                      f"{'n/a' if not np.isfinite(o['fa_rate']) else format(o['fa_rate'], '.3f')} "
                      f"({ALLOWED[lv]:.3f}) | {o['alarms_per_station_day']:.3f} | {o['verdict']} |")
        md.append("")
    md.append("## Alarms (measuring stations)\n")
    md.append("| level | alarms in the span | settled (feed seen 90 min after) | of the settled: no incident within 3 km "
              "and 90 min (false) | nearest incident a collision | hazard | weather or flooding | closure or works | "
              "fire | other | not yet settled | false-alarm rate if unsettled alarms are counted now |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for lv in LEVELS:
        o = L[lv]
        s = max(o["settled_alarms"], 1)
        md.append(f"| 1 per {lv} | {o['alarms']} | {o['settled_alarms']} | {o['false_settled']} ({pct(o['false_settled'] / s)}) | "
                  + " | ".join(f"{o['match'][g]} ({pct(o['match'][g] / s)})" for g in GROUPS)
                  + f" | {o['unsettled_alarms']} | {o['fa_rate_provisional']:.3f} |")
    md.append("")
    md.append("A match within 3 km and 90 minutes happens often by chance where incidents are dense; it is a "
              "description, not a detection.\n")
    md.append("## Delay, wide window (alarm time minus logged time, minutes; negative = sensors first)\n")
    md.append("| level | detected (wide) | quartiles 25 / 50 / 75 | share before the log | -15 | -10 | -5 | 0 | 5 | 10 | "
              "15 | 20 | 25 | 30 |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for lv in LEVELS:
        o = L[lv]
        if not o["n"] or not o["delay"]["n"]:
            md.append(f"| 1 per {lv} | 0 | n/a | n/a |" + " |" * 10)
            continue
        q = o["delay"]["quartiles"]
        md.append(f"| 1 per {lv} | {o['delay']['n']} | {q[0]:.0f} / {q[1]:.0f} / {q[2]:.0f} | "
                  f"{pct(o['delay']['share_before_log'])} | "
                  + " | ".join(str(o["delay"]["hist"][str(v)]) for v in range(-15, 31, 5)) + " |")
    md.append("")
    md.append("## Day and rush hour (only groups with at least 30 collisions)\n")
    md.append("| level | group | collisions | detected within 30 min after (interval) |")
    md.append("|---|---|---|---|")
    for lv in LEVELS:
        for g, x in (L[lv].get("splits") or {}).items():
            md.append(f"| 1 per {lv} | {g} | {x['n']} | " + (f"{pct(x['share'], 1)} ({ci(x['ci'], 1)})"
                                                            if x["share"] is not None else "too few") + " |")
    md.append("")
    write_text(os.path.join(ROOT, "live_results.md"), "\n".join(md))
    write_json(os.path.join(ROOT, "live_results.json"), J)
    figure(J, st, ons, inc, g_last, T)
    # ---- short print
    print(f"PRELIMINARY live numbers, span {sp['first_interval']} to {sp['last_interval']} Pacific ({hours:.1f} h), "
          f"{sp['stations_measuring_now']} measuring stations, {nC} collisions in range")
    for lv in LEVELS:
        o = L[lv]
        if o["n"]:
            print(f"  1 per {lv}: detected {o['detected']}/{o['n']} = {pct(o['share'], 1)} ({ci(o['share_ci'], 1)}); "
                  f"no skill shifted {pct(o['noskill_shift'], 1)}, uniform {pct(o['noskill_uniform'], 1)}; wide "
                  f"{pct(o['share_wide'], 1)}; false alarms/station/day settled "
                  f"{'n/a' if not np.isfinite(o['fa_rate']) else format(o['fa_rate'], '.3f')} "
                  f"(allowed {ALLOWED[lv]:.3f}; provisional {o['fa_rate_provisional']:.3f}); {o['verdict']}"
                  + (f", about {o['hours_needed']:.0f} h more" if o.get("hours_needed") else ""))
        else:
            print(f"  1 per {lv}: no collision in range yet; {o['alarms']} alarms; {o['verdict']}")


def figure(J, st, ons, inc, g_last, T):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 17, "axes.titlesize": 19, "axes.labelsize": 17, "legend.fontsize": 14})
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor="white")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.0, 1.15], hspace=0.42, wspace=0.2)
    L = J["levels"]
    x = np.arange(3)
    ax = fig.add_subplot(gs[0, 0])
    sh = [L[lv].get("share", np.nan) for lv in LEVELS]
    lo = [L[lv]["share_ci"][0] if "share_ci" in L[lv] else np.nan for lv in LEVELS]
    hi = [L[lv]["share_ci"][1] if "share_ci" in L[lv] else np.nan for lv in LEVELS]
    wd = [L[lv].get("share_wide", np.nan) for lv in LEVELS]
    ax.bar(x - 0.2, 100 * np.array(sh), 0.38, color="#c62828", label="within 30 min after the log",
           yerr=[100 * (np.array(sh) - lo), 100 * (np.array(hi) - sh)], capsize=6)
    ax.bar(x + 0.2, 100 * np.array(wd), 0.38, color="#ef9a9a", label="from 15 min before the log")
    ns = [L[lv].get("noskill_shift", np.nan) for lv in LEVELS]
    ax.plot(x - 0.2, 100 * np.array(ns), "k_", ms=34, mew=4, label="no skill (collisions moved 1-3 h)")
    ax.set_xticks(x, [f"1 per station\nper {lv}" for lv in LEVELS])
    ax.set_ylabel("Collisions detected (%)")
    n = L["week"]["n"]
    ax.set_title(f"Detected: {n} collisions in range" + (" (rule needs 100)" if n < NEED else ""))
    top = np.nanmax([5.0] + [100 * v for v in hi + wd if np.isfinite(v)])
    ax.set_ylim(0, top * 1.45)
    ax.legend(loc="upper right", frameon=False)
    ax.grid(axis="y", color="#e0e0e0")
    ax = fig.add_subplot(gs[1, 0])
    fa = np.array([L[lv]["fa_rate"] if np.isfinite(L[lv]["fa_rate"]) else np.nan for lv in LEVELS])
    pr = np.array([L[lv]["fa_rate_provisional"] for lv in LEVELS])
    al = np.array([ALLOWED[lv] for lv in LEVELS])
    ax.bar(x - 0.27, al, 0.26, color="#bdbdbd", label="allowed (2017 threshold)")
    ax.bar(x, np.nan_to_num(fa, nan=0.0), 0.26, color="#1565c0", label="live, settled alarms")
    ax.bar(x + 0.27, pr, 0.26, color="#90caf9", label="live, all alarms so far")
    ax.set_yscale("log")
    ax.set_ylim(0.005, max(3.0, float(np.nanmax(np.r_[fa, pr, 1.0])) * 6))
    ax.set_xticks(x, [f"1 per station\nper {lv}" for lv in LEVELS])
    ax.set_ylabel("log scale")
    ax.set_title("False alarms per station per day")
    ax.legend(loc="upper right", frameon=False, ncol=1)
    ax.grid(axis="y", color="#e0e0e0")
    ax = fig.add_subplot(gs[:, 1])
    ax.scatter(st.lon, st.lat, s=3, color="#c4c4c4", zorder=1, label="mainline stations")
    t_end = 5.0 * (g_last + 1)
    recent = inc[(inc.t > t_end - 60) & (inc.t <= t_end)]
    oth, co = recent[recent.grp != 0], recent[recent.grp == 0]
    ax.scatter(oth.lon, oth.lat, s=70, marker="s", facecolors="none", edgecolors="#2e7d32", lw=1.8, zorder=3,
               label=f"other incidents, last hour ({len(oth)})")
    ax.scatter(co.lon, co.lat, s=110, marker="x", color="black", lw=2.5, zorder=4,
               label=f"collisions logged, last hour ({len(co)})")
    for lv, c, sz in (("day", "#ffb74d", 30), ("week", "#c62828", 70)):
        a = ons[lv][max(g_last - 11, 0):g_last + 1].any(0)
        ax.scatter(st.lon[a], st.lat[a], s=sz, color=c, zorder=2 if lv == "day" else 5, alpha=0.9,
                   label=f"stations with an alarm, last hour, 1 per {lv} level ({int(a.sum())})")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(f"Last hour, to {J['span']['last_interval'][5:16]} Pacific")
    ax.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95, fontsize=13)
    ax.set_xlim(-124.6, -114.0)
    ax.set_ylim(32.3, 41.2)
    ax.grid(color="#eeeeee")
    fig.suptitle("Live test, PRELIMINARY — profile-free model frozen from 2017, open PeMS 5-minute speeds", fontsize=21)
    fig.savefig(os.path.join(ROOT, "live.png"), facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
