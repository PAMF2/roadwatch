"""Stage 0c. Rolling usual profile (plan.md section 3) for every district and day whose reference days are filled.
Safe to run again: only missing (district, day) blocks are computed.

  python 02_profile.py

Writes work/u_speed.dat, u_occ.dat, u_flow.dat, u_spread.dat (float16 [NT, N]) and profile_done.npy."""
import os

import numpy as np

from c26 import WORK, DISTRICTS, NT, DAY, NDAYS, OBS_MIN, stations, rd, wr, create

S = stations()
N = len(S)
pd_ = os.path.join(WORK, "profile_done.npy")
new = [create("u_" + k, np.float16, np.nan, N) for k in ("speed", "occ", "flow", "spread")]
done = np.load(pd_) if (os.path.exists(pd_) and not any(new)) else np.zeros((len(DISTRICTS), NDAYS), bool)
have = np.load(os.path.join(WORK, "have.npy"))


def ref_days(d):
    """Plan section 3: the three earlier weeks; for train days the three other weeks among 1-28 Nov."""
    if d >= 21:
        return [d - 7, d - 14, d - 21]
    return [x for x in range(d % 7, 28, 7) if x != d]


def quantiles(x, qs):
    """x: [m, ...] with NaN. Quantiles along axis 0 ignoring NaN (linear interpolation)."""
    x = np.sort(x, axis=0)                       # NaN go last
    cnt = np.isfinite(x).sum(0)
    out = []
    for q in qs:
        pos = q * np.maximum(cnt - 1, 0)
        lo = np.floor(pos).astype(np.int64)
        hi = np.minimum(lo + 1, np.maximum(cnt - 1, 0))
        a = np.take_along_axis(x, lo[None], 0)[0]
        b = np.take_along_axis(x, hi[None], 0)[0]
        v = a + (b - a) * (pos - lo)
        v[cnt == 0] = np.nan
        out.append(v)
    return out


def block(field, days, cols):
    """[3 weeks x 5 shifts, 288, n] measuring values of the reference days, slot +-2 steps."""
    parts = []
    for r in days:
        a, b = r * DAY - 2, (r + 1) * DAY + 2
        aa, bb = max(a, 0), min(b, NT)
        x = np.full((b - a, len(cols)), np.nan, np.float32)
        v = rd(field, aa, bb, np.float16, N)[:, cols].astype(np.float32)
        v[rd("obs", aa, bb, np.uint8, N)[:, cols] < OBS_MIN] = np.nan
        x[aa - a:bb - a] = v
        for k in range(5):
            parts.append(x[k:k + DAY])
    return np.stack(parts, 0)


import time
t0 = time.time()
for d in range(NDAYS):
    rdays = ref_days(d)
    dis = [di for di in range(len(DISTRICTS)) if not done[di, d] and all(have[di, r] for r in rdays)]
    if not dis:
        continue
    cols = np.nonzero(np.isin(S.district.values, [DISTRICTS[di] for di in dis]))[0]
    out = {k: rd("u_" + k, d * DAY, (d + 1) * DAY, np.float16, N) for k in ("speed", "occ", "flow", "spread")}
    q25, med, q75 = quantiles(block("speed", rdays, cols), (0.25, 0.5, 0.75))
    out["speed"][:, cols] = med
    out["spread"][:, cols] = np.maximum((q75 - q25) / 1.349, 1.0)
    out["occ"][:, cols] = quantiles(block("occ", rdays, cols), (0.5,))[0]
    out["flow"][:, cols] = quantiles(block("flow", rdays, cols), (0.5,))[0]
    for k in out:
        wr("u_" + k, d * DAY, out[k], np.float16)
    done[dis, d] = True
    np.save(pd_, done)
    print("day", d, "districts", [DISTRICTS[di] for di in dis], round(time.time() - t0), "s", flush=True)
print("profile days per district:", dict(zip(DISTRICTS, done.sum(1))))
