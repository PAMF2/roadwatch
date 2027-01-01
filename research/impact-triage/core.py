"""Per-incident extraction from a block of sensor arrays (plan sections 2-4). Used for 2024 (03_extract.py) and for the
2026 days (08_y2026.py): the same code reads both.

A block = float32 arrays [T, stations] for consecutive steps: V speed, F flow, O occupancy, U / UF / UO usual values,
M measuring (bool), Q gross delay per mile, E net delay per mile (NaN = does not enter the outcome)."""
import numpy as np
from numba import njit

import tr

NSER, NP_ = 8, 16
ZQ = 8
MAXS = 2000


@njit(cache=False)
def cover(cnt, ev_chain, ev_x, ev_i, order, cs, ce, xs, down, n_up):
    """cnt[t, s] += 1 for every incident whose stretch holds station s and whose three hours hold step t."""
    T = cnt.shape[0]
    for e in range(len(ev_chain)):
        c = ev_chain[e]
        if c < 0:
            continue
        a, b = max(ev_i[e], 0), min(ev_i[e] + 36, T)
        if b <= a:
            continue
        for k in range(cs[c], ce[c]):
            s = order[k]
            u = xs[s] - ev_x[e]
            if u < -down:
                continue
            if u > n_up:
                break
            for t in range(a, b):
                if cnt[t, s] < 250:
                    cnt[t, s] += 1


@njit(cache=False)
def _seg(u, n, a, b, cap, out):
    for j in range(n):
        lo = u[j] - a if j == 0 else (u[j] - u[j - 1]) / 2.0
        hi = b - u[j] if j == n - 1 else (u[j + 1] - u[j]) / 2.0
        out[j] = min(lo, cap) + min(hi, cap)


@njit(cache=False)
def extract(ev_chain, ev_x, ev_i, order, cs, ce, xs, V, F, O, U, UF, UO, M, Q, E, cnt, hR, hF, hQ, ff,
            down, n_ups, cap, slow, qscene, qgap, qmax, rel0, nrel, nzrel, zlo, zhi, ser, tot, zone, pp):
    """ser [n, 8, nrel]: 0 net delay split (N headline), 1 the same not split, 2 gross delay, 3 queue reach, 4 slow
    stations in the queue, 5 miles that enter the outcome, 6 miles measuring, 7 net delay in shared station-steps.
    tot [n, 2, 3]: for the two other N: three-hour net delay split, not split, future delay (h = 10) split.
    zone [n, nzrel, zones, 8]: n measuring, min v/u, mean v/u, min v, mean occ - usual, max occ, flow / usual flow,
    flow per station. pp [n, 16]: place values (see 04_table.py)."""
    T = V.shape[0]
    nz = len(zlo)
    su = np.empty(MAXS)
    sl = np.empty(MAXS)
    si = np.empty(MAXS, np.int64)
    tu = np.empty(MAXS)
    ti = np.empty(MAXS, np.int64)
    for e in range(len(ev_chain)):
        ser[e] = np.nan
        tot[e] = np.nan
        zone[e] = np.nan
        pp[e] = np.nan
        c = ev_chain[e]
        if c < 0:
            continue
        x = ev_x[e]
        m = 0
        dnear = 1e9
        for k in range(cs[c], ce[c]):
            s = order[k]
            u = xs[s] - x
            if abs(u) < dnear:
                dnear = abs(u)
            if u < -2.5:
                continue
            if u > qmax:
                break
            if m < MAXS:
                si[m] = s
                su[m] = u
                m += 1
        pp[e, 14] = dnear
        i0 = ev_i[e]
        # ---- place values at i0
        n_st = 0
        n_sc = 0
        a_u = 0.0; n_u = 0; mn_u = 1e9; a_uf = 0.0; n_uf = 0; a_uo = 0.0; n_uo = 0
        a_ff = 0.0; n_ff = 0; a_r = 0.0; n_r = 0
        h_r = 0.0; h_n = 0; h_mn = 1e9; h_f = 0.0; h_q = 0.0
        n_m = 0; n_msc = 0
        hour = ((i0 % 288) + 288) % 288 // 12
        nn = 0
        for j in range(m):
            u = su[j]
            if u < -down or u > n_ups[1]:
                continue
            s = si[j]
            tu[nn] = u
            ti[nn] = s
            nn += 1
            n_st += 1
            if u <= qscene:
                n_sc += 1
            if 0 <= i0 < T:
                if np.isfinite(U[i0, s]):
                    a_u += U[i0, s]; n_u += 1
                    mn_u = min(mn_u, U[i0, s])
                    if np.isfinite(ff[s]) and ff[s] > 0:
                        a_r += U[i0, s] / ff[s]; n_r += 1
                if np.isfinite(UF[i0, s]):
                    a_uf += UF[i0, s]; n_uf += 1
                if np.isfinite(UO[i0, s]):
                    a_uo += UO[i0, s]; n_uo += 1
                if M[i0, s]:
                    n_m += 1
                    if u <= qscene:
                        n_msc += 1
            if np.isfinite(ff[s]):
                a_ff += ff[s]; n_ff += 1
        pp[e, 0] = n_st
        pp[e, 1] = n_sc
        if n_u > 0:
            pp[e, 2] = a_u / n_u; pp[e, 3] = mn_u
        if n_uf > 0:
            pp[e, 4] = a_uf / n_uf
        if n_uo > 0:
            pp[e, 5] = a_uo / n_uo
        if n_ff > 0:
            pp[e, 6] = a_ff / n_ff
        if n_r > 0:
            pp[e, 7] = a_r / n_r
        pp[e, 12] = n_m
        pp[e, 13] = n_msc
        if nn > 0:
            _seg(tu, nn, -down, n_ups[1], cap, sl)
            for j in range(nn):
                s = ti[j]
                if np.isfinite(hR[hour, s]):
                    h_r += hR[hour, s]; h_n += 1
                    h_mn = min(h_mn, hR[hour, s])
                    h_f += hF[hour, s]
                    h_q += hQ[hour, s] * sl[j]
            if h_n > 0:
                pp[e, 8] = h_r / h_n; pp[e, 9] = h_mn; pp[e, 10] = h_f / h_n; pp[e, 11] = h_q
            pp[e, 15] = h_n
        tot[e] = 0.0
        # ---- series
        for r in range(nrel):
            t = i0 + rel0 + r
            if t < 0 or t >= T:
                continue
            for ni in range(3):
                nu = n_ups[ni]
                nn = 0
                for j in range(m):
                    u = su[j]
                    if u < -down or u > nu:
                        continue
                    if np.isfinite(E[t, si[j]]):
                        tu[nn] = u
                        ti[nn] = si[j]
                        nn += 1
                a_s = 0.0; a_n = 0.0; a_sh = 0.0; a_c = 0.0
                if nn > 0:
                    _seg(tu, nn, -down, nu, cap, sl)
                    for j in range(nn):
                        v = E[t, ti[j]] * sl[j]
                        kk = int(cnt[ni, t, ti[j]])
                        a_n += v
                        a_s += v / max(kk, 1)
                        if kk > 1:
                            a_sh += v
                        a_c += sl[j]
                if ni == 1:
                    ser[e, 0, r] = a_s; ser[e, 1, r] = a_n; ser[e, 7, r] = a_sh; ser[e, 5, r] = a_c
                elif r >= -rel0:
                    qi = 0 if ni == 0 else 1
                    tot[e, qi, 0] += a_s
                    tot[e, qi, 1] += a_n
                    if r >= -rel0 + 2:
                        tot[e, qi, 2] += a_s
            # gross delay on the headline stretch, measuring stations
            nn = 0
            for j in range(m):
                u = su[j]
                if u < -down or u > n_ups[1]:
                    continue
                if M[t, si[j]]:
                    tu[nn] = u
                    ti[nn] = si[j]
                    nn += 1
            a_g = 0.0; a_c = 0.0
            if nn > 0:
                _seg(tu, nn, -down, n_ups[1], cap, sl)
                for j in range(nn):
                    if np.isfinite(Q[t, ti[j]]):
                        a_g += Q[t, ti[j]] * sl[j]
                    a_c += sl[j]
            ser[e, 2, r] = a_g
            ser[e, 6, r] = a_c
            # queue
            prev = -1e9
            started = False
            seen = False
            reach = 0.0
            qn = 0
            for j in range(m):
                u = su[j]
                if u < -down:
                    continue
                s = si[j]
                if not M[t, s] or not np.isfinite(U[t, s]) or U[t, s] <= 0:
                    continue
                if u <= qscene:
                    seen = True
                isslow = V[t, s] <= slow * U[t, s]
                if not started:
                    if u > qscene:
                        break
                    if isslow:
                        started = True
                        qn = 1
                        reach = max(u, 0.0)
                        prev = u
                else:
                    if u - prev > qgap or not isslow:
                        break
                    qn += 1
                    reach = max(u, 0.0)
                    prev = u
            if seen:
                ser[e, 3, r] = reach
                ser[e, 4, r] = qn
        # ---- zone values
        for r in range(nzrel):
            t = i0 + rel0 + r
            if t < 0 or t >= T:
                continue
            for z in range(nz):
                nm = 0; mnr = 1e9; ar = 0.0; nr = 0; mnv = 1e9; ao = 0.0; no = 0; mxo = -1.0; af = 0.0; auf = 0.0; afl = 0.0
                for j in range(m):
                    u = su[j]
                    if u < zlo[z] or u >= zhi[z]:
                        continue
                    s = si[j]
                    if not M[t, s]:
                        continue
                    nm += 1
                    vv = V[t, s]
                    mnv = min(mnv, vv)
                    if np.isfinite(U[t, s]) and U[t, s] > 0:
                        rat = vv / U[t, s]
                        mnr = min(mnr, rat)
                        ar += rat; nr += 1
                    if np.isfinite(O[t, s]):
                        mxo = max(mxo, O[t, s])
                        if np.isfinite(UO[t, s]):
                            ao += O[t, s] - UO[t, s]; no += 1
                    afl += F[t, s]
                    if np.isfinite(UF[t, s]) and UF[t, s] > 0:
                        af += F[t, s]; auf += UF[t, s]
                zone[e, r, z, 0] = nm
                if nm > 0:
                    zone[e, r, z, 3] = mnv
                    zone[e, r, z, 7] = afl / nm
                    if nr > 0:
                        zone[e, r, z, 1] = mnr; zone[e, r, z, 2] = ar / nr
                    if no > 0:
                        zone[e, r, z, 4] = ao / no
                    if mxo >= 0:
                        zone[e, r, z, 5] = mxo
                    if auf > 0:
                        zone[e, r, z, 6] = af / auf


def run(ev_chain, ev_x, ev_i, cov_chain, cov_x, cov_i, geo, B, hist):
    """ev_*: incidents to extract (step i0 relative to the block start); cov_*: every incident of the set whose three
    hours touch the block (for the 1/k split). geo = (order, cs, ce, xs); B = block dict; hist = (hR, hF, hQ, ff)."""
    order, cs, ce, xs = geo
    T, N = B["V"].shape
    n_ups = np.array(tr.NS)
    cnt = np.zeros((3, T, N), np.uint8)
    for ni in range(3):
        cover(cnt[ni], cov_chain, cov_x, cov_i, order, cs, ce, xs, tr.DOWN, n_ups[ni])
    n = len(ev_chain)
    ser = np.empty((n, NSER, tr.NREL), np.float32)
    tot = np.empty((n, 2, 3), np.float32)
    zone = np.empty((n, tr.NZREL, len(tr.ZONES), ZQ), np.float32)
    pp = np.empty((n, NP_), np.float32)
    zlo = np.array([z[0] for z in tr.ZONES]); zhi = np.array([z[1] for z in tr.ZONES])
    zhi[3] += 1e-9                                           # 3-5 miles includes 5.0
    extract(ev_chain, ev_x, ev_i, order, cs, ce, xs, B["V"], B["F"], B["O"], B["U"], B["UF"], B["UO"], B["M"], B["Q"], B["E"],
            cnt, hist[0], hist[1], hist[2], hist[3], tr.DOWN, n_ups, tr.CAP, tr.SLOW, tr.QSCENE, tr.QGAP, tr.QMAX,
            tr.REL0, tr.NREL, tr.NZREL, zlo, zhi, ser, tot, zone, pp)
    return ser, tot, zone, pp


def day_hist(Q, V, F, M):
    """Sums of one day per (hour, station): speed, flow, q over measuring steps, and their count. [4, 24, N]."""
    out = np.zeros((4, 24, Q.shape[1]), np.float64)
    for i, (A, ok) in enumerate(((V, M), (F, M), (Q, np.isfinite(Q)))):
        out[i] = np.where(ok, A, 0.0).reshape(24, 12, -1).sum(1)
    out[3] = M.reshape(24, 12, -1).sum(1)
    return out


def hist_tables(H, own=None, weekend=0):
    """FIT-span place tables for one day type: mean speed / free-flow, mean flow, mean q per (hour, station), and the
    free-flow speed. H [4, 2, 24, N] sums; own [4, 24, N] = the day's own part, taken out (incidents of the FIT span)."""
    cnt_all = H[3]
    with np.errstate(invalid="ignore", divide="ignore"):
        mv = np.where(cnt_all >= 50, H[0] / cnt_all, np.nan)                # [2, 24, N]
        ff = np.nanmax(np.where(np.isfinite(mv), mv, -1.0).reshape(48, -1), 0)
        ff = np.where(ff > 0, ff, np.nan).astype(np.float32)
        A = H[:, weekend].astype(np.float64)
        if own is not None:
            A = A - own
        c = A[3]
        ok = c >= 30
        hR = np.where(ok, A[0] / np.maximum(c, 1) / ff[None, :], np.nan).astype(np.float32)
        hF = np.where(ok, A[1] / np.maximum(c, 1), np.nan).astype(np.float32)
        hQ = np.where(ok, A[2] / np.maximum(c, 1), np.nan).astype(np.float32)
    return hR, hF, hQ, ff
