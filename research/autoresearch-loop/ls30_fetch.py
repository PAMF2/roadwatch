"""30-second per-lane check, step 1: download Caltrans raw station files (one at a time) and grid them.

Source: https://pems.dot.ca.gov/feeds/clhouse/dDD/2026/MM/text/station_raw/ (open, no login).
Row = timestamp, station, then 8 lanes x (flow in the 30 s, occupancy 0-1, speed mph); empty = no value.
Output per day: raw30/dDD_YYYY_MM_DD.npz with [2880, n, 8] arrays for the mainline stations of the district
(order = ../2026-crash-reports/work/stations.csv restricted to the district):
flow uint8 (255 = missing), occ float16 (NaN = missing), speed uint8 (255 = missing).
Usage: python ls30_fetch.py 12 2026_11_03 2026_11_04 ...
"""
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW, OUT = os.path.join(HERE, "raw"), os.path.join(HERE, "raw30")
UA = "roadwatch research prototype (https://github.com/PAMF2)"
os.makedirs(RAW, exist_ok=True)
os.makedirs(OUT, exist_ok=True)


def fetch(d, day):
    name = f"d{d:02d}_text_station_raw_{day}.txt.gz"
    dst = os.path.join(RAW, name)
    if os.path.exists(dst):
        return dst
    url = f"https://pems.dot.ca.gov/feeds/clhouse/d{d:02d}/{day[:4]}/{day[5:7]}/text/station_raw/{name}"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as r, open(dst + ".part", "wb") as f:
                want = int(r.headers.get("Content-Length") or 0)
                n = 0
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
                    n += len(b)
            if want and n != want:
                raise IOError(f"short read {n} of {want}")
            os.replace(dst + ".part", dst)
            with open(os.path.join(HERE, "raw_sources.txt"), "a", newline="\n") as f:
                f.write(f"{name}\t{n}\t{url}\n")
            return dst
        except Exception as e:
            print("retry", name, e, flush=True)
            time.sleep(10)
    raise SystemExit("download failed " + name)


def grid(d, day, path):
    out = os.path.join(OUT, f"d{d:02d}_{day}.npz")
    if os.path.exists(out):
        return
    st = pd.read_csv("../2026-crash-reports/work/stations.csv")
    ids = st.id.values[st.district.values == d]
    pos = pd.Series(np.arange(len(ids)), index=ids)
    n = len(ids)
    flow = np.full((2880, n, 8), 255, np.uint8)
    spd = np.full((2880, n, 8), 255, np.uint8)
    occ = np.full((2880, n, 8), np.nan, np.float16)
    names = ["ts", "id"] + [f"{k}{l}" for l in range(8) for k in "fos"]
    rows = kept = 0
    for ch in pd.read_csv(path, header=None, names=names, chunksize=400000, dtype={"ts": str, "id": np.int64},
                          compression="gzip"):
        rows += len(ch)
        j = pos.reindex(ch.id.values).values
        ok = ~np.isnan(j)
        if not ok.any():
            continue
        ch, j = ch[ok], j[ok].astype(np.int64)
        t = ch.ts.str.slice(11, 19)
        sec = t.str.slice(0, 2).astype(int).values * 3600 + t.str.slice(3, 5).astype(int).values * 60 + \
            t.str.slice(6, 8).astype(int).values
        slot = np.minimum(sec // 30, 2879)
        v = ch.iloc[:, 2:].values.astype(np.float32).reshape(len(ch), 8, 3)
        f, o, s = v[:, :, 0], v[:, :, 1], v[:, :, 2]
        flow[slot, j] = np.where(np.isnan(f), 255, np.clip(f, 0, 254)).astype(np.uint8)
        spd[slot, j] = np.where(np.isnan(s), 255, np.clip(s, 0, 254)).astype(np.uint8)
        occ[slot, j] = o.astype(np.float16)
        kept += len(ch)
    np.savez_compressed(out, ids=ids, flow=flow, occ=occ, speed=spd, rows=rows, kept=kept)
    print(time.strftime("%H:%M:%S"), day, "rows", rows, "mainline rows", kept, "filled share",
          round(float((flow[:, :, 0] != 255).mean()), 3), flush=True)


if __name__ == "__main__":
    d = int(sys.argv[1])
    for day in sys.argv[2:]:
        grid(d, day, fetch(d, day))
    print("FETCH DONE", flush=True)
