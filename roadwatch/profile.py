"""The usual profile of every station for one day, built from the open PeMS archive.

For a station and a day: the median, over the three most recent archive days with the same weekday and the time
slot +-2 steps (10 minutes), of the values measured there (% observed >= 50): usual speed, usual occupancy,
usual flow, and the spread of speed (interquartile range / 1.349, at least 1 mph). This is the rule of the
research study, with the same arithmetic (values are kept as 16-bit floats, as there).

Archive days are looked for first in `--archive DIR` (a folder that already holds the daily files
`dDD_text_station_5min_YYYY_MM_DD.txt.gz`), then in `data/archive/`, and are downloaded otherwise (about 110 MB
for one day of all nine districts; one request at a time, with a progress line). A parsed day is cached in
`data/archive/parsed/`, a finished profile in `data/profile/`.

The slot +-2 steps reaches into the day before and after each archive day at midnight. Those neighbouring days
are used when they are already on disk and skipped otherwise (pass `--edges` to download them too); without
them the four slots around midnight rest on fewer values.

  python -m roadwatch.profile                       profile for today and tomorrow (Pacific time)
  python -m roadwatch.profile --day 2026-12-30 --archive /path/to/pems_archive
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time

import numpy as np
import pandas as pd

from .common import DAY, DISTRICTS, FEED_ARCHIVE, OBS_MIN, date_of, day_of, http_get, log, now_pacific, path
from .model import load_stations

KEYS = ("speed", "occ", "flow", "spread")
WEEKS = 3                    # archive days used
MAX_WEEKS_BACK = 10          # how far back to look for them


def archive_name(district, date):
    return f"d{district:02d}_text_station_5min_{date:%Y_%m_%d}.txt.gz"


def parse_archive_file(p, date):
    """One daily archive file -> ids [n] and speed, flow, occ (float16), obs (uint8) as [288, n], mainline
    stations only. Fields used: 0 time stamp (start of the interval, Pacific wall clock), 1 station, 5 lane type,
    8 % observed, 9 total flow (vehicles per 5 min), 10 average occupancy (0-1), 11 average speed (mph)."""
    d = pd.read_csv(p, header=None, usecols=[0, 1, 5, 8, 9, 10, 11], names=["t", "id", "type", "obs", "flow", "occ", "speed"],
                    dtype={"t": str, "id": np.int64, "type": str, "obs": np.float32, "flow": np.float32,
                           "occ": np.float32, "speed": np.float32}, float_precision="round_trip")
    d = d[(d.type == "ML").values]
    codes, stamps = pd.factorize(d.t)
    start = pd.Timestamp(date)
    step = ((pd.to_datetime(np.asarray(stamps, dtype=str), format="%m/%d/%Y %H:%M:%S") - start)
            / pd.Timedelta(minutes=5)).astype(int).values[codes]
    ids, si = np.unique(d.id.values, return_inverse=True)
    order = np.nonzero((step >= 0) & (step < DAY))[0][::-1]      # written in reverse: the first occurrence wins
    st, sj = step[order], si[order]
    out = {"ids": ids.astype(np.int64)}
    for k in ("speed", "flow", "occ"):
        a = np.full((DAY, len(ids)), np.nan, np.float16)
        a[st, sj] = d[k].values[order]
        out[k] = a
    obs = np.zeros((DAY, len(ids)), np.uint8)
    obs[st, sj] = np.nan_to_num(d.obs.values[order], nan=0).astype(np.uint8)
    out["obs"] = obs
    return out


class Archive:
    """Finds, downloads and parses archive days. `folders`: local folders searched for raw daily files."""

    def __init__(self, folders=()):
        self.folders = [f for f in folders if f]
        self._listing = {}
        self._parsed = {}

    def parsed_path(self, district, date):
        return path("archive", "parsed", f"d{district:02d}_{date:%Y_%m_%d}.npz")

    def raw_path(self, district, date):
        for f in self.folders + [os.path.dirname(path("archive", "x"))]:
            p = os.path.join(f, archive_name(district, date))
            if os.path.exists(p):
                return p
        return None

    def local(self, district, date):
        return os.path.exists(self.parsed_path(district, date)) or self.raw_path(district, date) is not None

    def online(self, district, date):
        key = (district, date.year, date.month)
        if key not in self._listing or time.time() - self._listing[key][0] > 3600:      # a listing is good for an hour
            try:
                html = http_get(FEED_ARCHIVE % key, timeout=60).decode("utf-8", "replace")
                names = set(re.findall(r'href="(d\d\d_text_station_5min_[\d_]+\.txt\.gz)"', html))
            except OSError as e:
                names = set()                                 # a month not published yet answers 404
                if "404" not in str(e):
                    log("archive listing failed:", e)
            self._listing[key] = (time.time(), names)
        return archive_name(district, date) in self._listing[key][1]

    def available(self, district, date, download=True):
        return self.local(district, date) or (download and self.online(district, date))

    def get(self, district, date, download=True):
        """Parsed day (dict) or None when the day is neither on disk nor (if allowed) on the server."""
        key = (district, date)
        if key in self._parsed:
            return self._parsed[key]
        pp = self.parsed_path(district, date)
        if os.path.exists(pp):
            with np.load(pp) as z:
                out = {k: z[k] for k in ("ids", "speed", "flow", "occ", "obs")}
        else:
            raw, mine = self.raw_path(district, date), False
            if raw is None:
                if not (download and self.online(district, date)):
                    return None
                raw, mine = path("archive", archive_name(district, date)), True
                name = archive_name(district, date)
                tty = sys.stdout.isatty()

                def progress(n, total):
                    if tty:
                        print(f"\r  downloading {name}: {n / 1e6:5.1f} of {total / 1e6:.1f} MB", end="", flush=True)
                if not tty:
                    log("  downloading", name)
                http_get((FEED_ARCHIVE % (district, date.year, date.month)) + name, timeout=300, sink=raw,
                         progress=progress)
                if tty:
                    print()
            out = parse_archive_file(raw, date)
            np.savez_compressed(pp + ".tmp.npz", **out)
            os.replace(pp + ".tmp.npz", pp)
            if mine:
                os.remove(raw)                                # the parsed copy is enough; saves about 6 GB over time
        self._parsed = {k: v for k, v in list(self._parsed.items())[-40:]}
        self._parsed[key] = out
        return out


def quantiles(x, qs):
    """Quantiles along axis 0 ignoring NaN (linear interpolation between the sorted values)."""
    x = np.sort(x, axis=0)                                    # NaN go last
    cnt = np.isfinite(x).sum(0)
    out = []
    for q in qs:
        pos = q * np.maximum(cnt - 1, 0)
        lo = np.floor(pos).astype(np.int64)
        hi = np.minimum(lo + 1, np.maximum(cnt - 1, 0))
        a = np.take_along_axis(x, lo[None], 0)[0]
        b = np.take_along_axis(x, hi[None], 0)[0]
        v = a + (b - a) * (pos - lo)
        v[cnt == 0] = np.nan
        out.append(v)
    return out


def profile_path(day):
    return path("profile", f"usual_{date_of(day):%Y%m%d}.npz")


def build(day, S, archive, use=None, download=True, edges=False):
    """Usual speed, occ, flow, spread as float32 [288, stations] for day number `day`, and the archive dates used
    per district. `use`: {district: [dates]} to force the archive days (tests); else the three most recent."""
    date = date_of(day)
    N = len(S)
    out = {k: np.full((DAY, N), np.nan, np.float32) for k in KEYS}
    used = {}
    ids = S.id.values
    for n_d, dist in enumerate(DISTRICTS):
        cols = np.nonzero(S.district.values == dist)[0]
        if use is not None:
            refs = list(use.get(dist, []))
        else:
            refs = []
            for w in range(1, MAX_WEEKS_BACK + 1):
                r = date - dt.timedelta(days=7 * w)
                if archive.available(dist, r, download):
                    refs.append(r)
                if len(refs) == WEEKS:
                    break
        used[str(dist)] = [f"{r:%Y-%m-%d}" for r in refs]
        if not refs or len(cols) == 0:
            continue
        log(f"profile {date}: district {dist} ({n_d + 1} of {len(DISTRICTS)}) from {', '.join(used[str(dist)])}")
        col_of = pd.Index(ids[cols])

        def rows(r, lo, hi, field, need):
            """Measured values of rows lo..hi-1 of archive day r as float32 [hi-lo, len(cols)]; NaN where absent."""
            x = np.full((hi - lo, len(cols)), np.nan, np.float32)
            z = archive.get(dist, r, download and need)
            if z is None:
                return x
            j = col_of.get_indexer(z["ids"])
            ok = j >= 0
            v = z[field][lo:hi][:, ok].astype(np.float32)
            v[z["obs"][lo:hi][:, ok] < OBS_MIN] = np.nan
            x[:, j[ok]] = v
            return x

        one = dt.timedelta(days=1)
        for field in ("speed", "occ", "flow"):
            parts = []
            for r in refs:
                x = np.concatenate([rows(r - one, DAY - 2, DAY, field, edges), rows(r, 0, DAY, field, True),
                                    rows(r + one, 0, 2, field, edges)], 0)
                parts += [x[k:k + DAY] for k in range(5)]
            block = np.stack(parts, 0)
            if field == "speed":
                q25, med, q75 = quantiles(block, (0.25, 0.5, 0.75))
                out["speed"][:, cols] = med
                out["spread"][:, cols] = np.maximum((q75 - q25) / 1.349, 1.0)
            else:
                out[field][:, cols] = quantiles(block, (0.5,))[0]
    return out, used


def ensure(day, S=None, archive=None, download=True, edges=False):
    """The profile of a day, from `data/profile/` when it is there, else built and saved. Returns the dict of
    arrays, or None when nothing could be built (no archive day reachable): the caller scores without a profile."""
    p = profile_path(day)
    if os.path.exists(p):
        with np.load(p) as z:
            return {k: z[k] for k in KEYS}
    S = load_stations() if S is None else S
    out, used = build(day, S, archive or Archive(), download=download, edges=edges)
    if not any(used.values()):
        return None
    np.savez(p + ".tmp.npz", **out, used=json.dumps(used))
    os.replace(p + ".tmp.npz", p)
    log(f"profile {date_of(day)} saved")
    return out


def used_days(day):
    p = profile_path(day)
    if not os.path.exists(p):
        return None
    with np.load(p) as z:
        return json.loads(str(z["used"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--day", action="append", help="YYYY-MM-DD (may be repeated); default today and tomorrow")
    ap.add_argument("--archive", help="folder that already holds daily archive files")
    ap.add_argument("--edges", action="store_true", help="also download the days before and after (midnight slots)")
    ap.add_argument("--no-download", action="store_true")
    a = ap.parse_args()
    today = now_pacific().date()
    days = [dt.date.fromisoformat(x) for x in a.day] if a.day else [today, today + dt.timedelta(days=1)]
    arch = Archive([a.archive])
    for d in days:
        if ensure(day_of(d), archive=arch, download=not a.no_download, edges=a.edges) is None:
            log(f"profile {d}: no archive day found")
        else:
            log(f"profile {d}: ready, archive days {used_days(day_of(d))}")


if __name__ == "__main__":
    main()
