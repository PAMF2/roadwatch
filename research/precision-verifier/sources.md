# Sources

XTraffic / TraffiDent, Kaggle dataset `gpxlcj/xtraffic` (CC BY-NC 4.0: research use, not commercial; Gou et al., NeurIPS 2025 Datasets and Benchmarks). Downloaded 2026-12-30 with plain curl, no login, as byte ranges (`data/dl.sh`); the ranges are kept as `data/pMM.partK` and read in order by `01_prepare.py` (class `Parts`), which checks the total size against the numpy header.

| file | use | URL | bytes | expected | sha256 of the ranges in order |
|---|---|---|---|---|---|
| `2024_p06.npy` (4 ranges) | June 2024: earlier weeks for the July and August profiles and estimate flags | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F2024_p06.npy | 3519314048 | 3519314048 | `026c8995d13a24007edf0fc922321864bd7b376a0c9816de9a6e310311fd6930` |
| `2024_p07.npy` (6 ranges) | July 2024: earlier weeks for August; later added to the verifier's training rows (plan addition 4) | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F2024_p07.npy | 3636624512 | 3636624512 | `92ad5a2e58e493904828f7b5fb7d6d3600a57d7e6f2d1f1f8581f82e6487f13d` |
| `2024_p08.npy` (6 ranges) | August 2024: the sealed test month | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F2024_p08.npy | 3636624512 | 3636624512 | `788643c83534e2ea1edaa774a4ed5869745857040b61f87e82052cae7069fd2c` |

Read-only from DetectorXT (`../2024-dispatch-log`): `work/V.f16`, `O.f16`, `Q.f16`, `PV.f16`, `PO.f16`, `PQ.f16` (September-November rows only; the loader refuses December), `work/sensors.csv`, `work/score_GB_val.f16` (its frozen booster on November), `work/model_GB.txt` (the frozen booster, used to score July and August), `work/X_train.npy`, `y_train.npy`, `ctx_train_{rep,busy,pos}.npy` (its training rows, to cross-fit the first stage on the train span), `data/incidents_y2024.csv`, `data/sensor_meta_feature.csv`, `common.py` (copied verbatim as `xtc.py`), `pylib/` (LightGBM).

Written 2026-12-30 19:02 by `00_sources.py`.
