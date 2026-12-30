"""Seed: California algorithm, basic form (base plan, section 5). up = the station, dn = next good station
downstream. Score = min(OCCDF / 0.08, OCCRDF / 0.5, DOCCTD / 0.16)."""
import numpy as np
import skills as sk


def fit(view):
    return {}


def score(view, state):
    fr = sk.Frame(view, view.out0, view.T, 2)
    o = fr.x("occ")
    o_dn = fr.nb(o, "dn1")
    o_dn2 = sk.lag(o_dn, 2)
    occdf = o - o_dn
    occrdf = occdf / np.maximum(o, 1e-4)
    docctd = (o_dn2 - o_dn) / np.maximum(o_dn2, 1e-4)
    z = np.minimum(np.minimum(occdf / 0.08, occrdf / 0.5), docctd / 0.16)
    z = np.where(np.isfinite(z), z, -9.0).astype(np.float32)
    z[~fr.meas] = np.nan
    return fr.cut(z)
