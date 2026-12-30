"""My own crash table and crash-station pairs from the raw crash file and the station table."""
import re
import numpy as np, pandas as pd
from aud import *

S = stations_from_xml()
ROUTES = set(S.fwy.unique().tolist())
PRE = r"(?:INTERSTATE|STATE\s+(?:ROUTE|RTE|RT|HWY|HIGHWAY)|U\.?\s?S\.?(?:\s+(?:HWY|HIGHWAY|ROUTE))?|HIGHWAY|HWY|ROUTE|RTE|RT|SR|CA|I)"
RX = re.compile(r"(?<![A-Z0-9])" + PRE + r"[\s\-\.#]*0*(\d{1,3})(?![0-9A-Z])")
DX = re.compile(r"(?<![A-Z])(?:([NSEW])\s*[/\.]?\s*B(?:OUND)?|(NORTH|SOUTH|EAST|WEST)\s*BOUND)(?![A-Z])")


def read_road(x):
    """(route, direction) of a primary-road text: first route number that has a mainline station;
    direction = the first direction after that route, else the last one before it."""
    x = x.upper()
    for m in RX.finditer(x):
        r = int(m.group(1))
        if r in ROUTES:
            after = DX.search(x, m.end())
            if after:
                return r, (after.group(1) or after.group(2)[0])
            before = list(DX.finditer(x[:m.start()]))
            if before:
                return r, (before[-1].group(1) or before[-1].group(2)[0])
            return r, ""
    return 0, ""


def crash_table():
    d = pd.read_pickle(W + "/crash_raw_novdec.pkl")
    d = d[d.IsDeleted != "True"].drop_duplicates("Collision Id").copy()
    d["lat"] = pd.to_numeric(d.Latitude, errors="coerce")
    d["lon"] = pd.to_numeric(d.Longitude, errors="coerce")
    d["tmin"] = ((d.t - T0) / pd.Timedelta(minutes=1)).round().astype(int)
    d["has_xy"] = d.lat.notna() & d.lon.notna()
    d["lon_fix"] = -d.lon.abs()
    d["in_ca"] = d.has_xy & d.lat.between(32, 42.5) & d.lon_fix.between(-125, -114)
    rr = d.PrimaryRoad.fillna("").map(read_road)
    d["route"] = rr.map(lambda v: v[0]); d["cdir"] = rr.map(lambda v: v[1])
    d["fwy_flag"] = d.IsFreeway == "True"
    return d.sort_values(["tmin", "Collision Id"]).reset_index(drop=True)


def pairs(C, St, maxd=800.0, need_route=True):
    """All (crash row, station row, metres) with distance <= maxd [and same route, same direction if the crash has one]."""
    ci, si, dd = [], [], []
    slat, slon = St.lat.values, St.lon.values
    sok = np.isfinite(slat) & np.isfinite(slon)
    idx = np.nonzero(C.in_ca.values & ((C.route.values > 0) | (not need_route)))[0]
    for a in range(0, len(idx), 400):
        ii = idx[a:a + 400]
        D = hav_m(C.lat.values[ii][:, None], C.lon_fix.values[ii][:, None], slat[None], slon[None])
        ok = (D <= maxd) & sok[None]
        if need_route:
            ok &= C.route.values[ii][:, None] == St.fwy.values[None]
            cd = C.cdir.values[ii].astype(object)
            ok &= (cd[:, None] == "") | (cd[:, None] == St["dir"].values.astype(object)[None])
        r, c = np.nonzero(ok)
        ci.append(ii[r]); si.append(c); dd.append(D[r, c])
    return np.concatenate(ci), np.concatenate(si), np.concatenate(dd)


if __name__ == "__main__":
    C = crash_table()
    C.to_pickle(W + "/my_crashes.pkl")
    t = C[(C.tmin >= I0 * 5) & (C.tmin < I1 * 5)]
    print("1-14 Dec: rows", len(t), "with coords in CA", int(t.in_ca.sum()), "no coords", int((~t.has_xy).sum()),
          "route read", int((t.in_ca & (t.route > 0)).sum()), "dir read", int((t.in_ca & (t.route > 0) & (t.cdir != "")).sum()),
          "freeway flag", int(t.fwy_flag.sum()), "freeway flag without coords", int((t.fwy_flag & ~t.in_ca).sum()))
    # compare with the research folder's crash table
    R = pd.read_csv(RES + "/work/crashes.csv", keep_default_na=False)
    Rt = R[(R.tmin >= I0 * 5) & (R.tmin < I1 * 5)]
    print("theirs 1-14 Dec rows", len(Rt), "route read", int((Rt.route > 0).sum()), "dir read", int(((Rt.route > 0) & (Rt["dir"] != "")).sum()))
    key = lambda df, la, lo: df.tmin.astype(str) + "|" + df[la].round(6).astype(str) + "|" + df[lo].round(6).astype(str)
    mine = t[t.in_ca].copy(); mine["k"] = key(mine, "lat", "lon_fix")
    Rt = Rt.copy(); Rt["k"] = key(Rt, "lat", "lon")
    print("keys only mine", len(set(mine.k) - set(Rt.k)), "only theirs", len(set(Rt.k) - set(mine.k)), "dup keys mine", int(mine.k.duplicated().sum()))
    j = mine.drop_duplicates("k").merge(Rt.drop_duplicates("k"), on="k", suffixes=("", "_r"))
    dr = j[j.route != j.route_r]; dd_ = j[(j.route == j.route_r) & (j.cdir != j["dir"])]
    print("same crash, route differs:", len(dr), "; same route, direction differs:", len(dd_))
    print(dr[["PrimaryRoad", "route", "route_r"]].head(40).to_string())
    print(dd_[["PrimaryRoad", "cdir", "dir"]].assign(n=1).groupby(["cdir", "dir"]).n.sum().to_string())
    print(dd_[["PrimaryRoad", "cdir", "dir"]].sample(min(40, len(dd_)), random_state=0).to_string())
