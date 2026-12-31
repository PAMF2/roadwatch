"""Shared constants and helpers of the camera training (see plan.md). Read-only on every source folder."""
import glob, hashlib, json, math, os, re
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
if os.environ.get("CAM_IDLE") == "1" and os.name == "nt":        # low-consumption mode: Windows idle priority class
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)
CAMS = "../../local/cams"
LIVE = "../../local/pems_live/data"
RW = "../.."
CACHE = HERE + "/cache"
DAY0 = 1798617600                 # 2026-12-30 00:00 Pacific standard time (08:00 UTC), unix seconds
T_LIVE = DAY0 + 8 * 3600 + 45 * 60   # first live sensor file: 08:45 Pacific
T_CUT_A = DAY0 + 15 * 3600 + 15 * 60   # 15:15 Pacific: stage A stills before = training, after = test (plan.md)
T_CUT_B = DAY0 + 14 * 3600          # 14:00 Pacific: stage B and C anchors before = training, after = test (plan.md)
T_FREEZE = DAY0 + 17 * 3600 + 45 * 60   # 17:45 Pacific: end of the test span (plan.md)
TEST_SHARE = 30                   # percent of cameras held out
ROUTE = re.compile(r"\b(?:I|SR|US|HWY|CA|RTE)[\s-]?0*(\d{1,3})\b(?:\s+([NSEW])\b)?", re.I)
COLLISION = re.compile(r"collision|hit and run", re.I)


def is_test_cam(k):
    """Deterministic camera split, fixed before any model existed: md5 of the camera number."""
    return int(hashlib.md5(("cam%d" % int(k)).encode()).hexdigest(), 16) % 100 < TEST_SHARE


def metres(lat1, lon1, lat2, lon2):
    k = np.radians
    return 6371000.0 * np.hypot((k(lon2) - k(lon1)) * np.cos(k((np.asarray(lat1) + lat2) / 2)), k(lat2) - k(lat1))


def cameras():
    """All Caltrans cameras in service with a still, in the collectors' order: index = camera number k."""
    out = []
    for f in sorted(glob.glob(CAMS + "/cams_*.json")):
        for x in json.load(open(f, encoding="utf-8"))["data"]:
            c = x["cctv"]
            if c["inService"] == "true" and c["imageData"]["static"]["currentImageURL"]:
                loc = c["location"]
                m = re.search(r"(\d+)", loc.get("route") or "")
                out.append({"k": len(out), "district": int(loc["district"]), "route": int(m.group(1)) if m else -1,
                            "dir": (loc.get("direction") or "")[:1].upper(), "lat": float(loc["latitude"]),
                            "lon": float(loc["longitude"]), "name": " ".join((loc.get("locationName") or "").split()),
                            "upd": c["imageData"]["static"].get("currentImageUpdateFrequency") or "",
                            "url": c["imageData"]["static"]["currentImageURL"]})
    return out


def sun_elevation(ts, lat, lon):
    """Sun elevation in degrees (NOAA short formula, good to about half a degree). ts unix seconds."""
    ts, lat, lon = np.asarray(ts, float), np.asarray(lat, float), np.asarray(lon, float)
    d = ts / 86400.0 + 2440587.5 - 2451545.0
    g = np.radians((357.529 + 0.98560028 * d) % 360)
    q = (280.459 + 0.98564736 * d) % 360
    L = np.radians((q + 1.915 * np.sin(g) + 0.020 * np.sin(2 * g)) % 360)
    e = np.radians(23.439 - 0.00000036 * d)
    ra = np.arctan2(np.cos(e) * np.sin(L), np.cos(L))
    dec = np.arcsin(np.sin(e) * np.sin(L))
    gmst = (18.697374558 + 24.06570982441908 * d) % 24
    ha = np.radians((gmst * 15 + lon) % 360) - ra
    la = np.radians(lat)
    return np.degrees(np.arcsin(np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha)))


def pacific_unix(s):
    """'Dec 30 2026  1:08PM' or '2026-12-30 13:08' (Pacific standard time, December) -> unix seconds."""
    import datetime as dt
    s = " ".join(s.split())
    try: t = dt.datetime.strptime(s, "%b %d %Y %I:%M%p")
    except ValueError: t = dt.datetime.strptime(s, "%Y-%m-%d %H:%M")
    return (t - dt.datetime(2026, 12, 30)).total_seconds() + DAY0


def auc(y, s):
    """Area under the ROC curve by ranks (ties averaged). NaN when one class is missing."""
    from scipy.stats import rankdata
    y = np.asarray(y, bool); s = np.asarray(s, float)
    n1, n0 = y.sum(), (~y).sum()
    if n1 == 0 or n0 == 0: return float("nan")
    r = rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def boot_auc(y, s, groups, n=1000, seed=0):
    """AUC with a 95% interval from a bootstrap over groups (cameras or events), so that stills of one camera
    are not counted as independent."""
    y = np.asarray(y, bool); s = np.asarray(s, float); groups = np.asarray(groups)
    a = auc(y, s)
    if a != a: return a, float("nan"), float("nan")
    ug, gi = np.unique(groups, return_inverse=True)
    idx = [np.nonzero(gi == j)[0] for j in range(len(ug))]
    rng = np.random.default_rng(seed); out = []
    for _ in range(n):
        pick = np.concatenate([idx[j] for j in rng.integers(0, len(ug), len(ug))])
        v = auc(y[pick], s[pick])
        if v == v: out.append(v)
    if len(out) < n / 2: return a, float("nan"), float("nan")
    return a, float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def prec_at_recall(y, s, recall):
    """Precision at the highest threshold that reaches the recall; and the threshold."""
    y = np.asarray(y, bool); s = np.asarray(s, float)
    if y.sum() == 0: return float("nan"), float("nan")
    o = np.argsort(-s, kind="stable"); tp = np.cumsum(y[o]); k = int(np.searchsorted(tp, math.ceil(recall * y.sum())))
    k = min(k, len(o) - 1)
    return float(tp[k] / (k + 1)), float(s[o][k])
