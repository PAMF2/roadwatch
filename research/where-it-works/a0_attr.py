"""Crash-report attributes aligned with the row index of ../2026-crash-reports/work/crashes.csv -> w/crash_attr.csv."""
import os
import numpy as np
import pandas as pd

OUT = "./w"
os.makedirs(OUT, exist_ok=True)
SRC = "../../local/pems_arch/crashes_2026.csv"
T0 = pd.Timestamp("2026-11-01 00:00")
want = {"Collision Id": "cid", "Crash Date Time": "t", "Latitude": "lat", "Longitude": "lon", "IsDeleted": "deleted",
        "NotificationDate": "tn", "DispatchNotified": "disp", "Collision Type Description": "ctype",
        "Weather 1": "weather", "Road Condition 1": "roadcond", "RoadwaySurfaceCode": "surface",
        "LightingDescription": "light", "NumberInjured": "inj", "NumberKilled": "killed", "HitRun": "hitrun",
        "IsTowAway": "tow", "MotorVehicleInvolvedWithDesc": "mviw", "PrimaryRoad": "road"}
h = pd.read_csv(SRC, nrows=0)
use = [c for c in h.columns if c.strip() in want]
d = pd.read_csv(SRC, usecols=use, dtype=str)
d = d.rename(columns={c: want[c.strip()] for c in use})
fmt = "%m/%d/%Y %I:%M:%S %p"
d["t"] = pd.to_datetime(d.t, format=fmt, errors="coerce")
d = d[(d.deleted != "True") & d.t.notna()].drop_duplicates("cid")
d = d[(d.t >= T0 - pd.Timedelta(minutes=90)) & (d.t < T0 + pd.Timedelta(days=58, minutes=90))]
d["lat"] = pd.to_numeric(d.lat, errors="coerce")
d["lon"] = -pd.to_numeric(d.lon, errors="coerce").abs()
d = d[d.lat.between(32, 42.5) & d.lon.between(-125, -114)].copy()
d["tmin"] = ((d.t - T0) / pd.Timedelta(minutes=1)).round().astype(int)
d["tn"] = pd.to_datetime(d.tn, format=fmt, errors="coerce")
d["tnmin"] = (d.tn - T0) / pd.Timedelta(minutes=1)
d["minute"] = d.t.dt.minute
C = pd.read_csv("../2026-crash-reports/work/crashes.csv", keep_default_na=False)
C["idx"] = np.arange(len(C))
for x in (C, d):
    x["k1"] = x.tmin.astype(int)
    x["k2"] = (x.lat * 1e6).round().astype(np.int64)
    x["k3"] = (x.lon * 1e6).round().astype(np.int64)
    x["k4"] = x.groupby(["k1", "k2", "k3"]).cumcount()
m = C[["idx", "k1", "k2", "k3", "k4"]].merge(d, on=["k1", "k2", "k3", "k4"], how="left", validate="1:1")
m = m.sort_values("idx")
print("rows", len(C), "matched", int(m.cid.notna().sum()))
for c in ("ctype", "weather", "roadcond", "surface", "light", "hitrun", "disp", "mviw"):
    m[c] = m[c].fillna("").str.strip()
m["inj"] = pd.to_numeric(m.inj, errors="coerce")
m["killed"] = pd.to_numeric(m.killed, errors="coerce")
m["tow"] = (m.tow == "True").astype(int)
cols = ["idx", "cid", "tmin", "tnmin", "minute", "ctype", "weather", "roadcond", "surface", "light", "inj", "killed",
        "hitrun", "tow", "disp", "mviw"]
m[cols].to_csv(os.path.join(OUT, "crash_attr.csv"), index=False, lineterminator="\n")
print(m.surface.value_counts().head(8).to_string())
print("notif share", m.tnmin.notna().mean(), "delay q", (m.tnmin - m.tmin).describe().to_string())
