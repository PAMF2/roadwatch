"""Outcome numbers and inputs of an incident from the extraction of core.py (plan sections 2-4). Used for 2024 and 2026."""
import numpy as np
import pandas as pd
from numba import njit

import tr

R0 = -tr.REL0                      # index of step i0 in the series
LCAT = ("tcat", "tcode_c", "dir_c", "district")
ZN = ("dn", "sc", "u1", "u3", "u5")
ZQN = {1: "minr", 2: "meanr", 3: "minv", 4: "docc", 5: "maxocc", 6: "fr", 7: "fl"}


def outcome(ser, tot):
    """Three-hour and future delays, queue, recovery. ser [n, 8, NREL], tot [n, 2, 3]."""
    o = {"D": ser[:, 0, R0:].sum(1), "Du": ser[:, 1, R0:].sum(1), "Dsh": ser[:, 7, R0:].sum(1),
         "D2": tot[:, 0, 0], "D2u": tot[:, 0, 1], "D10": tot[:, 1, 0], "D10u": tot[:, 1, 1],
         "F10_N2": tot[:, 0, 2], "F10_N10": tot[:, 1, 2],
         "covE": ser[:, 5, R0:].mean(1) / (tr.DOWN + tr.NS[1]), "covM0": ser[:, 6, R0] / (tr.DOWN + tr.NS[1])}
    for h in tr.HS:
        o[f"F{h}"] = ser[:, 0, R0 + h // 5:].sum(1)
        o[f"Fu{h}"] = ser[:, 1, R0 + h // 5:].sum(1)
    reach, qn = ser[:, 3, R0:], ser[:, 4, R0:]
    with np.errstate(invalid="ignore"):
        o["qmax"] = np.where(np.isfinite(reach).any(1), np.nanmax(np.where(np.isfinite(reach), reach, -1.0), 1), np.nan)
        o["qnmax"] = np.where(np.isfinite(qn).any(1), np.nanmax(np.where(np.isfinite(qn), qn, -1.0), 1), np.nan)
    q = pd.DataFrame(np.where(np.isfinite(qn), qn >= 1, np.nan)).ffill(axis=1).fillna(0).values.astype(bool)   # [n, 36]
    first = q[:, :12].any(1)
    f_idx = np.argmax(q, 1)
    gap = ~q[:, :-2] & ~q[:, 1:-1] & ~q[:, 2:]                         # [n, 34]
    gap &= np.arange(gap.shape[1])[None, :] > f_idx[:, None]
    rec = np.where(gap.any(1), 5.0 * np.argmax(gap, 1), 180.0)
    o["rec"] = np.where(first, rec, 0.0)
    o["rec"] = np.where(np.isfinite(qn).any(1), o["rec"], np.nan)
    return o


def encoders(E_fit):
    """Category codes of the type text and of the type code, from the FIT-span incidents."""
    vc = E_fit.desc.value_counts()
    cats = list(vc.index[:40])
    tc = sorted(E_fit.tcode.dropna().unique())
    d2t = E_fit.groupby("desc").tcode.agg(lambda s: s.value_counts().index[0]).to_dict()
    return {"desc": cats, "tcode": tc, "desc_to_tcode": d2t}


def log_inputs(E, h, enc):
    """L: what the log line says. E needs desc, tcode, flags, mod (minute of day), dow (Monday = 0), district, route,
    dir, n<h>."""
    f = pd.DataFrame(index=E.index)
    cat = {c: i for i, c in enumerate(enc["desc"])}
    f["tcat"] = E.desc.map(cat).fillna(len(cat)).astype(np.float32)
    tc = {c: i for i, c in enumerate(enc["tcode"])}
    f["tcode_c"] = E.tcode.map(tc).fillna(len(tc)).astype(np.float32)
    for c in ("t_amb", "t_unk", "t_noinj", "t_hr", "t_col", "l_ofr", "l_onr", "l_con", "l_jxo"):
        f[c] = E[c].values.astype(np.float32)
    f["hour"] = (E["mod"].values // 60).astype(np.float32)
    f["tod_sin"] = np.sin(2 * np.pi * E["mod"].values / 1440).astype(np.float32)
    f["tod_cos"] = np.cos(2 * np.pi * E["mod"].values / 1440).astype(np.float32)
    f["dow"] = E.dow.values.astype(np.float32)
    f["weekend"] = (E.dow.values >= 5).astype(np.float32)
    f["district"] = E.district.values.astype(np.float32)
    f["route"] = E.route.values.astype(np.float32)
    f["dir_c"] = E["dir"].map({"N": 0, "S": 1, "E": 2, "W": 3}).values.astype(np.float32)
    f["n_entries"] = E[f"n{h}"].values.astype(np.float32)
    return f


def place_inputs(E, ser, zone, pp, h, hist):
    """P adds: position, which sensors work at K, usual values, FIT-span place tables, past incidents (hist frame)."""
    kz = tr.K_of(h) + R0
    f = pd.DataFrame(index=E.index)
    f["pm"] = E.pm.values.astype(np.float32)
    f["p_nst"], f["p_nsc"] = pp[:, 0], pp[:, 1]
    f["p_cov"] = ser[:, 6, kz]
    f["p_nmeas"] = np.nansum(zone[:, kz, 1:4, 0], 1)
    f["p_nmeas_dn"], f["p_nmeas_far"] = zone[:, kz, 0, 0], zone[:, kz, 4, 0]
    for i, n in ((2, "u_speed"), (3, "u_speed_min"), (4, "u_flow"), (5, "u_occ"), (6, "ff"), (7, "u_over_ff"), (8, "h_ratio"),
                 (9, "h_ratio_min"), (10, "h_flow"), (11, "h_q"), (14, "d_station")):
        f["p_" + n] = pp[:, i]
    for c in hist.columns:
        f[c] = hist[c].values.astype(np.float32)
    return f


def sensor_inputs(ser, zone, h):
    """S adds: what the loops measured up to the newest known step K."""
    K = tr.K_of(h) + R0
    f = {}
    with np.errstate(invalid="ignore", divide="ignore"):
        for z, zn in enumerate(ZN):
            for q, qn in ZQN.items():
                f[f"s_{zn}_{qn}"] = zone[:, K, z, q]
            for q in (1, 4, 6):
                for j in (1, 2, 3):
                    f[f"s_{zn}_{ZQN[q]}_d{j}"] = zone[:, K, z, q] - zone[:, K - j, z, q]
        f["s_sc_minr_min6"] = np.nanmin(np.where(np.isfinite(zone[:, K - 5:K + 1, 1, 1]), zone[:, K - 5:K + 1, 1, 1], np.inf), 1)
        f["s_sc_minr_min6"] = np.where(np.isfinite(f["s_sc_minr_min6"]), f["s_sc_minr_min6"], np.nan)
        f["s_reach"], f["s_qn"] = ser[:, 3, K], ser[:, 4, K]
        for j in (1, 2, 3):
            f[f"s_reach_d{j}"] = ser[:, 3, K] - ser[:, 3, K - j]
        f["s_qn_d1"], f["s_qn_d3"] = ser[:, 4, K] - ser[:, 4, K - 1], ser[:, 4, K] - ser[:, 4, K - 3]
        for m in (1, 2, 3, 6):
            f[f"s_g{m}"] = ser[:, 2, K - m + 1:K + 1].sum(1)
        up = np.where(np.isfinite(zone[:, K, 3, 6]), zone[:, K, 3, 6], zone[:, K, 2, 6])
        f["s_cap_gap"] = zone[:, K, 0, 6] - up
        f["s_cap_gap_d3"] = f["s_cap_gap"] - (zone[:, K - 3, 0, 6] - np.where(np.isfinite(zone[:, K - 3, 3, 6]), zone[:, K - 3, 3, 6],
                                                                              zone[:, K - 3, 2, 6]))
        f["s_thru"] = zone[:, K, 1, 7] / zone[:, K, 3, 7]
        f["s_dn_over_sc"] = zone[:, K, 0, 7] / zone[:, K, 1, 7]
    f = pd.DataFrame({k: np.asarray(v, np.float32) for k, v in f.items()})
    return f.replace([np.inf, -np.inf], np.nan)


def persistence(ser, h):
    """Q rankings: gross delay summed over the last m known steps."""
    K = tr.K_of(h) + R0
    return {f"Q{m}": ser[:, 2, K - m + 1:K + 1].sum(1) for m in (1, 2, 3, 6)}


@njit(cache=False)
def _past(seg, hx, hday, hD, hmaj, hel, tch, tx, tday, radii, out):
    """For each target incident: FIT-span incidents of its chain within each radius, not of the target's own day.
    out [n, len(radii), 4]: all incidents, with sensors, sum of D, sum of log(1 + max(D, 0)), ... see caller."""
    for i in range(len(tch)):
        c = tch[i]
        if c < 0:
            continue
        a, b = seg[c], seg[c + 1]
        lo = a
        hi = b
        while lo < hi:
            mid = (lo + hi) // 2
            if hx[mid] < tx[i] - radii[-1]:
                lo = mid + 1
            else:
                hi = mid
        for j in range(lo, b):
            d = hx[j] - tx[i]
            if d > radii[-1]:
                break
            if hday[j] == tday[i]:
                continue
            for r in range(len(radii)):
                if abs(d) <= radii[r]:
                    out[i, r, 0] += 1
                    if hel[j]:
                        out[i, r, 1] += 1
                        out[i, r, 2] += hD[j]
                        out[i, r, 3] += np.log1p(max(hD[j], 0.0))
                        out[i, r, 4] += hmaj[j]


def past_incidents(H, tch, tx, tday, nch, in_fit):
    """H: FIT-span incidents (chain, x, day, D, major, elig). Returns a frame of place-history inputs for the targets.
    tday = day of the target when it is itself in the FIT span (its own day is left out), else -1."""
    H = H[H.chain >= 0].sort_values(["chain", "x"])
    seg = np.searchsorted(H.chain.values, np.arange(nch + 1)).astype(np.int64)
    radii = np.array([1.0, 3.0])
    out = np.zeros((len(tch), 2, 5))
    _past(seg, H.x.values.astype(np.float64), H.day.values.astype(np.int64), H.D.values.astype(np.float64),
          H.major.values.astype(np.float64), H.elig.values.astype(np.bool_), np.asarray(tch, np.int64),
          np.asarray(tx, np.float64), np.asarray(tday, np.int64), radii, out)
    nd = tr.SPANS["FIT"][1] - tr.SPANS["FIT"][0]
    days = np.where(in_fit, nd - 1, nd).astype(np.float64)
    f = {}
    for r, rn in enumerate(("1", "3")):
        n = out[:, r, 1]
        f[f"p_inc_rate{rn}"] = out[:, r, 0] / days
        f[f"p_inc_n{rn}"] = n
        with np.errstate(invalid="ignore", divide="ignore"):
            f[f"p_inc_mD{rn}"] = np.where(n > 0, out[:, r, 2] / n, np.nan)
            f[f"p_inc_mlog{rn}"] = np.where(n > 0, out[:, r, 3] / n, np.nan)
            f[f"p_inc_maj{rn}"] = np.where(n > 0, out[:, r, 4] / n, np.nan)
    return pd.DataFrame(f)


def eligible(ser, pp):
    """Has the sensors at t0 (plan section 3): half of the stretch covered at step i0 and a measuring station at the scene."""
    return (ser[:, 6, R0] >= 0.5 * (tr.DOWN + tr.NS[1])) & (pp[:, 13] >= 1)
