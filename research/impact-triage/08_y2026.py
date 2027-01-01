"""2026: the frozen 2024 models on the days where the product's stored CHP log and its own sensor state overlap
(plan section 9). Nothing is fitted or chosen here.

  python 08_y2026.py snap     copy the product's files as they are now into work/y26/snap (read-only on the product)
  python 08_y2026.py run      extraction, inputs, frozen models, measures -> work/y26/test26.json, tab26.parquet

World: step 0 = 2026-11-01 00:00 (the 2026 arrays' time base); 30 Dec = day 59."""
import glob
import importlib
import json
import os
import pickle
import shutil
import sys
import time

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

import core
import feat
import meas
import tr

Y = f"{tr.WORK}/y26"
SNAP = f"{Y}/snap"
N = tr.NST[2026]
D0 = 59                                    # 30 Dec 2026
RADIUS, KNN = 1000.0, 5


def snap():
    os.makedirs(SNAP, exist_ok=True)
    files = [f"{tr.PRODUCT}/data/incidents.jsonl", f"{tr.PRODUCT}/model/stations.csv"]
    files += sorted(glob.glob(f"{tr.PRODUCT}/data/state/*_20??????.npy")) + sorted(glob.glob(f"{tr.PRODUCT}/data/profile/usual_*.npz"))
    files = [p for p in files if "score_" not in os.path.basename(p)]
    for p in files:
        shutil.copyfile(p, f"{SNAP}/{os.path.basename(p)}")
    tr.write_json(f"{SNAP}/snap_info.json", {"copied_machine_clock": time.strftime("%Y-%m-%d %H:%M:%S"),
                                             "files": [os.path.basename(p) for p in files]})
    print("copied", len(files), "files")


def place(route, lat, lon):
    """Postmile from coordinates: weighted mean (1 / (d + 50 m)^2) of the postmiles of the up to 5 nearest reference
    points of the route within 1 km, after dropping points more than 1 mile from their median (rule of
    01_place.py of the secondary-collision study, not published here). Reference points: both station tables and the 2024 log."""
    parts = []
    for y in (2024, 2026):
        s = tr.stations(y)
        s = s[np.isfinite(s.lat) & np.isfinite(s.lon)]
        parts.append(pd.DataFrame({"route": s.fwy.values, "lat": s.lat.values, "lon": s.lon.values, "pm": s.abs_pm.values}))
    L = pd.read_csv(tr.L24, sep="\t", dtype=str, usecols=["Latitude", "Longitude", "Abs PM", "Fwy"])
    la, lo = pd.to_numeric(L.Latitude, errors="coerce"), -pd.to_numeric(L.Longitude, errors="coerce").abs()
    pm, fw = pd.to_numeric(L["Abs PM"], errors="coerce"), pd.to_numeric(L.Fwy, errors="coerce")
    ok = la.between(32, 42.5) & lo.between(-125, -114) & pm.notna() & fw.notna()
    parts.append(pd.DataFrame({"route": fw[ok].astype(int).values, "lat": la[ok].values, "lon": lo[ok].values, "pm": pm[ok].values}))
    R = pd.concat(parts, ignore_index=True).drop_duplicates().reset_index(drop=True)
    out = np.full(len(route), np.nan)
    X = tr.xyz(lat, lon)
    groups = {k: v for k, v in R.groupby("route")}
    for r in np.unique(route):
        g = groups.get(r)
        if g is None:
            continue
        m = np.nonzero(route == r)[0]
        k = min(KNN, len(g))
        d, j = cKDTree(tr.xyz(g.lat.values, g.lon.values)).query(X[m], k=k, distance_upper_bound=RADIUS)
        if k == 1:
            d, j = d[:, None], j[:, None]
        ok = np.isfinite(d)
        pmv = np.where(ok, g.pm.values[np.minimum(j, len(g) - 1)], np.nan)
        med = np.nanmedian(np.where(ok.any(1)[:, None], pmv, 0.0), axis=1)
        ok &= np.abs(pmv - med[:, None]) <= 1.0
        w = np.where(ok, 1.0 / (d + 50.0) ** 2, 0.0)
        sw = w.sum(1)
        out[m] = np.where(sw > 0, (w * np.where(ok, pmv, 0.0)).sum(1) / np.maximum(sw, 1e-30), np.nan)
    return out


def incidents(S, info):
    ev = importlib.import_module("01_events")
    rows = [json.loads(l) for l in open(f"{SNAP}/incidents.jsonl", encoding="utf-8") if l.strip()]
    I = pd.DataFrame(rows)
    I["t"] = pd.to_datetime(I.logged, errors="coerce")
    I["seen"] = pd.to_datetime(I.first_seen, errors="coerce")
    info["log_entries"] = len(I)
    info["log_first_seen_from_to"] = [str(I.seen.min()), str(I.seen.max())]
    col = I.collision.values.astype(bool)
    info["collision_entries"] = int(col.sum())
    live = col & (I.seen.values >= np.datetime64("2026-12-30T00:00"))     # entries the collector saw as they came
    lag = ((I.seen - I.t) / pd.Timedelta(minutes=1)).values
    info["first_seen_minus_logged_minutes_p25_p50_p75_p90"] = [float(np.nanpercentile(lag[live], q)) for q in (25, 50, 75, 90)]
    info["share_first_seen_within_10_min_of_logged"] = float((lag[live] <= 10).mean())
    ok = col & I.route.notna().values & I.direction.isin(list("NSEW")).values & I.t.notna().values
    info["collision_entries_with_route_and_direction_in_the_road_text"] = int(ok.sum())
    I = I[ok].reset_index(drop=True)
    route = I.route.astype(int).values
    pm = place(route, I.lat.values, I.lon.values)
    info["placed_on_the_route_by_coordinates"] = int(np.isfinite(pm).sum())
    desc = ev.norm_desc(I.type.values)
    G = pd.DataFrame({"id": I.id.values, "tmin": ((I.t - tr.T0[2026]) / pd.Timedelta(minutes=1)).round().astype(np.int64).values,
                      "route": route, "dir": I.direction.values, "pm": pm, "lat": I.lat.values, "lon": I.lon.values,
                      "desc": desc.values, "loc": I.place.fillna("").values,
                      "district": ev.nearest_district(I.lat.values, I.lon.values), "col": True,
                      "seen_lag": ((I.seen - I.t) / pd.Timedelta(minutes=1)).values})
    G = G[np.isfinite(G.pm.values)].sort_values(["route", "dir", "tmin", "id"]).reset_index(drop=True)
    _, _, _, _, _, cmap = tr.chains(S)
    E = ev.events(G, cmap)
    E = pd.concat([E.drop(columns=["col"]), ev.type_flags(E.desc).set_index(E.index), ev.loc_flags(E["loc"]).set_index(E.index)], axis=1)
    info["incidents_after_grouping"] = len(E)
    info["incidents_on_a_chain_with_sensors"] = int((E.chain >= 0).sum())
    return E


def world(S, ndays):
    """Block of the product's days D0 .. D0+ndays-1 (plus 6 steps before), with q and the net e against the four
    earlier weeks of ../../local/pooled/work26."""
    lo, hi = D0 * tr.DAY + tr.REL0, (D0 + ndays) * tr.DAY
    T = hi - lo
    B = {k: np.full((T, N), np.nan, np.float32) for k in ("V", "F", "O", "U", "UF", "UO")}
    obs = np.zeros((T, N), np.uint8)
    for d in range(ndays):
        date = (tr.T0[2026] + pd.Timedelta(days=D0 + d)).strftime("%Y%m%d")
        a = d * tr.DAY - tr.REL0
        for k, name in (("V", "speed"), ("F", "flow"), ("O", "occ")):
            p = f"{SNAP}/{name}_{date}.npy"
            if os.path.exists(p):
                B[k][a:a + tr.DAY] = np.load(p)
        p = f"{SNAP}/obs_{date}.npy"
        if os.path.exists(p):
            obs[a:a + tr.DAY] = np.load(p)
        p = f"{SNAP}/usual_{date}.npz"
        if os.path.exists(p):
            with np.load(p) as z:
                B["U"][a:a + tr.DAY], B["UF"][a:a + tr.DAY], B["UO"][a:a + tr.DAY] = z["speed"], z["flow"], z["occ"]
    B["M"] = (obs >= 50) & np.isfinite(B["V"]) & np.isfinite(B["F"])
    okq = B["M"] & np.isfinite(B["U"]) & (B["U"] > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        Q = B["F"] * np.maximum(0.0, 1.0 / np.maximum(B["V"], tr.VMIN) - 1.0 / B["U"])
    Q[~okq] = np.nan
    s = np.zeros((T, N), np.float32)
    c = np.zeros((T, N), np.int8)
    for k in (7, 14, 21, 28):
        a, b = lo - k * tr.DAY, hi - k * tr.DAY
        V = tr.rd(tr.W26, "speed", a, b, N).astype(np.float32)
        F = tr.rd(tr.W26, "flow", a, b, N).astype(np.float32)
        U = tr.rd(tr.W26, "u_speed", a, b, N).astype(np.float32)
        ok = (tr.rd(tr.W26, "obs", a, b, N, np.uint8) >= 50) & np.isfinite(V) & np.isfinite(F) & np.isfinite(U) & (U > 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            X = F * np.maximum(0.0, 1.0 / np.maximum(V, tr.VMIN) - 1.0 / U)
        s[ok] += X[ok]
        c += ok
    E = Q - s / np.maximum(c, 1)
    E[c < 2] = np.nan
    B["Q"], B["E"] = Q, E
    dl = np.array(sorted(S.district.unique()))
    avail = np.stack([(obs[:, S.district.values == d] > 0).any(1) for d in dl], 1)        # [T, districts]
    return B, lo, avail, dl


def hist26(S, weekend):
    """FIT-span place tables of 2024, moved to the 2026 station columns by station id."""
    H = np.load(f"{tr.WORK}/hist_fit.npz")["H"].astype(np.float64)
    hR, hF, hQ, ff = core.hist_tables(H, None, weekend)
    S24 = tr.stations(2024)
    j = pd.Index(S24.id.values).get_indexer(S.id.values)
    out = []
    for A in (hR, hF, hQ):
        X = np.full((24, N), np.nan, np.float32)
        X[:, j >= 0] = A[:, j[j >= 0]]
        out.append(X)
    f = np.full(N, np.nan, np.float32)
    f[j >= 0] = ff[j[j >= 0]]
    return out[0], out[1], out[2], f, float((j >= 0).mean())


def extra(y, major, rk, W):
    """Plan change 5 (after the 2026 numbers were seen): measures that do not divide by the total delay, which is
    negative here. Per ranking: mean future delay of its top 5% and 10%, share of the positive delay they hold,
    and where the major incidents stand in the ranking."""
    Wd = W.astype(np.float64)
    yc = np.maximum(y, 0.0)
    out = {"mean_all": meas.triple((Wd @ y) / Wd.sum(1)), "total": float(y.sum()), "positive_total": float(yc.sum())}
    for k, s in rk.items():
        o = meas.order_of(s)
        r = {}
        for f in (0.05, 0.10):
            n = int(np.floor(f * len(y)))
            m = np.zeros(len(y))
            m[o[:n]] = 1.0
            with np.errstate(invalid="ignore", divide="ignore"):
                r[f"mean_top_{int(100 * f)}%"] = meas.triple((Wd @ (m * y)) / (Wd @ m))
                r[f"positive_share_top_{int(100 * f)}%"] = meas.triple((Wd @ (m * yc)) / (Wd @ yc))
            r[f"n_top_{int(100 * f)}%"] = n
        pos = np.empty(len(y), np.int64)
        pos[o] = np.arange(1, len(y) + 1)
        r["rank_of_the_major_incidents"] = sorted(int(v) for v in pos[major])
        out[k] = r
    return out


def run():
    t7 = importlib.import_module("07_test")
    info = {"snapshot": tr.read_json(f"{SNAP}/snap_info.json")}
    S = pd.read_csv(f"{SNAP}/stations.csv")
    assert (S.id.values == tr.stations(2026).id.values).all()
    Ev = incidents(S, info)
    ndays = len(glob.glob(f"{SNAP}/obs_20??????.npy"))
    B, lo, avail, dl = world(S, ndays)
    info["sensor_days_in_the_product_state"] = ndays
    info["hours_with_sensor_data"] = float(avail.any(1).sum() / 12)
    _, xs, order, cs, ce, _ = tr.chains(S)
    i0 = (Ev.tmin.values // 5).astype(np.int64) - lo
    T = B["V"].shape[0]
    dcol = np.searchsorted(dl, Ev.district.values).clip(0, len(dl) - 1)
    dok = dl[dcol] == Ev.district.values
    win = np.zeros(len(Ev), bool)
    for i in range(len(Ev)):
        if Ev.chain.values[i] >= 0 and dok[i] and 0 <= i0[i] and i0[i] + 36 <= T:
            win[i] = avail[i0[i]:i0[i] + 36, dcol[i]].all()
    info["incidents_logged_where_the_state_has_step_K_and_the_three_hours_after"] = int(win.sum())
    Ev = Ev[win].reset_index(drop=True)
    i0 = i0[win]
    ch, x = Ev.chain.values.astype(np.int64), Ev.x.values.astype(np.float64)
    hist = hist26(S, 0)                                        # 30 Dec-1 Jan 2026 are a Wednesday to a Friday
    info["stations_with_a_2024_place_table"] = hist[4]
    ser, tot, zone, pp = core.run(ch, x, i0, ch, x, i0, (order, cs, ce, xs), B, hist[:4])
    el = feat.eligible(ser, pp)
    info["incidents_that_have_the_sensors_at_t0"] = int(el.sum())
    F = tr.read_json(f"{tr.WORK}/features_COL.json")
    enc, cuts = F["encoders"], F["major_cut_vehicle_hours"]
    Ev["tcode"] = Ev.desc.map(enc["desc_to_tcode"]).fillna("Other")
    Ev["day"] = Ev.tmin.values // 1440
    Ev["mod"] = Ev.tmin.values % 1440
    Ev["dow"] = (Ev.day.values + 6) % 7
    _, _, _, _, _, cmap24 = tr.chains(tr.stations(2024))
    ch24 = np.array([cmap24.get(f"{r}{d}", -1) for r, d in zip(Ev.route.values, Ev["dir"].values)])
    Hh = pd.read_parquet(f"{tr.WORK}/hist_inc_COL.parquet")
    PI = feat.past_incidents(Hh, ch24, x, np.full(len(Ev), -1), int(Hh.chain.max()) + 1, np.zeros(len(Ev), bool))
    h = 10
    E = Ev[el].reset_index(drop=True)
    o = pd.DataFrame(feat.outcome(ser[el], tot[el]))
    fl = feat.log_inputs(E, h, enc)
    fp = feat.place_inputs(E, ser[el], zone[el], pp[el], h, PI[el].reset_index(drop=True))
    fs = feat.sensor_inputs(ser[el], zone[el], h)
    q = pd.DataFrame(feat.persistence(ser[el], h))
    q["qvis"] = ser[el][:, 4, tr.K_of(h) + feat.R0] >= 1
    Tb = pd.concat([E[["id", "tmin", "day", "seen_lag"]], o, fl, fp, fs, q], axis=1)
    Tb["major"] = Tb.F10.values >= cuts["10"]
    Tb.to_parquet(f"{Y}/tab26.parquet", index=False)
    fz = tr.read_json(f"{tr.WORK}/frozen.json")["sets"]["COL"]
    out = {"info": info, "major_cut_vehicle_hours": cuts["10"]}
    hours_all = len(np.unique(Ev.tmin.values // 60))
    out["hours_with_evaluable_incidents"] = hours_all
    for lab, m in (("nine districts", np.ones(len(Tb), bool)), ("the eight districts of 2024", Tb.district.values != 11)):
        X = Tb[m].reset_index(drop=True)
        y = X.F10.values.astype(np.float64)
        rk, pr = t7.scores(X, "COL", h, fz["chosen"]["Q_m"])
        W, nb = meas.weights(X.tmin.values // 60)
        days = hours_all / 24.0
        r = {"incidents": len(X), "major": int(X.major.sum()), "share_seen_by_t_plus_10": float((X.seen_lag.values <= 10).mean()),
             "delay_per_incident_mean": float(y.mean()), "queue_visible_share": float(X.qvis.mean()),
             "rank": t7.rank_table(y, rk, W, days), "class": t7.clf_table(pr, fz["h"]["10"]["thresholds"], X.major.values.astype(bool), y, W, days),
             "curves": t7.curves(y, rk), "extra": extra(y, X.major.values.astype(bool), rk, W),
             "by_district": {int(k): int(v) for k, v in X.district.value_counts().sort_index().items()}}
        out[lab] = r
        print(lab, len(X), {k: r["rank"][k]["top"]["5%"] for k in t7.RANKS}, flush=True)
    tr.write_json(f"{Y}/test26.json", out)
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    {"snap": snap, "run": run}[sys.argv[1]]()
