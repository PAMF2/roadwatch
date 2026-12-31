"""Tables, truth keys and the June-August arrays (same rules as DetectorXT's 01_prepare.py).

  python 01_prepare.py tables       sensors.csv (+ lanes, rural), incidents.csv (whole 2024), truth.npz
  python 01_prepare.py month 8      copy one month of the mainline series into work/su_{V,O,Q}.f16
  python 01_prepare.py clean        estimated steps (copies of the week before) -> missing
  python 01_prepare.py profile      usual value for August from the 6 earlier weeks
  python 01_prepare.py alive        sensors measuring at least half of each span
"""
import os
import sys
import warnings

import numpy as np
import pandas as pd

from pc import (DATA, WORK, XT, XTW, Y0, DAY, WEEK, N, M, SPANS, World, ball_pairs, sensors, write_json, xyz)

COLLISION_WORDS = ("collision", "hit and run")
L2_WORDS = COLLISION_WORDS + ("sig alert", "traffic break", "closure", "car fire", "spinout", "fatality",
                              "jumper", "traffic control")
WORKS_WORDS = ("closure", "construction", "maintenance", "traffic control")
SU_MONTHS = [(6, 30), (7, 31), (8, 31)]
D_MI = 10.0 / 1.609344


def words(desc, ws):
    d = desc.str.lower()
    m = np.zeros(len(d), bool)
    for w in ws:
        m |= d.str.contains(w, regex=False).fillna(False).values
    return m


def tables():
    s = pd.read_csv(XTW + "/sensors.csv")
    meta = pd.read_csv(XT + "/data/sensor_meta_feature.csv", sep="\t").set_index("station_id")
    mm_ = meta.reindex(s.id.values)
    rw = pd.to_numeric(mm_["Road Width"].astype(str).str.replace(" ft", "", regex=False), errors="coerce").values
    lw = pd.to_numeric(mm_["Lane Width"].astype(str).str.replace(" ft", "", regex=False), errors="coerce").values
    with np.errstate(invalid="ignore", divide="ignore"):
        s["lanes"] = np.clip(np.round(rw / lw), 1, 8)
    s["rural"] = (mm_["Population"].values == "Rural").astype(int)
    s.to_csv(os.path.join(WORK, "sensors.csv"), index=False, lineterminator="\n")
    print("sensors", len(s), "lanes", s.lanes.value_counts(dropna=False).to_dict(), "rural", int(s.rural.sum()))

    i = pd.read_csv(XT + "/data/incidents_y2024.csv", sep="\t", low_memory=False)
    t = pd.to_datetime(i.dt, format="%m/%d/%Y %H:%M:%S", errors="coerce")
    d = i.Freeway_direction.str.upper()
    desc = i.DESCRIPTION.astype(str)
    o = pd.DataFrame({"id": i.incident_id, "t": (t - Y0) / pd.Timedelta(minutes=1), "fwy": i.Fwy,
                      "dir": d.where(d.isin(["N", "S", "E", "W"])), "abs_pm": i["Abs PM"],
                      "lat": pd.to_numeric(i.Latitude, errors="coerce"),
                      "lon": pd.to_numeric(i.Longitude, errors="coerce"), "duration": i.duration, "desc": desc,
                      "col": words(desc, COLLISION_WORDS).astype(int),
                      "works": words(desc, WORKS_WORDS).astype(int)})
    haz = desc.str.lower().str.contains("traffic hazard", regex=False).values & (o.duration.fillna(0).values >= 30)
    o["l2"] = (words(desc, L2_WORDS) | haz).astype(int)
    n0 = len(o)
    o = o[o.t.notna() & o.lat.between(32, 42.5) & o.lon.between(-125, -114)]
    o = o[o.t >= (pd.Timestamp("2024-05-01") - Y0) / pd.Timedelta(minutes=1)].sort_values("t").reset_index(drop=True)
    o["t"] = np.round(o.t).astype(np.int64)
    o["fwy"] = o.fwy.fillna(-1).astype(int)
    o.to_csv(os.path.join(WORK, "incidents.csv"), index=False, lineterminator="\n")
    print("incidents 2024", n0, "kept May-December with time and place", len(o), "collisions", int(o["col"].sum()))

    t = o.t.values
    ii, ss = ball_pairs(o, s, 3000.0)
    same = o.fwy.values[ii] == s.fwy.values[ss]
    z = {"p3_i": ii[same], "p3_s": ss[same]}

    def keys(i_, s_, m=None):
        if m is not None:
            i_, s_ = i_[m], s_[m]
        return np.sort(s_.astype(np.int64) * M + t[i_])

    z["K_any3"] = keys(ii, ss, same)
    z["K_col3"] = keys(ii, ss, same & (o["col"].values[ii] == 1))
    z["K_x3"] = keys(ii, ss, ~same)                                   # another road within 3 km
    c = o[o["col"] == 1]
    ci, cs = ball_pairs(c, s, 800.0)
    cdir = c["dir"].fillna("").values[ci]
    ok = (c.fwy.values[ci] == s.fwy.values[cs]) & ((cdir == "") | (cdir == s["dir"].values[cs]))
    z["K_c"] = np.sort(cs[ok].astype(np.int64) * M + c.t.values[ci[ok]])
    # along the road by postmile: every (incident, sensor) of the same route number within 10 km
    pi, ps = [], []
    for f, grp in s.groupby("fwy"):
        inc_f = np.nonzero((o.fwy.values == f) & o.abs_pm.notna().values)[0]
        if not len(inc_f):
            continue
        idx = grp.index.values[np.argsort(grp.abs_pm.values, kind="stable")]
        pm = s.abs_pm.values[idx]
        lo = np.searchsorted(pm, o.abs_pm.values[inc_f] - D_MI, "left")
        hi = np.searchsorted(pm, o.abs_pm.values[inc_f] + D_MI, "right")
        cnt = hi - lo
        pi.append(np.repeat(inc_f, cnt))
        ps.append(idx[np.concatenate([np.arange(a, b) for a, b in zip(lo, hi)]) if cnt.sum() else np.zeros(0, int)])
    pi, ps = np.concatenate(pi), np.concatenate(ps)
    off = (o.abs_pm.values[pi] - s.abs_pm.values[ps]) * np.where(s["dir"].isin(["N", "E"]).values[ps], 1.0, -1.0)
    idir = o["dir"].fillna("").values[pi]
    dirok = (idir == "") | (idir == s["dir"].values[ps])
    z["K_d"] = keys(pi, ps, dirok & (off >= -0.5) & (off <= D_MI))    # rule (d): downstream of the sensor
    z["K_pm10"] = keys(pi, ps)                                        # same route within 10 km, either way
    z["K_works"] = keys(pi, ps, o.works.values[pi] == 1)
    np.savez(os.path.join(WORK, "truth.npz"), **z)
    print({k: len(v) for k, v in z.items()})


class Parts:
    """A monthly file read straight from its downloaded byte ranges (data/pMM.partK, in order), without
    joining them on disk: the file is a 128-byte numpy header followed by float64 (sensor, step, 3)."""

    def __init__(self, mo):
        import glob
        fs = sorted(glob.glob(os.path.join(DATA, f"p{mo:02d}.part*")), key=lambda p: int(p.rsplit("part", 1)[1]))
        self.files = [open(f, "rb") for f in fs]
        self.sizes = np.array([os.path.getsize(f) for f in fs])
        self.starts = np.r_[0, np.cumsum(self.sizes)]
        f = self.files[0]
        ver = np.lib.format.read_magic(f)
        self.shape, fortran, dt = np.lib.format.read_array_header_1_0(f) if ver == (1, 0) else np.lib.format.read_array_header_2_0(f)
        assert not fortran and dt == np.dtype("<f8")
        self.off = f.tell()
        self.rowbytes = self.shape[1] * self.shape[2] * 8
        assert self.off + self.shape[0] * self.rowbytes == self.starts[-1], "size of the parts does not match the header"

    def read(self, pos, n):
        out = bytearray()
        while n > 0:
            k = int(np.searchsorted(self.starts, pos, "right") - 1)
            f = self.files[k]
            f.seek(pos - self.starts[k])
            b = f.read(min(n, int(self.starts[k + 1] - pos)))
            out += b
            pos += len(b)
            n -= len(b)
        return bytes(out)

    def row(self, i):
        return np.frombuffer(self.read(self.off + int(i) * self.rowbytes, self.rowbytes), "<f8").reshape(self.shape[1], self.shape[2])


def month(mo):
    s = sensors()
    w = World("su")
    g0 = 0
    for m_, d_ in SU_MONTHS:
        if m_ == mo:
            days = d_
            break
        g0 += d_ * DAY
    T = days * DAY
    src = Parts(mo)
    assert src.shape == (16972, T, 3), src.shape
    out = [np.empty((T, N), np.float16) for _ in range(3)]            # flow, occupancy, speed
    rows = s.row.values
    for j in np.argsort(rows):
        blk = src.row(rows[j])                                        # (T, 3) float64
        for c in range(3):
            out[c][:, j] = blk[:, c]
    miss = ~(out[2] > 0)                                              # speed 0 = no value
    for c, name in ((2, "V"), (1, "O"), (0, "Q")):
        out[c][miss] = np.nan
        A = w.mm(name, "r+" if os.path.exists(w.path(name)) else "w+")
        A[g0:g0 + T] = out[c]
        A.flush()
        del A
    print("month", mo, "steps", T, "missing share", round(float(miss.mean()), 4))
    open(os.path.join(WORK, f"month_{mo:02d}.done"), "w").write("ok")


def clean():
    w = World("su")
    T = w.T
    V = w.mm("V")
    est = np.lib.format.open_memmap(os.path.join(WORK, "su_est.npy"), "w+", bool, (T, N))
    tot = 0
    for a in range(0, T, WEEK):
        b = min(a + WEEK, T)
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
    del V
    w._mm = {}
    for name in ("V", "O", "Q"):
        A = w.mm(name, "r+")
        for a in range(0, T, WEEK):
            blk = np.asarray(A[a:a + WEEK]).copy()
            blk[np.asarray(est[a:a + WEEK])] = np.nan
            A[a:a + WEEK] = blk
        A.flush()
        del A
    print("estimated share of sensor-steps June-August", round(tot / (T * N), 4))
    open(os.path.join(WORK, "clean.done"), "w").write("ok")


def profile(span="aug"):
    """Usual values for the days of a span of the June-August block (aug: first run, creates the files;
    jul: added later, writes only the July rows)."""
    assert os.path.exists(os.path.join(WORK, "clean.done"))
    w = World("su")
    T = w.T
    first, last = (SPANS["aug"][1] - DAY, T) if span == "aug" else (SPANS["jul"][1], SPANS["aug"][1] - DAY)
    for src, dst in (("V", "PV"), ("O", "PO"), ("Q", "PQ")):
        A = w.mm(src)
        if span == "aug":
            P = w.mm(dst, "w+")
            P[:] = np.nan
        else:
            P = w.mm(dst, "r+")
        for g0 in range(first, last, DAY):
            st = []
            for k in range(1, 7):
                a = g0 - k * WEEK
                if a < 0:
                    break
                lo, hi = max(a - 1, 0), min(a + 289, T)
                x = np.asarray(A[lo:hi], np.float32)
                if a - 1 < 0:
                    x = np.vstack([np.full((1, N), np.nan, np.float32), x])
                st.append(x)
            st = np.sort(np.stack(st), 0)
            cnt = np.isfinite(st).sum(0)
            lo = np.take_along_axis(st, np.maximum(cnt - 1, 0)[None] // 2, 0)[0]
            hi = np.take_along_axis(st, (cnt // 2)[None].clip(max=st.shape[0] - 1), 0)[0]
            med = 0.5 * (lo + hi)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                med[cnt < 3] = np.nan
                sm = np.nanmean(np.stack([med[:-2], med[1:-1], med[2:]]), 0)
            sm[np.isnan(med[1:-1])] = np.nan
            P[g0:g0 + DAY] = sm
        P.flush()
        del P
        w._mm = {}
        print(dst, "done", flush=True)


def alive():
    out = {}
    for span in ("train", "val", "aug"):
        wn, g0, g1 = SPANS[span]
        if span == "aug" and not os.path.exists(os.path.join(WORK, "clean.done")):
            continue
        w = World(wn)
        cnt = np.zeros(N)
        for a in range(g0, g1, DAY):
            cnt += np.isfinite(w.blk("V", a, min(a + DAY, g1))).sum(0)
        al = cnt / (g1 - g0) >= 0.5
        np.save(os.path.join(WORK, f"alive_{span}.npy"), al)
        out[span] = {"alive": int(al.sum()), "measured_share": float(cnt.sum() / ((g1 - g0) * N))}
    print(out)
    write_json(os.path.join(WORK, "alive.json"), out)


if __name__ == "__main__":
    k = sys.argv[1]
    if k == "month":
        month(int(sys.argv[2]))
    else:
        if k == "profile":
            profile(sys.argv[2] if len(sys.argv) > 2 else "aug")
        else:
            {"tables": tables, "clean": clean, "alive": alive}[k]()
