"""Parent c_005. Change (inputs): 30 more inputs on top of feats_v1: raw lags of speed and occupancy, time since
the station last ran free, low and high of the last 2 hours, flow per occupancy, the downstream station's flow
and occupancy against usual (starvation), earlier falls downstream and upstream (queue growth across
stations), spread of the usual speed, detector length."""
import numpy as np
import skills as sk

CTX = 40


def feats(fr):
    F = sk.feats_v1(fr)
    v, o, f, r = F["v"], F["o"], F["f"], F["r"]
    for l in (1, 2, 3, 6, 12):
        F[f"v_l{l}"] = sk.lag(v, l)
    for l in (1, 2, 3, 6):
        F[f"o_l{l}"] = sk.lag(o, l)
    notfree = (r < 0.95).astype(np.float32)
    age, alive = np.zeros(v.shape, np.float32), np.ones(v.shape, bool)
    for l in range(36):
        alive &= sk.lag(notfree, l) > 0.5
        age += alive
    F["since_free"] = age
    F["rmin_2h"] = sk.past(r, 24, "min", start=1)
    F["rmax_2h"] = sk.past(r, 24, "max", start=1)
    g = f / np.maximum(o * 100.0, 0.5)
    F["flow_per_occ"] = g
    F["flow_per_occ_d2"] = g - sk.lag(g, 2)
    uo, uf = fr.x("u_occ"), fr.x("u_flow")
    for nb in ("dn1", "up1"):
        F[nb + "_do_usual"] = fr.nb(o - uo, nb)
        nrf = fr.nb(f / np.maximum(uf, 1.0), nb)
        F[nb + "_rf"] = nrf
        F[nb + "_rf_d2"] = nrf - sk.lag(nrf, 2)
        nr = F[nb + "_r"]
        F[nb + "_r_l1"], F[nb + "_r_l3"] = sk.lag(nr, 1), sk.lag(nr, 3)
        F[nb + "_dr2_min30"] = sk.past(nr - sk.lag(nr, 2), 6, "min", start=1)   # biggest fall there in the last 30 min
    F["own_dr2_min30"] = sk.past(F["dr2"], 6, "min", start=1)
    F["dn_fell_first"] = F["dn1_dr2_min30"] - F["own_dr2_min30"]
    F["u_spread"] = fr.x("u_spread")
    F["length"] = np.broadcast_to(fr.S.length.values.astype(np.float32), v.shape)
    return F


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, feats, ctx=CTX, neg=0.08, label_fn=clean)


def score(view, state):
    return sk.gb_score(view, state, feats, ctx=CTX)
