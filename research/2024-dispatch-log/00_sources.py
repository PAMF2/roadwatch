"""Write sources.md: URL, bytes and sha256 of every downloaded file (files fetched with plain curl, no login):
  curl -L -o data/<name> "https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/<url-encoded path>"
"""
import hashlib
import os
import time

from common import DATA, ROOT, write_text

BASE = "https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/"
FILES = [("incidents_y2024.csv", "incidents_y2024.csv", 64241283),
         ("sensor_meta_feature.csv", "sensor_meta_feature.csv", 3805662),
         ("node_order.npy", "node_order.npy", 135904),
         ("2024_p09.npy", "year_2024%2Fyear_2024%2F2024_p09.npy", 3519314048),
         ("2024_p10.npy", "year_2024%2Fyear_2024%2F2024_p10.npy", 3636624512),
         ("2024_p11.npy", "year_2024%2Fyear_2024%2F2024_p11.npy", 3519314048),
         ("2024_p12.npy", "year_2024%2Fyear_2024%2F2024_p12.npy", 3636624512)]

L = ["# Sources\n",
     "XTraffic / TraffiDent, Kaggle dataset `gpxlcj/xtraffic` (https://www.kaggle.com/datasets/gpxlcj/xtraffic). "
     "Licence stated on Kaggle: **CC BY-NC 4.0** (research use, not commercial; cite Gou et al., TraffiDent, "
     "NeurIPS 2025 Datasets and Benchmarks). Downloaded 2026-12-30 with plain curl, no login. The two CSV files "
     "were copied from the scout's download of the same URLs (`../techniques-survey/raw/`); their sizes "
     "match the Kaggle file list.\n",
     "Chosen: the 2024 incident log, the sensor table, the row order, and the four monthly sensor files "
     "September-December 2024 (7 of 43 files, 14.4 of 112 GB). Reasons in `plan.md` section 1.\n",
     "| file | URL | bytes | bytes in the Kaggle list | sha256 |", "|---|---|---|---|---|"]
for name, path, listed in FILES:
    p = os.path.join(DATA, name)
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 24)
            if not b:
                break
            h.update(b)
    n = os.path.getsize(p)
    L.append(f"| `{name}` | {BASE}{path} | {n} | {listed}{'' if n == listed else ' **MISMATCH**'} | `{h.hexdigest()}` |")
    print(name, n, n == listed, flush=True)
L.append("")
L.append("`2024_p11.npy` was fetched in two byte ranges (0-2,849,999,999 and 2,850,000,000-end) because one "
         "connection was slow; the joined size matches the list.\n")
L.append("Live inputs (read-only, collected by other agents on this machine): "
         "`../../local/pems_live/data/` (open Caltrans PeMS 5-minute files, "
         "https://pems.dot.ca.gov/feeds/), `../../local/pems_live/vds_config.xml.gz` (station table), "
         "`../../local/cams/data2/incidents.jsonl` and `places.jsonl` (CHP live incident page), "
         "`../../local/pems_arch/data/` (open PeMS daily archive, November-December 2026).\n")
L.append(f"Written {time.strftime('%Y-%m-%d %H:%M')} by `00_sources.py`.\n")
write_text(os.path.join(ROOT, "sources.md"), "\n".join(L))
