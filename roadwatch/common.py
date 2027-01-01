"""Shared definitions of roadwatch: folders, constants of the detector, Pacific time, polite HTTP, small helpers.

Everything the other modules agree on lives here, so a number is defined once. The constants marked "research"
are the ones the model was trained with; changing them changes the scores.
"""
import datetime as dt
import json
import os
import threading
import time
import urllib.error
import urllib.request

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "2")              # the whole product stays within 2 CPU threads

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("ROADWATCH_DATA") or os.path.join(ROOT, "data")
MODEL_DIR = os.environ.get("ROADWATCH_MODEL") or os.path.join(ROOT, "model")
WEB = os.path.join(ROOT, "web")


def manifest_file(model_dir=None):
    """The manifest in use: `model/manifest.json`, or `model/manifest_<NAME>.json` when another model is
    selected (`python run.py --model NAME`, or the environment variable ROADWATCH_MANIFEST=NAME)."""
    name = os.environ.get("ROADWATCH_MANIFEST")
    return os.path.join(model_dir or MODEL_DIR, f"manifest_{name}.json" if name else "manifest.json")

USER_AGENT = "roadwatch research prototype (https://github.com/PAMF2)"
FEED_5MIN = "https://pems.dot.ca.gov/feeds/D%d/Data/5min/"
FEED_ARCHIVE = "https://pems.dot.ca.gov/feeds/clhouse/d%02d/%04d/%02d/text/station_5min/"
FEED_INCIDENTS = "https://quickmap.dot.ca.gov/data/chp-only.kml"

DISTRICTS = (3, 4, 5, 6, 7, 8, 10, 11, 12)
DISTRICT_NAMES = {3: "Sacramento area", 4: "Bay Area", 5: "Central Coast", 6: "Fresno / Bakersfield",
                  7: "Los Angeles", 8: "San Bernardino / Riverside", 10: "Stockton", 11: "San Diego",
                  12: "Orange County"}
DAY = 288                                   # 5-minute steps in a day
EPOCH = dt.datetime(2017, 1, 1)             # step 0; a Sunday, Pacific wall clock (research: weekday of a step)
OBS_MIN = 50                                # research: a station-step is "measuring" when % observed >= 50
QUIET = 6                                   # research: an alarm run ends after 6 steps (30 min) without a flag
HIST = 44                                   # research: steps of history loaded before the first scored step


RETENTION = {"raw_days": 14, "outcome_days": 60}


def config_path():
    return os.environ.get("ROADWATCH_CONFIG") or os.path.join(ROOT, "config.json")


def retention():
    """Days kept, from "retention" in config.json: `raw_days` for the collected sensor files, the scores and the
    recurrence tables; `outcome_days` for the day arrays (speed, flow, occupancy, % observed) and the usual
    profiles, which are what the delay after a logged collision is computed from."""
    own = (read_json(config_path(), {}) or {}).get("retention", {})
    return {k: int(own.get(k, v)) for k, v in RETENTION.items()}


def live_dir():
    return os.path.join(DATA, "live")


def state_dir():
    return os.path.join(DATA, "state")


def path(*parts):
    """A path inside the data folder; the folder is created."""
    p = os.path.join(DATA, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


# ------------------------------------------------------------------ time
def _nth_sunday(year, month, n):
    d = dt.date(year, month, 1)
    return d + dt.timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))


def pacific(utc):
    """Pacific wall clock (naive datetime) for a naive UTC datetime. United States rule since 2007: daylight time
    from the second Sunday of March 10:00 UTC to the first Sunday of November 09:00 UTC."""
    start = dt.datetime.combine(_nth_sunday(utc.year, 3, 2), dt.time(10))
    end = dt.datetime.combine(_nth_sunday(utc.year, 11, 1), dt.time(9))
    return utc - dt.timedelta(hours=7 if start <= utc < end else 8)


def now_utc():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def now_pacific():
    return pacific(now_utc())


def step_of(t):
    """Global 5-minute step of a Pacific wall-clock datetime (the step that starts at or before t)."""
    return int((t - EPOCH).total_seconds() // 300)


def time_of(step):
    return EPOCH + dt.timedelta(minutes=5 * int(step))


def day_of(date):
    """Day number (steps // 288) of a date or datetime."""
    return (dt.datetime(date.year, date.month, date.day) - EPOCH).days


def date_of(day):
    return (EPOCH + dt.timedelta(days=int(day))).date()


def fmt(t):
    return t.strftime("%Y-%m-%d %H:%M")


def parse_time(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M")


# ------------------------------------------------------------------ files
def write_text(p, text):
    """Write a text file with Unix line ends, through a temporary file, so a reader never sees half a file."""
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, p)


def write_json(p, obj):
    write_text(p, json.dumps(obj, indent=1))


def read_json(p, default=None):
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def iter_jsonl(p):
    """The rows of a JSONL file one at a time: the file is never held in memory. For the logs that grow
    (alarms, incidents): a reader keeps the rows of the period it works on and lets the others go."""
    if not os.path.exists(p):
        return
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except ValueError:
                    pass                    # a line cut by a crash while writing


def read_jsonl(p):
    """Every row of a JSONL file as a list: for files that stay small."""
    return list(iter_jsonl(p))


def append_jsonl(p, rows):
    with open(p, "a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


class Tail:
    """Rows of a growing JSONL file, read incrementally; only rows newer than `hours` are kept in memory.
    `file` is a function that returns the path; `time_key` names the row's 'YYYY-MM-DD HH:MM' field."""

    def __init__(self, file, time_key, hours=26):
        self.file, self.key, self.hours = file, time_key, hours
        self.offset, self.rows, self.lock = 0, [], threading.Lock()

    def get(self):
        with self.lock:
            p = self.file()
            size = os.path.getsize(p) if os.path.exists(p) else 0
            if size < self.offset:                       # the file was replaced
                self.offset, self.rows = 0, []
            limit = fmt(now_pacific() - dt.timedelta(hours=self.hours))
            if size > self.offset:
                with open(p, "rb") as f:
                    if self.offset == 0 and size > 64 << 20:
                        f.seek(size - (64 << 20))        # a very long history: the last 64 MB are enough
                        f.readline()
                    else:
                        f.seek(self.offset)
                    self.offset = f.tell()
                    for line in f:                       # line by line: the first read of a long file holds
                        if not line.endswith(b"\n"):     # no more than the rows it keeps
                            break                        # a last line still being written waits
                        self.offset += len(line)
                        try:
                            r = json.loads(line.decode("utf-8", "replace"))
                        except ValueError:
                            continue
                        if (r.get(self.key) or "") >= limit:
                            self.rows.append(r)
            if self.rows and self.rows[0][self.key] < limit:
                self.rows = [r for r in self.rows if r[self.key] >= limit]
            return list(self.rows)


def save_npy(p, a):
    tmp = p + ".tmp.npy"
    np.save(tmp, a)
    os.replace(tmp, p)


# ------------------------------------------------------------------ network
_last_request = [0.0]


def http_post_json(url, obj, timeout=15):
    """POST one JSON body with our user agent. Returns the HTTP status; raises OSError on failure."""
    req = urllib.request.Request(url, data=json.dumps(obj).encode("utf-8"), method="POST",
                                 headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        raise OSError(f"HTTP {e.code}") from None


def http_get(url, timeout=60, tries=4, gap=0.3, sink=None, progress=None):
    """One polite GET: our user agent, at least `gap` seconds after the previous request of this process, and
    a growing wait after an error (5, 20, 60 s). Returns the body, or writes it to the path `sink` (through a
    .part file) and returns the number of bytes. `progress(done, total)` is called while a file is saved."""
    err = None
    for attempt in range(tries):
        wait = _last_request[0] + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if sink is None:
                    return r.read()
                total = int(r.headers.get("Content-Length") or 0)
                n = 0
                with open(sink + ".part", "wb") as f:
                    while True:
                        b = r.read(1 << 18)
                        if not b:
                            break
                        f.write(b)
                        n += len(b)
                        if progress:
                            progress(n, total)
                if total and n != total:
                    raise OSError(f"short read {n} of {total}")
                os.replace(sink + ".part", sink)
                return n
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (403, 404):
                break                       # asking again will not help
        except Exception as e:              # time-out, reset, DNS: wait and try again
            err = e
        finally:
            _last_request[0] = time.time()
        if attempt + 1 < tries:
            time.sleep((5, 20, 60)[min(attempt, 2)])
    raise OSError(f"GET {url} failed: {err}")


# ------------------------------------------------------------------ geometry
def metres(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres; accepts numbers or numpy arrays."""
    la1, lo1, la2, lo2 = (np.radians(np.asarray(x, float)) for x in (lat1, lon1, lat2, lon2))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000.0 * np.arcsin(np.sqrt(h))


def percentile_interval(values, lo=2.5, hi=97.5):
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return None
    return [float(np.percentile(v, lo)), float(np.percentile(v, hi))]


def log(*a):
    print(now_pacific().strftime("%H:%M:%S"), *a, flush=True)


