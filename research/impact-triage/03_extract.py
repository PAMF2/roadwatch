"""Per-incident series and zone values for a set of incidents of 2024 (plan sections 2-4).

  python 03_extract.py COL|ALL|COLP [months]     one file per calendar month, skipped when it exists

Writes work/x_<SET>_<MM>.npz: row (row of work/events_<SET>.csv), ser, tot, zone, pp (see core.extract)."""
import os
import sys
import time

import numpy as np
import pandas as pd

import core
import tr

N = tr.NST[2024]
ND = tr.D_HI - tr.D_LO


def block24(lo, hi):
    f32 = lambda name: tr.rd(tr.W24, name, lo, hi, N).astype(np.float32)
    B = {"V": f32("speed"), "F": f32("flow"), "O": f32("occ"), "U": f32("u_speed"), "UF": f32("u_flow"), "UO": f32("u_occ")}
    B["M"] = (tr.rd(tr.W24, "obs", lo, hi, N, np.uint8) >= 50) & np.isfinite(B["V"]) & np.isfinite(B["F"])
    off = tr.D_LO * tr.DAY
    for k, name in (("Q", "q"), ("E", "e")):
        B[k] = tr.rd(tr.WORK, name, lo - off, hi - off, N, nsteps=ND * tr.DAY).astype(np.float32)
    return B


def main():
    name = sys.argv[1]
    months = [int(m) for m in sys.argv[2:]] or list(range(3, 13))
    done = np.load(f"{tr.WORK}/dens_done.npy")
    assert done.all(), "02_dens.py has not finished"
    Ev = pd.read_csv(f"{tr.WORK}/events_{name}.csv", usecols=["tmin", "chain", "x"])
    i0 = (Ev.tmin.values // 5).astype(np.int64)
    ch, x = Ev.chain.values.astype(np.int64), Ev.x.values.astype(np.float64)
    S = tr.stations(2024)
    _, xs, order, cs, ce, _ = tr.chains(S)
    geo = (order, cs, ce, xs)
    H = np.load(f"{tr.WORK}/hist_fit.npz")["H"].astype(np.float64)
    last = tr.D_HI * tr.DAY - 36
    t0 = time.time()
    for mo in months:
        out = f"{tr.WORK}/x_{name}_{mo:02d}.npz"
        if os.path.exists(out):
            continue
        d0 = max(tr.D(2024, f"2024-{mo:02d}-01"), tr.D_LO)
        d1 = tr.D_HI if mo == 12 else tr.D(2024, f"2024-{mo + 1:02d}-01")
        parts = []
        for d in range(d0, d1):
            lo, hi = d * tr.DAY + tr.REL0, (d + 1) * tr.DAY + 36
            B = block24(lo, hi)
            sel = np.nonzero((i0 >= d * tr.DAY) & (i0 < (d + 1) * tr.DAY) & (i0 <= last) & (ch >= 0))[0]
            cov = np.nonzero((i0 > lo - 36) & (i0 < hi) & (ch >= 0))[0]
            own = None
            if tr.SPANS["FIT"][0] <= d < tr.SPANS["FIT"][1]:
                a = -tr.REL0
                own = core.day_hist(B["Q"][a:a + tr.DAY], B["V"][a:a + tr.DAY], B["F"][a:a + tr.DAY], B["M"][a:a + tr.DAY])
            hist = core.hist_tables(H, own, int((d + 6) % 7 >= 5))
            r = core.run(ch[sel], x[sel], i0[sel] - lo, ch[cov], x[cov], i0[cov] - lo, geo, B, hist)
            parts.append((sel,) + r)
            if (d - d0) % 10 == 0:
                print(name, mo, "day", d, len(sel), round(time.time() - t0), "s", flush=True)
        np.savez(out + ".tmp.npz", row=np.concatenate([p[0] for p in parts]), ser=np.concatenate([p[1] for p in parts]),
                 tot=np.concatenate([p[2] for p in parts]), zone=np.concatenate([p[3] for p in parts]),
                 pp=np.concatenate([p[4] for p in parts]))
        os.replace(out + ".tmp.npz", out)
        print(name, "month", mo, "done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
