"""Input group G (plan.md, addition of 19:39 UTC): constants per station from the train span, traffic values only.
  python 02b_station_stats.py     writes work/station_stats.npz (names, x [N, k]); NaN = station never measuring"""
import os
import warnings

import numpy as np

from c26 import WORK, OBS_MIN, span_idx, rd, stations

warnings.simplefilter("ignore", RuntimeWarning)
NAMES = ["G_sd_dv1", "G_p99_fall10", "G_p999_fall10", "G_p01_ratio", "G_slow_share", "G_mean_v", "G_sd_v",
         "G_sd_do1", "G_p99_occ", "G_meas_share"]


def q_sorted(x, q):
    x = np.sort(x, axis=0)
    cnt = np.isfinite(x).sum(0)
    pos = np.clip(np.round(q * (cnt - 1)).astype(np.int64), 0, x.shape[0] - 1)
    v = np.take_along_axis(x, pos[None], 0)[0]
    v[cnt < 200] = np.nan
    return v


def main():
    i0, i1 = span_idx("train")
    N = len(stations())
    out = np.full((N, len(NAMES)), np.nan, np.float32)
    for a in range(0, N, 2600):
        c = slice(a, min(a + 2600, N))
        m = rd("obs", i0, i1, np.uint8)[:, c] >= OBS_MIN
        v = rd("speed", i0, i1)[:, c].astype(np.float32)
        v[~m] = np.nan
        o = rd("occ", i0, i1)[:, c].astype(np.float32)
        o[~m] = np.nan
        r = v / rd("u_speed", i0, i1)[:, c].astype(np.float32)
        dv1 = v[1:] - v[:-1]
        fall = v[:-2] - v[2:]
        res = [np.nanstd(dv1, 0), q_sorted(fall, 0.99), q_sorted(fall, 0.999), q_sorted(r, 0.01),
               np.nanmean(np.where(np.isfinite(r), r <= 0.8, np.nan), 0), np.nanmean(v, 0), np.nanstd(v, 0),
               np.nanstd(o[1:] - o[:-1], 0), q_sorted(o, 0.99), m.mean(0)]
        out[c] = np.stack(res, 1)
        out[c][m.sum(0) < 200, :-1] = np.nan
    np.savez(os.path.join(WORK, "station_stats.npz"), x=out, names=np.array(NAMES))
    print("station stats written;", int(np.isfinite(out[:, 0]).sum()), "stations with values")


main()
