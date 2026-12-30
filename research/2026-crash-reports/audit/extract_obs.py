"""My own read of '% observed' (field 9) from the raw daily files, for given districts and days.
python extract_obs.py  -> work/myobs_dDD.npy  uint8 [days*288, stations of the district] (255 = no row in the file)"""
import gzip, sys, time, os
import numpy as np, pandas as pd
from aud import *
S = stations_from_xml()
days = list(range(D0, D1))
for d in SIX:
    out = f"{W}/myobs_d{d:02d}.npy"
    if os.path.exists(out):
        continue
    ids = S.id.values[S.district.values == d]
    pos = pd.Series(np.arange(len(ids)), index=ids)
    A = np.full((len(days) * 288, len(ids)), 255, np.uint8)
    unknown = 0
    for k, day in enumerate(days):
        ds = (T0 + pd.Timedelta(days=day)).strftime("%Y_%m_%d")
        t0 = time.time()
        df = pd.read_csv(f"{ARCH}/data/d{d:02d}_text_station_5min_{ds}.txt.gz", header=None, usecols=[0, 1, 5, 8],
                         names=["t", "id", "typ", "obs"], dtype={"t": str, "id": np.int64, "typ": str, "obs": float})
        df = df[df.typ == "ML"]
        assert (df.t.str.slice(0, 10) == ds[5:7] + "/" + ds[8:10] + "/" + ds[0:4]).all()
        step = df.t.str.slice(11, 13).astype(int).values * 12 + df.t.str.slice(14, 16).astype(int).values // 5
        j = pos.reindex(df.id.values).values
        ok = ~np.isnan(j)
        unknown += len(set(df.id.values[~ok]))
        A[k * 288 + step[ok], j[ok].astype(int)] = np.nan_to_num(df.obs.values[ok], nan=0).astype(np.uint8)
        print(d, ds, len(df), round(time.time() - t0, 1), "s", flush=True)
    np.save(out, A)
    print("district", d, "unknown ML ids in files (station-days):", unknown, flush=True)
