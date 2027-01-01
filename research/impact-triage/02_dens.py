"""Delay per station-step of 2024 (plan section 2).

  python 02_dens.py        resumable per day

work/q.dat   gross q = flow x max(0, 1/max(speed, 5) - 1/usual speed), float16 [days D_LO..D_HI-1 x 288, 8601], NaN where the
             station is not measuring or has no usual speed
work/e.dat   net e = q - mean of q of the same station and clock 7..28 days earlier and later (at least two), same layout
work/hist_fit.npz   FIT-span sums per (weekday / weekend, hour, station) of speed, flow, q and the count of measuring steps
                    (for an incident of the FIT span, 03_extract.py takes its own day out of these sums)"""
import os
import time

import numpy as np

import tr
from core import day_hist

N = tr.NST[2024]
ND = tr.D_HI - tr.D_LO


def gross(d):
    a, b = d * tr.DAY, (d + 1) * tr.DAY
    V = tr.rd(tr.W24, "speed", a, b, N).astype(np.float32)
    F = tr.rd(tr.W24, "flow", a, b, N).astype(np.float32)
    U = tr.rd(tr.W24, "u_speed", a, b, N).astype(np.float32)
    M = (tr.rd(tr.W24, "obs", a, b, N, np.uint8) >= 50) & np.isfinite(V) & np.isfinite(F)
    ok = M & np.isfinite(U) & (U > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        Q = F * np.maximum(0.0, 1.0 / np.maximum(V, tr.VMIN) - 1.0 / U)
    Q[~ok] = np.nan
    return Q, V, F, M


def rdq(name, d):
    """Day d (2024 world) of work/q.dat or e.dat as float32, NaN outside the usable days."""
    return tr.rd(tr.WORK, name, (d - tr.D_LO) * tr.DAY, (d - tr.D_LO + 1) * tr.DAY, N, nsteps=ND * tr.DAY).astype(np.float32)


def put(f, d, A):
    f.seek((d - tr.D_LO) * tr.DAY * N * 2)
    f.write(A.astype(np.float16).tobytes())


def main():
    fp = f"{tr.WORK}/dens_done.npy"
    done = np.load(fp) if os.path.exists(fp) else np.zeros((2, ND), bool)
    for name in ("q", "e"):
        p = f"{tr.WORK}/{name}.dat"
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.truncate(ND * tr.DAY * N * 2)
    t0 = time.time()
    hp = f"{tr.WORK}/hist_fit.npz"
    need_hist = not os.path.exists(hp)
    H = np.zeros((4, 2, 24, N), np.float64)
    with open(f"{tr.WORK}/q.dat", "r+b") as f:
        for d in range(tr.D_LO, tr.D_HI):
            fit = tr.SPANS["FIT"][0] <= d < tr.SPANS["FIT"][1]
            if done[0, d - tr.D_LO] and not (fit and need_hist):
                continue
            Q, V, F, M = gross(d)
            if not done[0, d - tr.D_LO]:
                put(f, d, Q)
                done[0, d - tr.D_LO] = True
            if fit:
                H[:, int((d + 6) % 7 >= 5)] += day_hist(Q, V, F, M)
            if (d - tr.D_LO) % 20 == 0:
                f.flush()
                np.save(fp, done)
                print("q day", d, round(time.time() - t0), "s", flush=True)
    np.save(fp, done)
    if need_hist:
        np.savez(hp + ".tmp.npz", H=H.astype(np.float32))
        os.replace(hp + ".tmp.npz", hp)
    with open(f"{tr.WORK}/e.dat", "r+b") as f:
        for d in range(tr.D_LO, tr.D_HI):
            if done[1, d - tr.D_LO]:
                continue
            Q = rdq("q", d)
            s = np.zeros(Q.shape, np.float32)
            c = np.zeros(Q.shape, np.int8)
            for k in tr.SHIFTS:
                if tr.D_LO <= d + k < tr.D_HI:
                    X = rdq("q", d + k)
                    ok = np.isfinite(X)
                    s[ok] += X[ok]
                    c += ok
            E = Q - s / np.maximum(c, 1)
            E[c < 2] = np.nan
            put(f, d, E)
            done[1, d - tr.D_LO] = True
            if (d - tr.D_LO) % 20 == 0:
                f.flush()
                np.save(fp, done)
                print("e day", d, round(time.time() - t0), "s", flush=True)
    np.save(fp, done)
    print("done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
