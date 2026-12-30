"""Stage 0b. Station table, statewide arrays [step, station] from the parsed days, neighbours, crash matching.
Safe to run again whenever more days are parsed: it only adds the new days and rebuilds the small tables.

  python 01_build.py

Writes in work/: stations.csv, <field>.dat (float16 memmaps), obs.dat (uint8), filled.json, crashes.csv,
pairs.npz (crash-station pairs within 800 m, same route, direction when known), buffer.dat (bool: some crash of
any road within 3 km and 90 min), build_info.json (counts per period)."""
import glob
import gzip
import os
import re

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from c26 import (WORK, DAYDIR, ARCH, LIVE, DISTRICTS, T0, NT, DAY, NDAYS, FIELDS, SPANS, OBS_MIN, D_MAIN, BUF_M,
                 BUF_MIN, write_json, read_json, xyz, mm, chain, alarm_window, span_idx)

# ---------------------------------------------------------------- stations
sp = os.path.join(WORK, "stations.csv")
if not os.path.exists(sp):
    t = gzip.open(os.path.join(LIVE, "vds_config.xml.gz"), "rt", encoding="utf-8", errors="replace").read()
    rows = []
    for dm in re.finditer(r'<district id="(\d+)"[^>]*>(.*?)</district>', t, flags=re.S):
        if int(dm.group(1)) not in DISTRICTS:
            continue
        for m in re.finditer(r"<vds ([^>]*?)/>", dm.group(2)):
            a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
            if a.get("type") == "ML":
                rows.append({"id": int(a["id"]), "district": int(dm.group(1)), "fwy": int(a["freeway_id"]),
                             "dir": a["freeway_dir"], "abs_pm": float(a["abs_pm"]),
                             "lat": float(a["latitude"] or "nan"), "lon": float(a["longitude"] or "nan"),
                             "lanes": int(a["lanes"] or 0)})
    s = pd.DataFrame(rows).drop_duplicates("id").sort_values(["district", "id"]).reset_index(drop=True)
    s.to_csv(sp, index=False, lineterminator="\n")
S = pd.read_csv(sp)
N = len(S)
col = pd.Index(S.id.values)

# ---------------------------------------------------------------- arrays
fp = os.path.join(WORK, "filled.json")
filled = read_json(fp) if os.path.exists(fp) else {"days": [], "unknown_ids": {}, "length": {}}
from c26 import rd, wr, create
new_arrays = [create(f, np.float16, np.nan, N) for f in FIELDS]
create("obs", np.uint8, 0, N)
if any(new_arrays):
    filled = {"days": [], "unknown_ids": {}, "length": {}}
done = set(filled["days"])
length = np.full(N, np.nan, np.float32)
for k, v in filled["length"].items():
    length[int(k)] = v
todo_days = {}
for p in sorted(glob.glob(os.path.join(DAYDIR, "d*.npz"))):
    name = os.path.basename(p)[:-4]
    if name in done or name.endswith(".tmp"):
        continue
    d = int((pd.Timestamp(name[4:].replace("_", "-")) - T0).days)
    if 0 <= d < NDAYS:
        todo_days.setdefault(d, []).append(p)
for d, plist in sorted(todo_days.items()):
    blk = {f: rd(f, d * DAY, (d + 1) * DAY, np.float16, N) for f in FIELDS}
    blk["obs"] = rd("obs", d * DAY, (d + 1) * DAY, np.uint8, N)
    for p in plist:
        name = os.path.basename(p)[:-4]
        try:
            z = np.load(p)
            j = col.get_indexer(z["ids"])
            ok = j >= 0
            for f in FIELDS + ("obs",):
                blk[f][:, j[ok]] = z[f][:, ok]
            length[j[ok]] = z["length"][ok]
            unknown, zf, zd = int((~ok).sum()), z["fwy"][ok], z["dir"][ok]
        except Exception as e:                      # file still being written by the parser: next time
            print("skipped", name, type(e).__name__, flush=True)
            continue
        filled["unknown_ids"][name[:3]] = unknown
        bad = (S.fwy.values[j[ok]] != zf) | (S["dir"].values[j[ok]] != zd)
        filled.setdefault("route_dir_mismatch", {})[name[:3]] = int(bad.sum())
        done.add(name)
    for f in FIELDS:
        wr(f, d * DAY, blk[f], np.float16)
    wr("obs", d * DAY, blk["obs"], np.uint8)
filled["days"] = sorted(done)
filled["length"] = {str(i): float(v) for i, v in enumerate(length) if np.isfinite(v)}
write_json(fp, filled)
have = np.zeros((len(DISTRICTS), NDAYS), bool)
for name in done:
    d = int((pd.Timestamp(name[4:].replace("_", "-")) - T0).days)
    have[DISTRICTS.index(int(name[1:3])), d] = True
np.save(os.path.join(WORK, "have.npy"), have)
print("days filled per district:", dict(zip(DISTRICTS, have.sum(1))), flush=True)

# ---------------------------------------------------------------- good stations (train span only) and neighbours
i0, i1 = span_idx("train")
meas_share = np.zeros(N, np.float32)
meas_share += (rd("obs", i0, i1, np.uint8, N) >= OBS_MIN).sum(0)
dcol = np.array([DISTRICTS.index(x) for x in S.district.values])
train_days = have[:, SPANS["train"][0]:SPANS["train"][1]].sum(1)[dcol]
meas_share = meas_share / np.maximum(train_days * DAY, 1)
S["length"] = length
S["meas_train"] = np.round(meas_share, 4)
S["good"] = (meas_share >= 0.5).astype(int)
MAX_GAP_MI = 5.0
nb = chain(S.fwy.values, S["dir"].to_numpy(dtype=object), S.abs_pm.values, S.good.values.astype(bool))
for k, j in nb.items():
    far = (j >= 0) & (np.abs(S.abs_pm.values[np.maximum(j, 0)] - S.abs_pm.values) > MAX_GAP_MI * int(k[-1]))
    j[far] = -1
    S[k] = j
# the first version's convention (live.py): neighbours among all mainline stations
nb1 = chain(S.fwy.values, S["dir"].to_numpy(dtype=object), S.abs_pm.values, np.ones(N, bool))
for k in ("dn1", "up1", "dn2", "up2"):
    j = nb1[k]
    far = (j >= 0) & (np.abs(S.abs_pm.values[np.maximum(j, 0)] - S.abs_pm.values) > MAX_GAP_MI * int(k[-1]))
    j[far] = -1
nb1["dn2"][nb1["dn1"] < 0] = -1
nb1["up2"][nb1["up1"] < 0] = -1
for k in ("dn1", "up1", "dn2", "up2"):
    S["v1_" + k] = nb1[k]
S.to_csv(sp, index=False, lineterminator="\n")

# ---------------------------------------------------------------- crashes (time, place, route, direction only)
cp_ = os.path.join(WORK, "crashes.csv")
if not os.path.exists(cp_):
    src = os.path.join(ARCH, "crashes_2026.csv")
    h = pd.read_csv(src, nrows=0)
    want = {"Collision Id": "cid", "Crash Date Time": "t", "Latitude": "lat", "Longitude": "lon",
            "PrimaryRoad": "road", "IsFreeway": "fwy_flag", "IsDeleted": "deleted"}
    use = [c for c in h.columns if c.strip() in want]
    d = pd.read_csv(src, usecols=use, dtype=str)
    d = d.rename(columns={c: want[c.strip()] for c in use})
    n_all = len(d)
    d["t"] = pd.to_datetime(d.t, format="%m/%d/%Y %I:%M:%S %p", errors="coerce")
    d = d[(d.deleted != "True") & d.t.notna()].drop_duplicates("cid")
    n_dedup = len(d)
    d = d[(d.t >= T0 - pd.Timedelta(minutes=BUF_MIN)) & (d.t < T0 + pd.Timedelta(days=NDAYS, minutes=BUF_MIN))]
    n_span = len(d)
    d["lat"] = pd.to_numeric(d.lat, errors="coerce")
    d["lon"] = -pd.to_numeric(d.lon, errors="coerce").abs()
    n_fwyflag_nocoord = int(((d.fwy_flag == "True") & ~(d.lat.notna() & d.lon.notna())).sum())
    n_fwyflag = int((d.fwy_flag == "True").sum())
    d = d[d.lat.between(32, 42.5) & d.lon.between(-125, -114)].copy()
    routes = set(S.fwy.unique().tolist())
    pat = re.compile(r"(?:\bI|\bUS|\bSR|\bRT|\bRTE|\bROUTE|\bHWY|\bHIGHWAY|\bINTERSTATE|\bSTATE\s+ROUTE|\bCA)"
                     r"[\s\-\.]*0*(\d{1,3})\b(.*)")
    dpat = re.compile(r"\b([NSEW])\s*[/\.]?\s*B\b|\b(NORTH|SOUTH|EAST|WEST)\s*BOUND")

    def parse(x):
        mm_ = pat.search(x)
        if not mm_ or int(mm_.group(1)) not in routes:
            return (0, "")
        dm = dpat.search(mm_.group(2))
        return (int(mm_.group(1)), (dm.group(1) or dm.group(2)[0]) if dm else "")

    pr = d.road.fillna("").str.upper().map(parse)
    d["route"] = pr.map(lambda x: x[0])
    d["dir"] = pr.map(lambda x: x[1])
    d["tmin"] = ((d.t - T0) / pd.Timedelta(minutes=1)).round().astype(int)
    d["fwy_flag"] = (d.fwy_flag == "True").astype(int)
    d = d.sort_values("tmin").reset_index(drop=True)
    d[["tmin", "lat", "lon", "route", "dir", "fwy_flag"]].to_csv(cp_, index=False, lineterminator="\n")
    write_json(os.path.join(WORK, "crash_info.json"),
               {"rows_2026": n_all, "after_removing_deleted_and_duplicate_ids": n_dedup,
                "rows_1nov_28dec": n_span, "with_coordinates_in_california": len(d),
                "freeway_flag_rows_in_span": n_fwyflag, "freeway_flag_rows_without_coordinates": n_fwyflag_nocoord,
                "route_read": int((d.route > 0).sum()), "of_which_direction_read": int((d["dir"] != "").sum()),
                "freeway_flag_but_no_route_read": int(((d.route == 0) & (d.fwy_flag == 1)).sum())})
C = pd.read_csv(cp_, keep_default_na=False)
if os.path.exists(os.path.join(WORK, "build_info.json")) and os.path.exists(os.path.join(WORK, "buffer.dat")):
    print("crash pairs and buffer already built")
    raise SystemExit
ok_s = np.isfinite(S.lat.values) & np.isfinite(S.lon.values)
tree = cKDTree(xyz(np.where(ok_s, S.lat.values, 0.0), np.where(ok_s, S.lon.values, 0.0)))
cx = xyz(C.lat.values, C.lon.values)
# near pairs
ci, si, dd = [], [], []
lists = tree.query_ball_point(cx, D_MAIN)
sf, sd = S.fwy.values, S["dir"].to_numpy(dtype=object)
sxyz = tree.data
for c, (ls, r, dr) in enumerate(zip(lists, C.route.values, C["dir"].values)):
    if r == 0 or not ls:
        continue
    for s in ls:
        if ok_s[s] and sf[s] == r and (dr == "" or dr == sd[s]):
            ci.append(c); si.append(s); dd.append(np.linalg.norm(cx[c] - sxyz[s]))
ci, si, dd = np.array(ci, np.int64), np.array(si, np.int64), np.array(dd, np.float32)
np.savez(os.path.join(WORK, "pairs.npz"), ci=ci, si=si, dist=dd)
# buffer: any crash within 3 km and 90 min of the alarm time
B = np.zeros((NT, N), bool)
lists = tree.query_ball_point(cx, BUF_M)
lo, hi = alarm_window(C.tmin.values, BUF_MIN, BUF_MIN)
for c, ls in enumerate(lists):
    if ls:
        a, b = max(lo[c], 0), min(hi[c], NT - 1)
        if a <= b:
            B[a:b + 1, np.asarray(ls)] = True
with open(os.path.join(WORK, "buffer.dat"), "wb") as f_:
    B.tofile(f_)

# ---------------------------------------------------------------- counts per period
info = {"stations_mainline": N, "by_district": S.groupby("district").size().to_dict(),
        "good_stations_by_district (measuring at least half of the train span)":
            S.groupby("district").good.sum().to_dict(), "periods": {}}
day_c = C.tmin.values // 1440
near_c = np.zeros(len(C), bool)
near_c[ci] = True
dist_c = np.zeros(len(C), np.int64)
o = np.argsort(-dd)
dist_c[ci[o]] = S.district.values[si[o]]              # district of the nearest station
for name, (a, b) in SPANS.items():
    m = (day_c >= a) & (day_c < b)
    info["periods"][name] = {
        "days": b - a, "crashes_with_coordinates": int(m.sum()), "route_read": int((m & (C.route.values > 0)).sum()),
        "within_800m_of_a_mainline_station_same_route_and_direction": int((m & near_c).sum()),
        "per_day": round(float((m & near_c).sum() / (b - a)), 1),
        "by_district_of_nearest_station": {int(k): int(v) for k, v in
                                           pd.Series(dist_c[m & near_c]).value_counts().sort_index().items()}}
write_json(os.path.join(WORK, "build_info.json"), info)
print(open(os.path.join(WORK, "build_info.json")).read())
print(open(os.path.join(WORK, "crash_info.json")).read())
