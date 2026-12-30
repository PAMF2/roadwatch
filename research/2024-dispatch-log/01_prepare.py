"""Build the working arrays from the XTraffic files.

  python 01_prepare.py tables        sensors.csv (mainline, ordered along each road, neighbours), incidents.csv
  python 01_prepare.py month 10      copy one month of the mainline series into the time-major float16 arrays
  python 01_prepare.py profile       usual value per sensor and time of week from the EARLIER weeks only
"""
import os
import sys
import warnings

import numpy as np
import pandas as pd

from common import (DATA, WORK, EPOCH, MONTHS, T_ALL, WEEK, PROF_WEEKS, PROF_MIN, chain, is_collision, is_l2, mm,
                    sensors)


def tables():
    m = pd.read_csv(os.path.join(DATA, "sensor_meta_feature.csv"), sep="\t")
    order = np.load(os.path.join(DATA, "node_order.npy"))
    pos = pd.Series(np.arange(len(order)), index=order)
    m["row"] = pos.reindex(m.station_id).values
    s = m[(m.Type == "Mainline") & m.Lat.notna() & m.Lng.notna() & m.row.notna()].copy()
    s = pd.DataFrame({"id": s.station_id.values, "row": s.row.values.astype(int), "district": s.District.values,
                      "fwy": s.Fwy.values.astype(int), "dir": s.Direction.values, "abs_pm": s["Abs PM"].values,
                      "lat": s.Lat.values, "lon": s.Lng.values})
    s = s.sort_values(["fwy", "dir", "abs_pm", "id"]).reset_index(drop=True)
    nb = chain(s.fwy.values, s["dir"].values, s.abs_pm.values)
    for k, j in nb.items():
        s[k] = j
    for k, c in (("up1", "dist_up"), ("dn1", "dist_dn")):
        j = s[k].values
        s[c] = np.where(j >= 0, np.abs(s.abs_pm.values[np.maximum(j, 0)] - s.abs_pm.values), np.nan)
    s.to_csv(os.path.join(WORK, "sensors.csv"), index=False, lineterminator="\n")
    print("mainline sensors", len(s), "with upstream", (s.up1 >= 0).sum(), "with downstream", (s.dn1 >= 0).sum())

    i = pd.read_csv(os.path.join(DATA, "incidents_y2024.csv"), sep="\t", low_memory=False)
    t = pd.to_datetime(i.dt, format="%m/%d/%Y %H:%M:%S", errors="coerce")
    lat = pd.to_numeric(i.Latitude, errors="coerce")
    lon = pd.to_numeric(i.Longitude, errors="coerce")
    d = i.Freeway_direction.str.upper()
    o = pd.DataFrame({"id": i.incident_id, "tmin": (t - EPOCH) / pd.Timedelta(minutes=1), "fwy": i.Fwy,
                      "dir": d.where(d.isin(["N", "S", "E", "W"])), "abs_pm": i["Abs PM"], "lat": lat, "lon": lon,
                      "duration": i.duration, "desc": i.DESCRIPTION,
                      "col": is_collision(i.DESCRIPTION.astype(str)).astype(int),
                      "l2": is_l2(i.DESCRIPTION.astype(str), i.duration.values).astype(int)})
    n0 = len(o)
    o = o[o.tmin.notna() & o.lat.notna() & o.lon.notna() & (o.tmin >= -180) & (o.tmin < T_ALL * 5 + 180)]
    o = o[(o.lat.between(32, 42.5)) & (o.lon.between(-125, -114))].sort_values("tmin").reset_index(drop=True)
    o["fwy"] = o.fwy.fillna(-1).astype(int)
    o.to_csv(os.path.join(WORK, "incidents.csv"), index=False, lineterminator="\n")
    print("incidents 2024", n0, "kept Sep-Dec with time and coordinates", len(o), "collisions", int(o.col.sum()),
          "second label", int(o.l2.sum()))


def month(mo):
    s = sensors()
    n = len(s)
    g0 = 0
    for m_, d_ in MONTHS:
        if m_ == mo:
            days = d_
            break
        g0 += d_ * 288
    T = days * 288
    src = np.load(os.path.join(DATA, f"2024_p{mo:02d}.npy"), mmap_mode="r")
    assert src.shape == (16972, T, 3), src.shape
    out = [np.empty((T, n), np.float16) for _ in range(3)]            # flow, occupancy, speed
    rows = s.row.values
    order = np.argsort(rows)
    for a in range(0, n, 400):
        j = order[a:a + 400]
        blk = np.asarray(src[rows[j]])                                # (400, T, 3) float64
        for c in range(3):
            out[c][:, j] = blk[:, :, c].T
    miss = ~(out[2] > 0)                                              # speed 0 = no value
    for c, name in ((2, "V"), (1, "O"), (0, "Q")):
        out[c][miss] = np.nan
        A = mm(name, "r+" if os.path.exists(os.path.join(WORK, name + ".f16")) else "w+", n)
        A[g0:g0 + T] = out[c]
        A.flush()
        del A
    print("month", mo, "steps", T, "missing share", round(float(miss.mean()), 4),
          "sensors never reporting", int(miss.all(0).sum()))
    open(os.path.join(WORK, f"month_{mo:02d}.done"), "w").write("ok")


def clean():
    """PeMS fills gaps with estimates. One kind can be seen (02_check.py): the value of the week before copied
    exactly, in all three columns. A step is 'estimated' when the speed equals the speed one week earlier at this
    step and at the step before (first week: one week later instead). Estimated steps are set to missing in all
    three arrays, so they are neither trained on, nor scored, nor used as neighbours or in the profile."""
    n = len(sensors())
    V = mm("V", "r", n)
    est = np.lib.format.open_memmap(os.path.join(WORK, "est.npy"), "w+", bool, (T_ALL, n))
    tot = 0
    for a in range(0, T_ALL, 2016):
        b = min(a + 2016, T_ALL)
        a1 = max(a - 1, 0)
        cur = np.asarray(V[a1:b])
        ref = np.asarray(V[a1 - WEEK:b - WEEK]) if a1 - WEEK >= 0 else np.asarray(V[a1 + WEEK:b + WEEK])
        eq = cur == ref
        e = eq.copy()
        e[1:] &= eq[:-1]
        if a1 == a:
            e[0] = eq[0] & eq[1]
        est[a:b] = e[a - a1:]
        tot += int(e[a - a1:].sum())
    est.flush()
    share_month = tot / (T_ALL * n)
    del V
    for name in ("V", "O", "Q"):
        A = mm(name, "r+", n)
        for a in range(0, T_ALL, 2016):
            blk = np.asarray(A[a:a + 2016]).copy()
            blk[np.asarray(est[a:a + 2016])] = np.nan
            A[a:a + 2016] = blk
        A.flush()
        del A
    # neighbours among the sensors that measure at least half of the train span
    from common import SPANS
    g0, g1 = SPANS["train"]
    V = mm("V", "r", n)
    alive = np.zeros(n)
    for a in range(g0, g1, 2016):
        alive += np.isfinite(np.asarray(V[a:min(a + 2016, g1)])).sum(0)
    alive = alive / (g1 - g0) >= 0.5
    s = sensors()
    nb = chain(s.fwy.values, s["dir"].values, s.abs_pm.values, alive)
    for k, j in nb.items():
        s[k] = j
    for k, c in (("up1", "dist_up"), ("dn1", "dist_dn")):
        j = s[k].values
        s[c] = np.where(j >= 0, np.abs(s.abs_pm.values[np.maximum(j, 0)] - s.abs_pm.values), np.nan)
    s["alive"] = alive.astype(int)
    s.to_csv(os.path.join(WORK, "sensors.csv"), index=False, lineterminator="\n")
    print("estimated share of sensor-steps (all four months)", round(share_month, 4), "; sensors measuring at least "
          "half of the train span", int(alive.sum()), "of", n, "; with upstream", int((s.up1 >= 0).sum()),
          "with downstream", int((s.dn1 >= 0).sum()))
    open(os.path.join(WORK, "clean.done"), "w").write("ok")


def profile():
    """Usual value at step g = median of the same step in the previous 6 weeks (at least 3 present), then a
    3-step running mean. Uses only earlier weeks, so it can be built the same way for live use."""
    if not os.path.exists(os.path.join(WORK, "clean.done")):
        raise SystemExit("run 'clean' first")
    n = len(sensors())
    todo = [p for p in (("V", "PV"), ("O", "PO"), ("Q", "PQ")) if len(sys.argv) < 3 or p[0] == sys.argv[2]]
    for src, dst in todo:
        A = mm(src, "r", n)
        P = mm(dst, "w+", n)
        P[:] = np.nan
        for g0 in range(0, T_ALL, 288):
            if g0 < WEEK * PROF_MIN:
                continue
            st = []
            for k in range(1, PROF_WEEKS + 1):
                a = g0 - k * WEEK
                if a < 0:
                    break
                lo, hi = max(a - 1, 0), min(a + 289, T_ALL)
                x = np.asarray(A[lo:hi], np.float32)
                if a - 1 < 0:
                    x = np.vstack([np.full((1, n), np.nan, np.float32), x])
                if a + 289 > T_ALL:
                    x = np.vstack([x, np.full((1, n), np.nan, np.float32)])
                st.append(x)
            st = np.sort(np.stack(st), 0)                             # (k, 290, n), missing last
            cnt = np.isfinite(st).sum(0)
            lo = np.take_along_axis(st, np.maximum(cnt - 1, 0)[None] // 2, 0)[0]
            hi = np.take_along_axis(st, (cnt // 2)[None].clip(max=st.shape[0] - 1), 0)[0]
            med = 0.5 * (lo + hi)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                med[cnt < PROF_MIN] = np.nan
                sm = np.nanmean(np.stack([med[:-2], med[1:-1], med[2:]]), 0)
            sm[np.isnan(med[1:-1])] = np.nan
            P[g0:g0 + 288] = sm
        P.flush()
        print(dst, "done")


if __name__ == "__main__":
    if sys.argv[1] == "tables":
        tables()
    elif sys.argv[1] == "month":
        month(int(sys.argv[2]))
    elif sys.argv[1] == "clean":
        clean()
    else:
        profile()
