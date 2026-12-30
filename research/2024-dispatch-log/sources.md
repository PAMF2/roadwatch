# Sources

XTraffic / TraffiDent, Kaggle dataset `gpxlcj/xtraffic` (https://www.kaggle.com/datasets/gpxlcj/xtraffic). Licence stated on Kaggle: **CC BY-NC 4.0** (research use, not commercial; cite Gou et al., TraffiDent, NeurIPS 2025 Datasets and Benchmarks). Downloaded 2026-12-30 with plain curl, no login. The two CSV files were copied from the scout's download of the same URLs (`../techniques-survey/raw/`); their sizes match the Kaggle file list.

Chosen: the 2024 incident log, the sensor table, the row order, and the four monthly sensor files September-December 2024 (7 of 43 files, 14.4 of 112 GB). Reasons in `plan.md` section 1.

| file | URL | bytes | bytes in the Kaggle list | sha256 |
|---|---|---|---|---|
| `incidents_y2024.csv` | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/incidents_y2024.csv | 64241283 | 64241283 | `3d7dc7a080a3b15273b383c38a657a6b68ddc77a18ac57be9928dd5eeb90ba6b` |
| `sensor_meta_feature.csv` | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/sensor_meta_feature.csv | 3805662 | 3805662 | `a1935d74fc61ada5c0b1d9b3f0161dd4dbcdfc0891c591017d2c1f218a7774bd` |
| `node_order.npy` | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/node_order.npy | 135904 | 135904 | `b69aae88cacbca49e0f0e4355009127f0ef3961fe7f689d2cee80d7172d486b7` |
| `2024_p09.npy` | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F2024_p09.npy | 3519314048 | 3519314048 | `87533715cea6fbc710ca7abd7fea00e7b57e2c4f7ac6a2f2e2e270354828268f` |
| `2024_p10.npy` | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F2024_p10.npy | 3636624512 | 3636624512 | `ff486d0c6b4567d06546b81b67118b3f899b70f6203db7e65acb559b82b9e429` |
| `2024_p11.npy` | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F2024_p11.npy | 3519314048 | 3519314048 | `c9e7d2bae6a803aaecf20d2a43fe9dcbff0c102c242180db89f8cd5e32b99cfd` |
| `2024_p12.npy` | https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/year_2024%2Fyear_2024%2F2024_p12.npy | 3636624512 | 3636624512 | `becd1272a588d8e9ad6f9b01a823434c7326069e129f091f5104d01d18713d68` |

`2024_p11.npy` was fetched in two byte ranges (0-2,849,999,999 and 2,850,000,000-end) because one connection was slow; the joined size matches the list.

Live inputs (read-only, collected by other agents on this machine): `../../local/pems_live/data/` (open Caltrans PeMS 5-minute files, https://pems.dot.ca.gov/feeds/), `../../local/pems_live/vds_config.xml.gz` (station table), `../../local/cams/data2/incidents.jsonl` and `places.jsonl` (CHP live incident page), `../../local/pems_arch/data/` (open PeMS daily archive, November-December 2026).

Written 2026-12-30 15:35 by `00_sources.py`.
