"""Audit helpers, written independently of the research code (../2026-crash-reports is only READ)."""
import gzip, os, re, io
import numpy as np
import pandas as pd

HERE = "."
W = HERE + "/work"
RES = "../2026-crash-reports"
ARCH = "../../local/pems_arch"
VDS = "../../local/pems_live/vds_config.xml.gz"
ALL9 = [3, 4, 5, 6, 7, 8, 10, 11, 12]
SIX = [3, 5, 6, 8, 10, 11]
T0 = pd.Timestamp("2026-11-01 00:00")
NT = 58 * 288
D0, D1 = 30, 44                      # test days counted from 1 Nov: 1..14 Dec
I0, I1 = D0 * 288, D1 * 288


def wtext(path, s):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def stations_from_xml():
    """Mainline stations of the nine districts from the station table, sorted by (district, id)."""
    p = W + "/my_stations.csv"
    if os.path.exists(p):
        return pd.read_csv(p)
    txt = gzip.open(VDS, "rt", encoding="utf-8", errors="replace").read()
    rows = []
    parts = re.split(r'<district id="(\d+)"', txt)
    for k in range(1, len(parts), 2):
        d = int(parts[k])
        if d not in ALL9:
            continue
        for tag in re.findall(r"<vds\s[^>]*>", parts[k + 1]):
            at = dict(re.findall(r'([A-Za-z_]+)="([^"]*)"', tag))
            if at.get("type") != "ML":
                continue
            rows.append(dict(id=int(at["id"]), district=d, fwy=int(at["freeway_id"]), dir=at["freeway_dir"],
                             abs_pm=float(at["abs_pm"]), lat=float(at["latitude"]) if at.get("latitude") else np.nan,
                             lon=float(at["longitude"]) if at.get("longitude") else np.nan,
                             lanes=int(at["lanes"]) if at.get("lanes") else 0))
    s = pd.DataFrame(rows).drop_duplicates("id").sort_values(["district", "id"]).reset_index(drop=True)
    s.to_csv(p, index=False, lineterminator="\n")
    return s


def rd(name, lo, hi, dtype, n=10081, cols=None):
    """Rows lo..hi-1 of a saved [NT, n] array of the research folder (plain read)."""
    dt = np.dtype(dtype)
    out = []
    with open(f"{RES}/work/{name}.dat", "rb") as f:
        for a in range(lo, hi, 288):
            b = min(a + 288, hi)
            f.seek(a * n * dt.itemsize)
            x = np.fromfile(f, dtype=dt, count=(b - a) * n).reshape(b - a, n)
            out.append(x if cols is None else x[:, cols].copy())
    return np.concatenate(out)


def hav_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres (haversine), broadcasting."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(lon2 - lon1)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * 6371000.0 * np.arcsin(np.sqrt(a))
