"""sources.md: what was downloaded for this work and what is read from DetectorXT (read-only).

  python 00_sources.py     (hashes the byte ranges in order = the hash of the whole file)"""
import glob
import hashlib
import os
import time

from pc import DATA, ROOT, XT, write_text

BASE = "https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F"
LISTED = {"06": 3519314048, "07": 3636624512, "08": 3636624512}
L = ["# Sources\n",
     "XTraffic / TraffiDent, Kaggle dataset `gpxlcj/xtraffic` (CC BY-NC 4.0: research use, not commercial; Gou et al., NeurIPS 2025 "
     "Datasets and Benchmarks). Downloaded 2026-12-30 with plain curl, no login, as byte ranges (`data/dl.sh`); the ranges are kept "
     "as `data/pMM.partK` and read in order by `01_prepare.py` (class `Parts`), which checks the total size against the numpy header.\n",
     "| file | use | URL | bytes | expected | sha256 of the ranges in order |", "|---|---|---|---|---|---|"]
USE = {"06": "June 2024: earlier weeks for the July and August profiles and estimate flags", 
       "07": "July 2024: earlier weeks for August; later added to the verifier's training rows (plan addition 4)",
       "08": "August 2024: the sealed test month"}
for mo, size in LISTED.items():
    fs = sorted(glob.glob(os.path.join(DATA, f"p{mo}.part*")), key=lambda p: int(p.rsplit("part", 1)[1]))
    h = hashlib.sha256()
    n = 0
    for f in fs:
        with open(f, "rb") as fh:
            while True:
                b = fh.read(1 << 24)
                if not b:
                    break
                h.update(b)
                n += len(b)
    L.append(f"| `2024_p{mo}.npy` ({len(fs)} ranges) | {USE[mo]} | {BASE}2024_p{mo}.npy | {n} | {size}{'' if n == size else ' **MISMATCH**'} | `{h.hexdigest()}` |")
    print(mo, n, n == size, flush=True)
L += ["",
      f"Read-only from DetectorXT (`{XT}`): `work/V.f16`, `O.f16`, `Q.f16`, `PV.f16`, `PO.f16`, `PQ.f16` (September-November rows only; "
      "the loader refuses December), `work/sensors.csv`, `work/score_GB_val.f16` (its frozen booster on November), `work/model_GB.txt` "
      "(the frozen booster, used to score July and August), `work/X_train.npy`, `y_train.npy`, `ctx_train_{rep,busy,pos}.npy` (its "
      "training rows, to cross-fit the first stage on the train span), `data/incidents_y2024.csv`, `data/sensor_meta_feature.csv`, "
      "`common.py` (copied verbatim as `xtc.py`), `pylib/` (LightGBM).\n",
      f"Written {time.strftime('%Y-%m-%d %H:%M')} by `00_sources.py`.\n"]
write_text(os.path.join(ROOT, "sources.md"), "\n".join(L))
