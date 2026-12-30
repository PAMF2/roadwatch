"""Inputs built from recent change-point / shock-wave / low-rank / fundamental-diagram ideas (papers.md).

Every function works on [T, n] float32 grids (rows = consecutive 5-minute steps, columns = stations, NaN where the
station is not measuring) and is causal: the value at row t uses rows <= t only. No station identity, no labels.

Main entry points
  station_constants(speed, occ, flow)                       -> dict of per-station constants (fit on train traffic)
  group_Q(speed, occ, flow, const, dn1, up1)                -> dict name -> [T, n]   fundamental diagram
  group_H(speed, occ, z, const)                             -> dict name -> [T, n]   change point
  group_S(speed, flow, const, dn1, up1, dn2, up2, abs_pm)   -> (dict, slow, head)    shock wave
  group_R_recur(slow, head, g0, ref_days_of)                -> dict                  recurrence of slow / head of queue
  lowrank_fit(x_days) / lowrank_online(x, model, g0)        -> low-rank day model and its online residual
  state_rank(Sc, state, g0, ...) / budget_tracker(...)      -> label-free causal score transforms (threshold drift)
"""
import numpy as np
from numba import njit

DAY = 288
OCC_EDGES = np.array([0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.18, 0.22, 0.27, 0.33, 0.40, 0.50, 1.01], np.float32)
NBIN = len(OCC_EDGES) - 1
SLOW_FRAC = 0.75
FREE_FRAC = 0.85


# --------------------------------------------------------------------------- station constants
@njit(cache=False)
def _bin_median(occ, y, edges, nbin, min_n):
    T, n = occ.shape
    out = np.full((n, nbin), np.nan, np.float32)
    buf = np.empty((nbin, T), np.float32)
    cnt = np.zeros(nbin, np.int64)
    for j in range(n):
        cnt[:] = 0
        for t in range(T):
            o, v = occ[t, j], y[t, j]
            if np.isnan(o) or np.isnan(v):
                continue
            b = np.searchsorted(edges, o, side="right") - 1
            if b < 0:
                b = 0
            if b >= nbin:
                b = nbin - 1
            buf[b, cnt[b]] = v
            cnt[b] += 1
        for b in range(nbin):
            if cnt[b] >= min_n:
                out[j, b] = np.median(buf[b, :cnt[b]])
    return out


def _fill_bins(M):
    """Fill empty occupancy bins of each station from the nearest filled bin (rows with no bin stay NaN)."""
    M = M.copy()
    for _ in range(M.shape[1]):
        left = np.concatenate([M[:, :1], M[:, :-1]], 1)
        right = np.concatenate([M[:, 1:], M[:, -1:]], 1)
        M = np.where(np.isnan(M), np.where(np.isnan(left), right, left), M)
    return M


def station_constants(speed, occ, flow):
    """Per-station constants from a span of traffic values (use the train span; no labels are read).
    Returns dict of float32 arrays [n] (and [n, NBIN] for the diagram):
      vf   free-flow speed: 85th percentile of speed where occupancy < 0.08 (all steps if none)
      qcap capacity: 99th percentile of flow
      oc   critical occupancy: median occupancy of the steps with flow >= 95th percentile, clipped to 0.06-0.25
      sd_dv, sd_do  robust spread (1.4826 x MAD) of the 5-minute change of speed (floor 0.5 mph) and occupancy (floor 0.002)
      fd_flow, fd_speed  median flow and speed per occupancy bin (OCC_EDGES), empty bins filled from the nearest"""
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    lowocc = np.where(occ < 0.08, speed, np.nan)
    vf = np.nanpercentile(lowocc, 85, axis=0)
    vf = np.where(np.isfinite(vf), vf, np.nanpercentile(speed, 85, axis=0)).astype(np.float32)
    qcap = np.maximum(np.nanpercentile(flow, 99, axis=0), 1.0).astype(np.float32)
    q95 = np.nanpercentile(flow, 95, axis=0)
    oc = np.clip(np.nanmedian(np.where(flow >= q95[None], occ, np.nan), axis=0), 0.06, 0.25).astype(np.float32)

    def mad_diff(x, floor):
        d = x[1:] - x[:-1]
        m = np.nanmedian(d, axis=0)
        return np.maximum(1.4826 * np.nanmedian(np.abs(d - m[None]), axis=0), floor).astype(np.float32)

    sd_dv, sd_do = mad_diff(speed, 0.5), mad_diff(occ, 0.002)
    sd_dv = np.where(np.isfinite(sd_dv), sd_dv, 2.0).astype(np.float32)
    sd_do = np.where(np.isfinite(sd_do), sd_do, 0.01).astype(np.float32)
    o32, f32, v32 = (np.ascontiguousarray(a, np.float32) for a in (occ, flow, speed))
    fd_flow = _fill_bins(_bin_median(o32, f32, OCC_EDGES, NBIN, 5))
    fd_speed = _fill_bins(_bin_median(o32, v32, OCC_EDGES, NBIN, 5))
    return {"vf": vf, "qcap": qcap, "oc": oc, "sd_dv": sd_dv, "sd_do": sd_do, "fd_flow": fd_flow, "fd_speed": fd_speed}


def _nb(A, j):
    """Column gather for neighbours: A[:, j] with NaN where j < 0."""
    out = A[:, np.maximum(j, 0)].astype(np.float32, copy=True)
    out[:, j < 0] = np.nan
    return out


def _lag(A, l):
    out = np.full_like(A, np.nan)
    out[l:] = A[:-l]
    return out


# --------------------------------------------------------------------------- Q: fundamental diagram
def group_Q(speed, occ, flow, const, dn1, up1):
    """Fundamental-diagram state of the station and its first neighbours. dn1, up1: local column index or -1."""
    vf, qcap, oc = const["vf"][None], const["qcap"][None], const["oc"][None]
    b = np.clip(np.searchsorted(OCC_EDGES, np.nan_to_num(occ, nan=0.0), side="right") - 1, 0, NBIN - 1)
    cols = np.broadcast_to(np.arange(occ.shape[1])[None], occ.shape)
    ef, es = const["fd_flow"][cols, b], const["fd_speed"][cols, b]
    out = {}
    out["Q_occ_rel"] = occ / oc
    out["Q_flow_rel"] = flow / qcap
    out["Q_v_rel"] = speed / vf
    out["Q_fd_res"] = (flow - ef) / qcap                 # below the station's own diagram = flow lost at this occupancy
    out["Q_v_res"] = speed - es                          # slower than usual for this occupancy
    out["Q_fd_res_d2"] = out["Q_fd_res"] - _lag(out["Q_fd_res"], 2)
    fmax = flow.copy()
    for l in range(1, 6):
        fmax = np.fmax(fmax, _lag(flow, l))
    out["Q_drop"] = (fmax - flow) / qcap                 # fall of flow from the 30-minute maximum
    rising = occ > _lag(occ, 3)
    out["Q_drop_occ_up"] = np.where(rising, out["Q_drop"], 0.0).astype(np.float32)
    out["Q_cong"] = np.where(np.isfinite(occ), (occ > oc).astype(np.float32), np.nan)
    for nm, j in (("dn1", dn1), ("up1", up1)):
        out[f"Q_fd_res_{nm}"] = _nb(out["Q_fd_res"], j)
        out[f"Q_occ_rel_{nm}"] = _nb(out["Q_occ_rel"], j)
        out[f"Q_flow_rel_{nm}"] = _nb(out["Q_flow_rel"], j)
    out["Q_occ_rel_own_dn"] = out["Q_occ_rel"] - out["Q_occ_rel_dn1"]      # California OCCDF on each station's own scale
    out["Q_flow_rel_own_dn"] = out["Q_flow_rel"] - out["Q_flow_rel_dn1"]
    out["Q_flow_rel_up_own"] = out["Q_flow_rel_up1"] - out["Q_flow_rel"]
    return {k: v.astype(np.float32, copy=False) for k, v in out.items()}


# --------------------------------------------------------------------------- H: change point
@njit(cache=False)
def _cusum(x, sd, sign, k, cap, alpha, restart):
    """One-sided CUSUM per station on (baseline - x) * sign / sd - k, baseline = EWMA frozen while the sum is > 0.
    After `restart` steps above 0 the baseline is set to the current value and the sum to 0.
    Returns S, age (steps since the sum left 0), jump (signed distance baseline -> x in sd units)."""
    T, n = x.shape
    S = np.full((T, n), np.nan, np.float32)
    age = np.full((T, n), np.nan, np.float32)
    jump = np.full((T, n), np.nan, np.float32)
    for j in range(n):
        m = np.nan
        s = 0.0
        a = 0
        for t in range(T):
            v = x[t, j]
            if np.isnan(v):
                if a > 0:
                    a += 1
                continue
            if np.isnan(m):
                m = v
            d = sign * (m - v) / sd[j]
            s = min(max(0.0, s + d - k), cap)
            if s > 0.0:
                a += 1
                if a > restart:
                    s = 0.0
                    a = 0
                    m = v
            else:
                a = 0
                m += alpha * (v - m)
            S[t, j] = s
            age[t, j] = a
            jump[t, j] = d
    return S, age, jump


@njit(cache=False)
def _two_window(x, sd, sign):
    """Largest standardised mean shift (in the direction `sign` = fall for speed) between the last k steps
    (k = 1, 2, 3) and the 8 steps before them; missing values left out (needs >= 4 of the 8)."""
    T, n = x.shape
    out = np.full((T, n), np.nan, np.float32)
    for j in range(n):
        for t in range(11, T):
            if np.isnan(x[t, j]):
                continue
            best = -1e9
            for k in (1, 2, 3):
                s1 = 0.0
                n1 = 0
                for i in range(t - k + 1, t + 1):
                    v = x[i, j]
                    if not np.isnan(v):
                        s1 += v
                        n1 += 1
                s0 = 0.0
                n0 = 0
                for i in range(t - k - 7, t - k + 1):
                    v = x[i, j]
                    if not np.isnan(v):
                        s0 += v
                        n0 += 1
                if n1 == k and n0 >= 4:
                    st = sign * (s0 / n0 - s1 / n1) / sd[j] * np.sqrt(n1 * n0 / (n1 + n0))
                    if st > best:
                        best = st
            if best > -1e8:
                out[t, j] = best
    return out


@njit(cache=False)
def _bocpd(x, sig, mu0, sig0, hazard, R):
    """Bayesian online change-point detection (Adams and MacKay 2007) per station: Gaussian segments with unknown
    mean (prior N(mu0, sig0^2)) and known noise sd `sig`, constant hazard, run length truncated at R.
    Returns P(run length <= 2), expected run length, surprise (-log predictive density of x_t), and the mean of
    the most likely run before the step minus x_t in units of sig."""
    T, n = x.shape
    p3 = np.full((T, n), np.nan, np.float32)
    erl = np.full((T, n), np.nan, np.float32)
    sur = np.full((T, n), np.nan, np.float32)
    dmu = np.full((T, n), np.nan, np.float32)
    logpi = 0.5 * np.log(2 * np.pi)
    for j in range(n):
        s2 = sig[j] * sig[j]
        p = np.zeros(R + 1)
        p[0] = 1.0
        cnt = np.zeros(R + 1)            # observations in the run
        sm = np.zeros(R + 1)             # their sum
        pred = np.zeros(R + 1)
        newp = np.zeros(R + 1)
        prec0 = 1.0 / (sig0[j] * sig0[j])
        for t in range(T):
            v = x[t, j]
            if np.isnan(v):
                continue
            tot = 0.0
            bestp = -1.0
            bestm = mu0[j]
            for r in range(R + 1):
                if p[r] <= 0.0:
                    pred[r] = 0.0
                    continue
                prec = prec0 + cnt[r] / s2
                mean = (mu0[j] * prec0 + sm[r] / s2) / prec
                var = 1.0 / prec + s2
                pred[r] = np.exp(-0.5 * (v - mean) ** 2 / var - 0.5 * np.log(var) - logpi)
                tot += p[r] * pred[r]
                if p[r] > bestp and r >= 3:
                    bestp = p[r]
                    bestm = mean
            if tot <= 1e-300:
                p[:] = 0.0
                p[0] = 1.0
                cnt[:] = 0.0
                sm[:] = 0.0
                continue
            # growth and change
            newp[0] = tot * hazard
            for r in range(R, 0, -1):
                newp[r] = p[r - 1] * pred[r - 1] * (1.0 - hazard)
                cnt[r] = cnt[r - 1] + 1.0
                sm[r] = sm[r - 1] + v
            newp[R] += p[R] * pred[R] * (1.0 - hazard)       # truncation: keep the mass at R (statistics of R-1)
            cnt[0] = 0.0
            sm[0] = 0.0
            z = 0.0
            for r in range(R + 1):
                z += newp[r]
            e = 0.0
            for r in range(R + 1):
                p[r] = newp[r] / z
                e += r * p[r]
            p3[t, j] = p[0] + p[1] + p[2]
            erl[t, j] = e
            sur[t, j] = -np.log(tot)
            dmu[t, j] = (bestm - v) / sig[j]
    return p3, erl, sur, dmu


def group_H(speed, occ, z, const):
    """Change-point statistics. z = (speed - usual speed) / usual spread (the base's profile residual)."""
    sdv, sdo = const["sd_dv"].astype(np.float64), const["sd_do"].astype(np.float64)
    sp, oc_ = np.ascontiguousarray(speed, np.float32), np.ascontiguousarray(occ, np.float32)
    out = {}
    S, age, jump = _cusum(sp, sdv, 1.0, 1.0, 60.0, 0.08, 36)
    out["H_cus_v"], out["H_cus_v_age"], out["H_cus_v_jump"] = S, age, jump
    out["H_cus_v_d2"] = S - _lag(S, 2)
    S, age, jump = _cusum(oc_, sdo, -1.0, 1.0, 60.0, 0.08, 36)
    out["H_cus_o"], out["H_cus_o_age"], out["H_cus_o_jump"] = S, age, jump
    out["H_cus_o_d2"] = S - _lag(S, 2)
    S, age = _cusum_zero(np.ascontiguousarray(z, np.float32), 0.5, 60.0, 36)
    out["H_cus_z"], out["H_cus_z_age"] = S, age
    out["H_tw_v"] = _two_window(sp, sdv, 1.0)
    out["H_tw_o"] = _two_window(oc_, sdo, -1.0)
    p3, erl, sur, dmu = _bocpd(sp, np.maximum(1.5 * sdv, 1.5), const["vf"].astype(np.float64),
                               np.full(len(sdv), 15.0), 1.0 / 48.0, 36)
    out["H_bo_v_p3"], out["H_bo_v_erl"], out["H_bo_v_sur"], out["H_bo_v_dmu"] = p3, erl, sur, dmu
    p3, erl, sur, dmu = _bocpd(oc_, np.maximum(1.5 * sdo, 0.005), const["oc"].astype(np.float64) * 0.5,
                               np.full(len(sdo), 0.1), 1.0 / 48.0, 36)
    out["H_bo_o_p3"], out["H_bo_o_erl"], out["H_bo_o_sur"], out["H_bo_o_dmu"] = p3, erl, sur, -dmu
    return out


@njit(cache=False)
def _cusum_zero(z, k, cap, restart):
    """CUSUM of (-z - k) against a zero baseline (z is already a residual); restart after `restart` steps above 0."""
    T, n = z.shape
    S = np.full((T, n), np.nan, np.float32)
    age = np.full((T, n), np.nan, np.float32)
    for j in range(n):
        s = 0.0
        a = 0
        for t in range(T):
            v = z[t, j]
            if np.isnan(v):
                if a > 0:
                    a += 1
                continue
            s = min(max(0.0, s - v - k), cap)
            if s > 0.0:
                a += 1
                if a > restart:
                    s = 0.0
                    a = 0
            else:
                a = 0
            S[t, j] = s
            age[t, j] = a
    return S, age


# --------------------------------------------------------------------------- S: shock wave
@njit(cache=False)
def _age(flag, cap, hold):
    """Consecutive steps with flag = 1 (NaN keeps the state for up to `hold` steps, then the age is 0)."""
    T, n = flag.shape
    out = np.zeros((T, n), np.float32)
    for j in range(n):
        a = 0
        miss = 0
        for t in range(T):
            f = flag[t, j]
            if np.isnan(f):
                miss += 1
                if miss > hold:
                    a = 0
                elif a > 0:
                    a += 1
            else:
                miss = 0
                a = a + 1 if f > 0.5 else 0
            if a > cap:
                a = cap
            out[t, j] = a
    return out


def group_S(speed, flow, const, dn1, up1, dn2, up2, abs_pm):
    """Shock-wave inputs. abs_pm: postmile (miles) per column. Returns (dict, slow, head) with slow / head as
    float32 flags (NaN = unknown) for group_R_recur."""
    vf = const["vf"][None]
    rel = speed / vf
    slow = np.where(np.isfinite(rel), (rel < SLOW_FRAC).astype(np.float32), np.nan).astype(np.float32)
    age = _age(slow, 48, 3)
    out = {"S_age": np.where(np.isfinite(slow), age, np.nan)}
    km = {}
    for nm, j in (("dn1", dn1), ("up1", up1), ("dn2", dn2), ("up2", up2)):
        a = _nb(age, j)
        a[~np.isfinite(_nb(rel, j))] = np.nan
        out[f"S_age_{nm}"] = a
        km[nm] = np.where(j >= 0, np.abs(abs_pm[np.maximum(j, 0)] - abs_pm) * 1.609344, np.nan).astype(np.float32)[None]
    own = out["S_age"]
    with np.errstate(invalid="ignore", divide="ignore"):
        # the slow state arrived here from downstream (queue growing upstream): wave speed in km/h
        lag = out["S_age_dn1"] - own
        out["S_w_from_dn"] = np.where((own > 0) & (lag > 0), km["dn1"] / (lag * 5.0 / 60.0), np.nan)
        lag2 = out["S_age_dn2"] - out["S_age_dn1"]
        out["S_w_dn2_dn1"] = np.where((out["S_age_dn1"] > 0) & (lag2 > 0), (km["dn2"] - km["dn1"]) / (lag2 * 5.0 / 60.0), np.nan)
        lag = own - out["S_age_up1"]
        out["S_w_to_up"] = np.where((out["S_age_up1"] > 0) & (lag > 0), km["up1"] / (lag * 5.0 / 60.0), np.nan)
        w = out["S_w_from_dn"]
        out["S_wave_like"] = np.where(np.isfinite(w), ((w >= 8.0) & (w <= 40.0)).astype(np.float32), 0.0)
    rel_dn = _nb(rel, dn1)
    head = np.where(np.isfinite(rel) & np.isfinite(rel_dn), ((rel < SLOW_FRAC) & (rel_dn > FREE_FRAC)).astype(np.float32), np.nan)
    head = head.astype(np.float32)
    out["S_head"] = head
    out["S_head_age"] = np.where(np.isfinite(head), _age(head, 48, 3), np.nan)
    nb_age = np.fmax(np.nan_to_num(out["S_age_dn1"], nan=0.0), np.nan_to_num(out["S_age_up1"], nan=0.0))
    out["S_origin"] = np.where(own > 0, own - nb_age, 0.0)          # > 0: slow here before both neighbours
    out["S_age_minus_dn"] = own - out["S_age_dn1"]
    out["S_rel_dn_minus_own"] = rel_dn - rel
    qrel = flow / const["qcap"][None]
    out["S_head_flow"] = np.where(head > 0.5, qrel, np.nan)          # discharge flow at the head of a queue / capacity
    return {k: np.asarray(v, np.float32) for k, v in out.items()}, slow, head


# --------------------------------------------------------------------------- R: recurrent part
def ref_days_val(d):
    """Reference days of a validation / test / live day: the 21 days before."""
    return list(range(max(d - 21, 0), d))


def ref_days_train(d, n_train=21):
    """Reference days of a train day: the other train days (traffic only; the train rows cannot use 21 earlier days)."""
    return [e for e in range(n_train) if e != d]


def group_R_recur(slow, head, g0, ref_days_of):
    """Share of reference days of the same day type (Mon-Fri / Sat-Sun) on which the station was slow, or head of
    a queue, at this time of day (+-1 step). slow, head: [T, n] flags from group_S, row 0 = global step g0 = a
    midnight; T = whole days. ref_days_of(d) -> list of day numbers (days from 1 Nov) inside the block."""
    T, n = slow.shape
    D = T // DAY
    d0 = g0 // DAY
    out = {k: np.full((T, n), np.nan, np.float32) for k in ("R_p_slow", "R_p_head", "R_n_ref")}

    def smooth(F):
        v = np.isfinite(F).astype(np.float32)
        x = np.nan_to_num(F, nan=0.0)
        X, V = x.copy(), v.copy()
        X[1:] += x[:-1]; V[1:] += v[:-1]
        X[:-1] += x[1:]; V[:-1] += v[1:]
        return X.reshape(D, DAY, n), V.reshape(D, DAY, n)

    Xs, Vs = smooth(slow)
    Xh, Vh = smooth(head)
    wk = np.array([((d0 + i) + 6) % 7 >= 5 for i in range(D)])      # weekend flag per block day
    for i in range(D):
        ref = [e - d0 for e in ref_days_of(d0 + i) if 0 <= e - d0 < D and wk[e - d0] == wk[i]]
        if not ref:
            continue
        den = Vs[ref].sum(0)
        out["R_p_slow"][i * DAY:(i + 1) * DAY] = np.where(den >= 3, Xs[ref].sum(0) / np.maximum(den, 1), np.nan)
        out["R_n_ref"][i * DAY:(i + 1) * DAY] = den
        den = Vh[ref].sum(0)
        out["R_p_head"][i * DAY:(i + 1) * DAY] = np.where(den >= 3, Xh[ref].sum(0) / np.maximum(den, 1), np.nan)
    out["R_slow_nonrec"] = np.where(slow > 0.5, 1.0 - out["R_p_slow"], 0.0).astype(np.float32)
    out["R_head_nonrec"] = np.where(head > 0.5, 1.0 - out["R_p_head"], 0.0).astype(np.float32)
    out["R_slow_nonrec"][~np.isfinite(slow)] = np.nan
    return out


def lowrank_fit(xd, K=3):
    """Low-rank day model per station from reference days. xd: [D, 288, n] (NaN allowed).
    Returns dict: mu [288, n] slot median, B [288, n, K] day shapes (unit RMS), tau2 [n, K] prior variance of the
    coefficients, sig2 [n] residual variance (floored)."""
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    D, _, n = xd.shape
    mu = np.nanmedian(xd, axis=0)
    E = xd - mu[None]
    sd = 1.4826 * np.nanmedian(np.abs(E), axis=(0, 1))
    sd = np.where(np.isfinite(sd) & (sd > 0), sd, 1.0)
    E = np.clip(np.nan_to_num(E, nan=0.0), -6 * sd, 6 * sd)           # robust: clip the largest departures
    E = np.ascontiguousarray(E.transpose(2, 0, 1))                    # [n, D, 288]
    U, s, Vt = np.linalg.svd(E, full_matrices=False)
    B = (Vt[:, :K, :] * np.sqrt(DAY)).transpose(2, 0, 1)              # [288, n, K]
    tau2 = np.maximum(s[:, :K] ** 2 / (D * DAY), 1e-6)
    sig2 = np.maximum(((E ** 2).sum((1, 2)) - (s[:, :K] ** 2).sum(1)) / (D * DAY), (0.05 * sd) ** 2 + 1e-9)
    mu = np.where(np.isfinite(mu), mu, np.nan)
    return {"mu": mu.astype(np.float32), "B": B.astype(np.float32), "tau2": tau2.astype(np.float64),
            "sig2": sig2.astype(np.float64), "sd": sd.astype(np.float32)}


def lowrank_online(x, model, g0, skip=3):
    """Online residual to the low-rank day model. For each step t: coefficients by ridge regression on today's
    steps from midnight to t - skip (so that a change of the last 15 minutes is not absorbed), prediction =
    mu + B c. x: [T, n], row 0 = global step g0. Returns (res [T, n] = x - prediction, z = res / sqrt(sig2),
    level [T, n] = first coefficient / sqrt(tau2_1))."""
    T, n = x.shape
    mu, B, tau2, sig2 = model["mu"], model["B"], model["tau2"], model["sig2"]
    K = B.shape[2]
    res = np.full((T, n), np.nan, np.float32)
    lev = np.full((T, n), np.nan, np.float32)
    A = np.zeros((n, K, K))
    b = np.zeros((n, K))
    prior = np.zeros((n, K, K))
    for k in range(K):
        prior[:, k, k] = sig2 / tau2[:, k]
    clipv = 6.0 * model["sd"]
    for t in range(T):
        s = (g0 + t) % DAY
        if s == 0:
            A[:] = 0.0
            b[:] = 0.0
        if s >= skip:                                    # add step t - skip of the same day
            u = s - skip
            e = x[t - skip] - mu[u] if t - skip >= 0 else np.full(n, np.nan, np.float32)
            ok = np.isfinite(e)
            e = np.clip(np.where(ok, e, 0.0), -clipv, clipv).astype(np.float64)
            Bu = np.where(ok[:, None], B[u], 0.0).astype(np.float64)
            A += Bu[:, :, None] * Bu[:, None, :]
            b += Bu * e[:, None]
        c = np.linalg.solve(A + prior, b[:, :, None])[:, :, 0]
        res[t] = x[t] - (mu[s] + (B[s] * c).sum(1))
        lev[t] = c[:, 0] / np.sqrt(tau2[:, 0])
    return res, (res / np.sqrt(sig2)[None]).astype(np.float32), lev


# --------------------------------------------------------------------------- T: threshold drift (score transforms)
def critical_occupancy(occ, flow):
    """Per station: median occupancy of the steps with flow >= its 95th percentile, clipped to 0.06-0.25
    (the same definition as station_constants()["oc"], without the rest)."""
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    q95 = np.nanpercentile(flow, 95, axis=0)
    oc = np.nanmedian(np.where(flow >= q95[None], occ, np.nan), axis=0)
    return np.clip(np.where(np.isfinite(oc), oc, 0.12), 0.06, 0.25).astype(np.float32)


def traffic_state(occ, oc):
    """0 free (occupancy < 0.6 x critical occupancy oc [n]), 1 dense, 2 congested (> critical); -1 unknown."""
    r = occ / oc[None]
    return np.where(np.isfinite(r), np.where(r < 0.6, 0, np.where(r <= 1.0, 1, 2)), -1).astype(np.int8)


def state_rank(Sc, state, g0, hist_days=7, min_ref=20000, seed=0, out=None):
    """Label-free, causal: each score of day d becomes -log of its exceedance share among the scores of the same
    traffic state on the `hist_days` days before (all stations pooled). Sc: [T, n], row 0 = global step g0 = a
    midnight. Days without `hist_days` earlier days in the block are NaN."""
    T, n = Sc.shape
    if out is None:                      # pass a preallocated NaN array (e.g. file-backed) to save memory
        out = np.full((T, n), np.nan, np.float32)
    rng = np.random.default_rng(seed)
    for d in range(hist_days, T // DAY):
        ref, rs = Sc[(d - hist_days) * DAY:d * DAY], state[(d - hist_days) * DAY:d * DAY]
        x, xs = Sc[d * DAY:(d + 1) * DAY], state[d * DAY:(d + 1) * DAY]
        o = np.full(x.shape, np.nan, np.float32)
        for st in (0, 1, 2):
            pool = ref[(rs == st) & np.isfinite(ref)]
            if len(pool) < min_ref:
                pool = ref[np.isfinite(ref)]
            if len(pool) > 2_000_000:
                pool = rng.choice(pool, 2_000_000, replace=False)
            pool = np.sort(pool)
            m = (xs == st) & np.isfinite(x)
            c = len(pool) - np.searchsorted(pool, x[m], side="left")
            o[m] = -np.log((1.0 + c) / (len(pool) + 1.0))
        out[d * DAY:(d + 1) * DAY] = o
    return out


def budget_tracker(Sc, g0, share, hist_days=7, out=None):
    """Label-free, causal: returns Sc minus a per-day offset so that one fixed threshold (0) flags the share
    `share` of the scored steps of the `hist_days` days before. Use: flag where output >= 0.
    Sc: [T, n], row 0 = a midnight. Days without history are NaN. Returns (shifted scores, per-day thresholds)."""
    T, n = Sc.shape
    if out is None:
        out = np.full((T, n), np.nan, np.float32)
    ths = np.full(T // DAY, np.nan)
    for d in range(hist_days, T // DAY):
        ref = Sc[(d - hist_days) * DAY:d * DAY]
        ref = ref[np.isfinite(ref)]
        if len(ref) == 0:
            continue
        ths[d] = np.quantile(ref, 1.0 - share)
        out[d * DAY:(d + 1) * DAY] = Sc[d * DAY:(d + 1) * DAY] - ths[d]
    return out, ths


def budget_tracker_state(Sc, state, g0, share, hist_days=7, mix_steps=DAY, max_pool=400_000, seed=0, out=None):
    """Budget tracker matched to the traffic-state mix (label-free, causal). For each step t the threshold th_t
    solves  sum_s pi_t(s) * P_ref(score >= th | state s) = share,  where P_ref comes from the `hist_days` days
    before the day of t (all stations pooled, per traffic state 0/1/2 of traffic_state()) and pi_t is the share
    of each state among the scored station-steps of the `mix_steps` steps before t. On a light day (holiday)
    the mix has less congestion, so the threshold comes down the same day instead of a week later.
    Returns (Sc - th_t, th [T]); flag where the output >= 0. Row 0 = a midnight; days without history are NaN."""
    T, n = Sc.shape
    if out is None:
        out = np.full((T, n), np.nan, np.float32)
    ths = np.full(T, np.nan)
    rng = np.random.default_rng(seed)
    cnt = np.zeros((T, 3))
    for t0 in range(0, T, DAY):
        x, s = np.asarray(Sc[t0:t0 + DAY]), state[t0:t0 + DAY]
        f = np.isfinite(x)
        for st in (0, 1, 2):
            cnt[t0:t0 + DAY, st] = (f & (s == st)).sum(1)
    cc = np.vstack([np.zeros((1, 3)), np.cumsum(cnt, 0)])
    for d in range(hist_days, T // DAY):
        ref, rs = np.asarray(Sc[(d - hist_days) * DAY:d * DAY]), state[(d - hist_days) * DAY:d * DAY]
        pools = []
        for st in (0, 1, 2):
            p = ref[(rs == st) & np.isfinite(ref)]
            if len(p) > max_pool:
                p = rng.choice(p, max_pool, replace=False)
            pools.append(np.sort(p))
        allp = np.concatenate(pools)
        if len(allp) == 0:
            continue
        lo0, hi0 = float(allp.min()), float(allp.max())
        for t in range(d * DAY, (d + 1) * DAY):
            mix = cc[t] - cc[max(t - mix_steps, 0)]
            if mix.sum() <= 0:
                continue
            mix = mix / mix.sum()
            lo, hi = lo0, hi0
            for _ in range(40):
                th = 0.5 * (lo + hi)
                sv = sum(mix[st] * (len(pools[st]) - np.searchsorted(pools[st], th, side="left")) / max(len(pools[st]), 1)
                         for st in (0, 1, 2))
                if sv > share:
                    lo = th
                else:
                    hi = th
            ths[t] = hi
            out[t] = Sc[t] - hi
    return out, ths
