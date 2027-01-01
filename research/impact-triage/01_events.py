"""Incidents of the 2024 CHP log (plan section 1): the sets COL and ALL after grouping, a placebo copy of COL,
and the counts of the coverage table up to "on a chain" (no sensor value is read here).

  python 01_events.py

Writes work/events_COL.csv, events_ALL.csv, events_COLP.csv (placebo: COL moved 14 days), work/funnel_log.json."""
import re

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

import tr

LOC_FLAGS = {"ofr": r"\bofr\b", "onr": r"\bonr\b", "con": r"\bcon\b", "jxo": r"\bj[nsew]o\b"}


def norm_desc(s):
    s = pd.Series(s).fillna("").astype(str).str.strip()
    return s.str.replace("1141Enrt", "1141 Enrt", regex=False)


def type_flags(desc):
    d = desc.str.lower()
    return pd.DataFrame({"t_amb": d.str.contains("1141").astype(np.int8),
                         "t_unk": d.str.contains("unkn inj").astype(np.int8),
                         "t_noinj": d.str.contains("no inj").astype(np.int8),
                         "t_hr": d.str.contains("hit and run").astype(np.int8),
                         "t_col": d.str.contains(tr.COLLISION, regex=True).astype(np.int8)})


def loc_flags(loc):
    l = pd.Series(loc).fillna("").astype(str).str.lower()
    return pd.DataFrame({"l_" + k: l.str.contains(p, regex=True).astype(np.int8) for k, p in LOC_FLAGS.items()})


def nearest_district(lat, lon):
    """District of the nearest station of the 2026 table within 15 km; 0 = none."""
    S = tr.stations(2026)
    S = S[np.isfinite(S.lat) & np.isfinite(S.lon)]
    tree = cKDTree(tr.xyz(S.lat.values, S.lon.values))
    ok = np.isfinite(lat) & np.isfinite(lon)
    out = np.zeros(len(lat), np.int64)
    d, j = tree.query(tr.xyz(np.where(ok, lat, 0.0), np.where(ok, lon, 0.0)), k=1, distance_upper_bound=15000.0)
    hit = ok & np.isfinite(d)
    out[hit] = S.district.values[j[hit]]
    return out


def group(G):
    """Plan section 1: an entry within 2 miles and 30 minutes of an earlier kept entry of its route and direction is
    merged into it. Returns keep flag, index of the kept entry for every entry."""
    keep = np.ones(len(G), bool)
    anchor = np.arange(len(G))
    for _, g in G.groupby(["route", "dir"], sort=False):
        idx, t, pm = g.index.values, g.tmin.values, g.pm.values
        kept = []
        for i in range(len(idx)):
            kept = [k for k in kept if t[i] - k[0] <= 30]
            hit = [k for k in kept if abs(pm[i] - k[1]) <= 2.0]
            if hit:
                keep[idx[i]] = False
                anchor[idx[i]] = min(hit, key=lambda k: abs(pm[i] - k[1]))[2]
            else:
                kept.append((t[i], pm[i], idx[i]))
    return keep, anchor


def events(G, cmap):
    """Grouped incidents of a set of entries (sorted by route, dir, time; fresh index)."""
    keep, anchor = group(G)
    dt_ = G.tmin.values - G.tmin.values[anchor]
    E = G[keep].copy()
    for h in tr.HS:
        E[f"n{h}"] = np.bincount(anchor[dt_ <= h], minlength=len(G))[keep]
    E["n_all"] = np.bincount(anchor, minlength=len(G))[keep]
    E["chain"] = [cmap.get(f"{r}{d}", -1) for r, d in zip(E.route.values, E["dir"].values)]
    E["x"] = -E["dir"].map(tr.SGN).values * E.pm.values
    return E.sort_values(["tmin", "id"]).reset_index(drop=True)


def main():
    L = pd.read_csv(tr.L24, sep="\t", dtype=str)
    t = pd.to_datetime(L.dt, format="%m/%d/%Y %H:%M:%S", errors="coerce")
    lat, lon = pd.to_numeric(L.Latitude, errors="coerce"), -pd.to_numeric(L.Longitude, errors="coerce").abs()
    pm, fw = pd.to_numeric(L["Abs PM"], errors="coerce"), pd.to_numeric(L.Fwy, errors="coerce")
    dr = L.Freeway_direction.fillna("").str.upper()
    desc = norm_desc(L.DESCRIPTION)
    col = desc.str.contains(tr.COLLISION, case=False, regex=True).values
    ok = (pm.notna() & fw.notna() & t.notna() & dr.isin(list("NSEW"))).values
    dist = nearest_district(lat.values, lon.values)
    tmin = ((t - tr.T0[2024]) / pd.Timedelta(minutes=1))
    day = np.where(t.notna(), tmin // 1440, -1).astype(np.int64)
    usable = (day >= tr.D_LO) & (day < tr.D_HI)
    G = pd.DataFrame({"id": L.incident_id[ok].values, "tmin": tmin[ok].round().astype(np.int64).values,
                      "route": fw[ok].astype(int).values, "dir": dr[ok].values, "pm": pm[ok].values,
                      "lat": lat[ok].values, "lon": lon[ok].values, "desc": desc[ok].values, "tcode": L.Type[ok].values,
                      "loc": L.LOCATION[ok].fillna("").values, "district": dist[ok], "col": col[ok]})
    G = G.sort_values(["route", "dir", "tmin", "id"]).reset_index(drop=True)
    _, _, _, _, _, cmap = tr.chains(tr.stations(2024))
    funnel = {}
    for name, m in (("COL", G.col.values), ("ALL", np.ones(len(G), bool))):
        E = events(G[m].reset_index(drop=True), cmap)
        E = pd.concat([E.drop(columns=["col"]), type_flags(E.desc).set_index(E.index), loc_flags(E["loc"]).set_index(E.index)], axis=1)
        E.to_csv(f"{tr.WORK}/events_{name}.csv", index=False, lineterminator="\n")
        sel = col if name == "COL" else np.ones(len(L), bool)
        eday = E.tmin.values // 1440
        eus = (eday >= tr.D_LO) & (eday < tr.D_HI)
        f = {"entries_year": int(sel.sum()), "entries_22Mar_31Dec": int((sel & usable).sum()),
             "entries_with_route_direction_postmile_22Mar_31Dec": int((sel & usable & ok).sum()),
             "incidents_after_grouping_22Mar_31Dec": int(eus.sum()),
             "incidents_on_a_route_and_direction_with_sensors_22Mar_31Dec": int((eus & (E.chain.values >= 0)).sum()),
             "entries_by_district_22Mar_31Dec": {int(k): int(v) for k, v in zip(*np.unique(dist[sel & usable], return_counts=True))},
             "incidents_by_district_22Mar_31Dec": {int(k): int(v) for k, v in zip(*np.unique(E.district.values[eus], return_counts=True))},
             "merged_entries_per_incident_mean": float(E.n_all.values[eus].mean()),
             "share_of_incidents_with_merged_entries": float((E.n_all.values[eus] > 1).mean())}
        funnel[name] = f
        print(name, f, flush=True)
        if name == "COL":
            P = E.copy()
            first = P.tmin.values // 1440 < tr.D_LO + 14
            P["tmin"] = P.tmin.values + np.where(first, 14, -14) * 1440
            P.sort_values(["tmin", "id"]).reset_index(drop=True).to_csv(f"{tr.WORK}/events_COLP.csv", index=False, lineterminator="\n")
    tr.write_json(f"{tr.WORK}/funnel_log.json", funnel)


if __name__ == "__main__":
    main()
