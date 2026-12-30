"""Checks before trusting columns, units, time zone and the direction of postmiles. October 2024 only
(inside the train span); nothing here is a detector score. Writes check.md."""
import os

import numpy as np
import pandas as pd

from common import ROOT, EPOCH, WEEK, g_of, incidents, mm, near_pairs, sensors, write_text

s = sensors()
inc = incidents()
V, O, Q = mm("V"), mm("O"), mm("Q")
g0, g1 = g_of("2024-10-01"), g_of("2024-11-01")
out = ["# Data checks (October 2024, train span)\n"]

# 1. clock: mean speed and flow by hour, weekdays
v = np.asarray(V[g0:g1], np.float32)
q = np.asarray(Q[g0:g1], np.float32)
o = np.asarray(O[g0:g1], np.float32)
steps = np.arange(g0, g1)
dow = (EPOCH.dayofweek + steps // 288) % 7
hr = (steps % 288) // 12
out.append("## 1. Clock: weekday mean over all mainline sensors by hour of the file's clock\n")
out.append("| hour | " + " | ".join(str(h) for h in range(24)) + " |")
out.append("|---|" + "---|" * 24)
for name, a, f in (("speed mph", v, "%.1f"), ("flow veh/5min", q, "%.0f"), ("occupancy", o, "%.3f")):
    row = [f % np.nanmean(a[(dow < 5) & (hr == h)]) for h in range(24)]
    out.append(f"| {name} | " + " | ".join(row) + " |")
out.append("")
out.append(f"Missing cells (speed 0): {np.isnan(v).mean():.4f}. Sensors with no value all month: "
           f"{int(np.isnan(v).all(0).sum())} of {v.shape[1]}. Sensors whose speed never changes: "
           f"{int((np.nanstd(v, 0) < 0.01).sum())}.")
out.append(f"Speed percentiles 1/50/99: {np.nanpercentile(v[::7], [1, 50, 99]).round(1).tolist()}; occupancy: "
           f"{np.nanpercentile(o[::7], [1, 50, 99]).round(4).tolist()}; flow: "
           f"{np.nanpercentile(q[::7], [1, 50, 99]).round(0).tolist()}.")
# implied length check: flow / (speed * occupancy) should be a plausible constant if units are right
with np.errstate(all="ignore"):
    dens = (q[::7] * 12) / v[::7]                       # veh per mile (all lanes)
    geff = o[::7] * 5280 / dens                         # feet of road covered per vehicle, times lanes
out.append(f"Unit check: occupancy x 5280 / (hourly flow / speed) = effective vehicle length divided by lanes, median "
           f"{np.nanmedian(geff):.1f} ft (a car plus detector is about 20 ft and mainline has 2-6 lanes, so 3-10 ft is expected: plausible "
           f"only if speed is mph, flow is per 5 minutes and occupancy is a fraction).\n")
del q, o

# 2. collisions against the series: mean speed change against one week earlier, around the logged minute
c = inc[(inc.col == 1) & (inc.tmin >= (g0 + WEEK) * 5) & (inc.tmin < (g1 - 24) * 5)].reset_index(drop=True)
ii, ss, dist = near_pairs(c, s, 800.0, True)
sign = np.where(np.isin(s["dir"].values[ss], ["N", "E"]), 1.0, -1.0)
# sensor is upstream of the collision if the collision lies further along the direction of travel
up = (c.abs_pm.values[ii] - s.abs_pm.values[ss]) * sign > 0
gl = np.floor(c.tmin.values[ii] / 5.0).astype(int)      # step that contains the logged minute
ks = np.arange(-12, 13)
out.append("## 2. Collisions logged in October against the series\n")
out.append(f"{len(c)} collisions 8-31 Oct, {len(np.unique(ii))} with a mainline sensor within 800 m on the same "
           f"route and direction, {len(ii)} collision-sensor pairs.\n")
out.append("Mean of (speed now - speed one week earlier), mph, by step relative to the step that contains the "
           "logged minute (step 0). If the clock of the series were shifted by an hour, or the columns wrong, "
           "the fall would not start at step 0.\n")
out.append("| step (x 5 min) | " + " | ".join(str(k) for k in ks) + " |")
out.append("|---|" + "---|" * len(ks))
Vw = V
for name, sel in (("all near sensors", np.ones(len(ii), bool)), ("sensor upstream of the collision", up),
                  ("sensor downstream of the collision", ~up)):
    row = []
    for k in ks:
        a = np.asarray(Vw[gl[sel] + k, ss[sel]], np.float32) - np.asarray(Vw[gl[sel] + k - WEEK, ss[sel]],
                                                                         np.float32)
        row.append("%.2f" % np.nanmean(a))
    out.append(f"| {name} (n={int(sel.sum())}) | " + " | ".join(row) + " |")
out.append("")
for name, A in (("occupancy", O), ("flow", Q)):
    for nm2, sel in (("upstream", up), ("downstream", ~up)):
        row = []
        for k in ks:
            a = np.asarray(A[gl[sel] + k, ss[sel]], np.float32) - np.asarray(A[gl[sel] + k - WEEK, ss[sel]],
                                                                            np.float32)
            row.append(("%.4f" if name == "occupancy" else "%.1f") % np.nanmean(a))
        out.append(f"| {name}, {nm2} | " + " | ".join(row) + " |")
out.append("")

# 3. a few long collisions, one by one
out.append("## 3. Six long collisions (log open 2 hours or more), nearest upstream sensor\n")
out.append("Speed (mph) from 30 minutes before to 60 minutes after the logged step; second line = one week "
           "earlier.\n")
long_ = c[(c.duration >= 120)].index.values
rng = np.random.default_rng(1)
cand = [i for i in rng.permutation(long_) if ((ii == i) & up).any()][:6]
for i in cand:
    m = np.nonzero((ii == i) & up)[0]
    j = m[np.argmin(dist[m])]
    g = gl[j]
    when = EPOCH + pd.Timedelta(minutes=float(c.tmin[i]))
    now = np.asarray(V[g - 6:g + 13, ss[j]], np.float32)
    old = np.asarray(V[g - 6 - WEEK:g + 13 - WEEK, ss[j]], np.float32)
    out.append(f"- {when:%a %d %b %H:%M}, route {int(c.fwy[i])} {c['dir'][i]}, type `{c.desc[i]}`, log open "
               f"{int(c.duration[i])} min, sensor {int(s.id[ss[j]])} at {dist[j]:.0f} m:")
    out.append("  - now:        " + " ".join("%5.1f" % x for x in now))
    out.append("  - week before: " + " ".join("%5.1f" % x for x in old))
out.append("")
# 4. estimated values
ep = os.path.join(ROOT, "work", "est.npy")
out.append("## 4. Values estimated by PeMS\n")
if os.path.exists(ep):
    est = np.load(ep, mmap_mode="r")
    e = np.asarray(est[g0:g1])
    ps = e.mean(0)
    out.append(f"Sections 1-3 above were computed after estimated steps were set to missing. Estimated steps "
               f"(speed equal to the week before at this step and the step before) in October: {e.mean():.3f} of "
               f"sensor-steps; sensors estimated more than 90% of the month: {(ps > 0.9).mean():.3f}; under 5%: "
               f"{(ps < 0.05).mean():.3f}. In the first run of this check, before cleaning, 98% of such steps "
               f"also had flow and occupancy equal to the week before.\n")
else:
    eq = v[WEEK:] == v[:-WEEK]
    out.append(f"Share of sensor-steps (8-31 Oct) whose speed equals the speed one week earlier exactly: "
               f"{eq.mean():.3f}; sensors where this holds more than 90% of the time: {(eq.mean(0) > 0.9).mean():.3f}.\n")
write_text(os.path.join(ROOT, "check.md"), "\n".join(out) + "\n")
print("\n".join(out))
