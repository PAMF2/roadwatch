"""Hourly precipitation (Open-Meteo archive, ERA5-based) at the centres of the 0.5-degree cells that hold stations.
One request at a time; URL, bytes and sha256 are appended to sources.md. Output: w/rain_<base>.npz."""
import hashlib
import json
import os
import time
import urllib.request

import numpy as np
import pandas as pd

ROOT = "."
RAW = os.path.join(ROOT, "w", "raw")
os.makedirs(RAW, exist_ok=True)
JOBS = {"A": ("../2026-crash-reports/work/stations.csv", "2026-11-22", "2026-12-14"),
        "B": ("../2024-dispatch-log/work/sensors.csv", "2024-11-01", "2024-12-31")}
src_lines = []
for base, (path, d0, d1) in JOBS.items():
    S = pd.read_csv(path)
    S = S[np.isfinite(S.lat) & np.isfinite(S.lon)]
    cell = np.unique(np.stack([np.floor(S.lat.values * 2), np.floor(S.lon.values * 2)], 1), axis=0)
    lat, lon = cell[:, 0] / 2 + 0.25, cell[:, 1] / 2 + 0.25
    rain, times = [], None
    for a in range(0, len(cell), 40):
        la = ",".join(f"{x:.2f}" for x in lat[a:a + 40])
        lo = ",".join(f"{x:.2f}" for x in lon[a:a + 40])
        url = (f"https://archive-api.open-meteo.com/v1/archive?latitude={la}&longitude={lo}&start_date={d0}"
               f"&end_date={d1}&hourly=precipitation&timezone=America%2FLos_Angeles")
        fn = os.path.join(RAW, f"rain_{base}_{a:03d}.json")
        if not os.path.exists(fn):
            raw = urllib.request.urlopen(url, timeout=120).read()
            with open(fn, "wb") as f:
                f.write(raw)
            time.sleep(2)
        raw = open(fn, "rb").read()
        src_lines.append(f"| `w/raw/{os.path.basename(fn)}` | {url} | {len(raw)} | `{hashlib.sha256(raw).hexdigest()}` |")
        js = json.loads(raw)
        js = js if isinstance(js, list) else [js]
        for o in js:
            rain.append(np.array([np.nan if v is None else v for v in o["hourly"]["precipitation"]], np.float32))
            times = o["hourly"]["time"]
    R = np.stack(rain)
    print(base, "cells", len(cell), "hours", R.shape[1], "missing", float(np.isnan(R).mean()), "wet share", float((R >= 0.1).mean()))
    np.savez(os.path.join(ROOT, "w", f"rain_{base}.npz"), cell=cell, rain=R, t0=times[0])
with open(os.path.join(ROOT, "sources.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# Open sources added by this folder\n\nOpen-Meteo historical weather API (https://open-meteo.com/, data CC BY 4.0, "
            "ERA5 / ERA5-Land reanalysis), hourly precipitation in mm, local time. Downloaded 2026-12-30, one request at a time.\n\n"
            "| file | URL | bytes | sha256 |\n|---|---|---|---|\n" + "\n".join(src_lines) + "\n")
