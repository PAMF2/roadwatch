"""Side numbers for the hostile reading: coverage of the 'in range' set; comparator R2 and imputed values."""
import json
import numpy as np, pandas as pd
from aud import *
from crashes import pairs
S9 = stations_from_xml()
cols = np.nonzero(S9.district.isin(SIX).values)[0]; St = S9.iloc[cols].reset_index(drop=True)
C = pd.read_pickle(W + "/my_crashes.pkl")
t = C[(C.tmin >= I0 * 5) & (C.tmin < I1 * 5)].reset_index(drop=True)
out = {"rows_1_14_dec": len(t), "no_coordinates": int((~t.in_ca).sum())}
# nearest mainline station of the nine districts, for every crash with coordinates
tt = t[t.in_ca].reset_index(drop=True)
near_d = np.zeros(len(tt), int); near_m = np.full(len(tt), np.inf)
ok = np.isfinite(S9.lat.values)
for a in range(0, len(tt), 300):
    D = hav_m(tt.lat.values[a:a + 300, None], tt.lon_fix.values[a:a + 300, None], S9.lat.values[ok][None], S9.lon.values[ok][None])
    j = D.argmin(1); near_m[a:a + 300] = D[np.arange(len(j)), j]; near_d[a:a + 300] = S9.district.values[ok][j]
six = np.isin(near_d, SIX)
for km in (0.8, 2, 5):
    m = six & (near_m <= km * 1000)
    out[f"crashes_nearest_station_in_six_within_{km}km"] = {"all": int(m.sum()), "freeway_flag": int((m & tt.fwy_flag.values).sum()), "route_read": int((m & (tt.route.values > 0)).sum())}
print(out)
# R2 at its weekly threshold: alarms whose 'fall over 10 minutes' starts from a value that was not measured
F = json.load(open(RES + "/frozen2.json"))["comparators"]["R2"]["levels"]
obs = rd("obs", I0 - 24, I1, np.uint8, cols=cols)
Sc = rd("sc_R2", I0 - 24, I1, np.float32, cols=cols)
for lv in ("day", "week", "month"):
    Fl = Sc >= F[lv]["th"]
    c = np.cumsum(Fl, 0, dtype=np.int32); prev = np.zeros_like(c); prev[1:] = c[:-1]; prev[7:] -= c[:-7]
    on = Fl & (prev == 0); on[:24] = False
    r, s = np.nonzero(on)
    imp = obs[r - 2, s] < 50
    print("R2", lv, "alarms", len(r), "of which the value 10 min before was not measured (imputed):", int(imp.sum()), f"= {100 * imp.mean():.1f}%")
    out[f"R2_{lv}_alarms_from_imputed_start"] = [int(imp.sum()), int(len(r))]
wtext(W + "/extra.json", json.dumps(out, indent=1))
