"""The collector: keeps the open 5-minute sensor files of nine Caltrans districts and the highway patrol
incident feed, into `data/`.

Sensor files: `https://pems.dot.ca.gov/feeds/D<n>/Data/5min/` lists the last 35 minutes or so; each file not on
disk yet is saved as `data/live/D<nn>_<YYYYMMDDHHMMSS>.gz`. Incidents: `https://quickmap.dot.ca.gov/data/chp-only.kml`;
each incident is appended once to `data/incidents.jsonl` with its number, type, logged time, coordinates and
the road text. The dispatcher's free-text log lines of the feed are **not** kept (they can describe vehicles).

Polite and resumable: one request at a time with a pause between requests, a user agent that names the project,
a growing wait after errors, nothing fetched twice. Old sensor files and day arrays are deleted after
`keep_days`.

  python -m roadwatch.collect              loop, one round every 4 minutes
  python -m roadwatch.collect --once       one round
"""
import argparse
import datetime as dt
import glob
import gzip
import html
import os
import re
import shutil
import time

from .common import (DISTRICTS, FEED_5MIN, FEED_INCIDENTS, append_jsonl, fmt, http_get, live_dir, log, now_pacific,
                     path, read_jsonl, state_dir)

CYCLE_S = 240
COLLISION = re.compile(r"collision|hit and run", re.I)
ROUTE = re.compile(r"\b(?:I|SR|US|HWY|CA|RTE)[\s-]?0*(\d{1,3})\b(?:\s+([NSEW])\b)?", re.I)


def incidents_path():
    return path("incidents.jsonl")


# ------------------------------------------------------------------ sensors
def fetch_sensors(districts=DISTRICTS):
    """Save every listed 5-minute file not on disk yet. Returns (new files, errors)."""
    os.makedirs(live_dir(), exist_ok=True)
    new = bad = 0
    for d in districts:
        try:
            listing = http_get(FEED_5MIN % d, timeout=40, tries=2).decode("utf-8", "replace")
        except OSError:
            bad += 1
            continue
        for name in sorted(set(re.findall(r'href="(5minagg_\d{14}\.txt)"', listing))):
            p = os.path.join(live_dir(), "D%02d_%s.gz" % (d, name[8:22]))
            if os.path.exists(p):
                continue
            try:
                body = http_get(FEED_5MIN % d + name, timeout=40, tries=2)
            except OSError:
                bad += 1
                continue
            if len(body) > 1000:                       # an empty or cut file is asked for again next round
                with open(p + ".part", "wb") as f:
                    f.write(gzip.compress(body))
                os.replace(p + ".part", p)
                new += 1
    return new, bad


def backfill(folder):
    """Copy live files (D<nn>_<stamp>.gz) from another folder, for example an earlier collection."""
    os.makedirs(live_dir(), exist_ok=True)
    n = 0
    for p in sorted(glob.glob(os.path.join(folder, "D*_*.gz"))):
        q = os.path.join(live_dir(), os.path.basename(p))
        if not os.path.exists(q):
            shutil.copyfile(p, q + ".part")
            os.replace(q + ".part", q)
            n += 1
    return n


# ------------------------------------------------------------------ incidents
def road_of(place):
    """(route number, direction) read from the road text of an incident, e.g. 'Sr99 S / Cartmill Ave Ofr' ->
    (99, 'S'); (None, None) when no state route is named."""
    m = ROUTE.search(place or "")
    if not m:
        return None, None
    return int(m.group(1)), (m.group(2).upper() if m.group(2) else None)


def _logged(text):
    """'Dec 30 2026 12:23PM' -> '2026-12-30 12:23' (Pacific wall clock, as given by the feed)."""
    try:
        return fmt(dt.datetime.strptime(" ".join(text.split()), "%b %d %Y %I:%M%p"))
    except (ValueError, AttributeError):
        return None


def incident_row(number, kind, logged, lat, lon, place, first_seen):
    route, direction = road_of(place)
    return {"id": number, "type": kind, "collision": bool(COLLISION.search(kind or "")), "logged": logged,
            "first_seen": first_seen, "lat": lat, "lon": lon, "place": place, "route": route, "direction": direction}


def parse_incidents(kml, first_seen=None):
    """The incident feed (KML text) -> list of incident rows. Only the number, type, logged time, road text and
    coordinates are read; the log lines are skipped."""
    first_seen = first_seen or fmt(now_pacific())
    out = []
    for pm in re.findall(r"<Placemark>.*?</Placemark>", kml, re.S):
        t = html.unescape(pm)
        num = re.search(r"CHP Incident (\w+)", t)
        xy = re.search(r"<coordinates>\s*(-?[\d.]+),(-?[\d.]+)", t)
        if not num or not xy:
            continue
        kind = re.search(r'iw-title">(.*?)</h2>', t, re.S)
        first = re.search(r'iw-text">\s*(\w{3} +\d+ \d{4} +\d+:\d+[AP]M)\s*(?:<br\s*/?>\s*([^<]*))?', t)
        out.append(incident_row(num.group(1), kind.group(1).strip() if kind else "",
                                _logged(first.group(1)) if first else None, float(xy.group(2)), float(xy.group(1)),
                                " ".join((first.group(2) or "").split()) if first else "", first_seen))
    return out


class Incidents:
    """Appends each incident once."""

    def __init__(self):
        self.seen = {r["id"] for r in read_jsonl(incidents_path())}

    def add(self, rows):
        new = [r for r in rows if r["id"] not in self.seen and r["logged"]]
        if new:
            append_jsonl(incidents_path(), new)
            self.seen |= {r["id"] for r in new}
        return len(new)

    def fetch(self):
        return self.add(parse_incidents(http_get(FEED_INCIDENTS, timeout=40, tries=2).decode("utf-8", "replace")))

    def import_file(self, p):
        """Take incidents from an earlier collection: a JSONL file with the keys incident, type, logged
        ('Dec 30 2026 12:17PM'), 'first seen' (Unix seconds), lat, lon; road texts from `places.jsonl` beside it
        (keys incident, place) when that file exists."""
        places = {r["incident"]: r.get("place", "") for r in
                  read_jsonl(os.path.join(os.path.dirname(p), "places.jsonl"))}
        from .common import pacific
        rows = []
        for r in read_jsonl(p):
            seen = fmt(pacific(dt.datetime.fromtimestamp(r["first seen"], dt.timezone.utc).replace(tzinfo=None)))
            rows.append(incident_row(r["incident"], r.get("type", ""), _logged(r.get("logged")), r["lat"], r["lon"],
                                     places.get(r["incident"], ""), seen))
        return self.add(rows)


# ------------------------------------------------------------------ pruning
def prune(keep_days=14):
    """Delete sensor files and day arrays older than keep_days. Alarms and incidents are small and are kept."""
    limit = (now_pacific() - dt.timedelta(days=keep_days)).strftime("%Y%m%d")
    n = 0
    for p in glob.glob(os.path.join(live_dir(), "D*_*.gz")):
        if os.path.basename(p)[4:12] < limit:
            os.remove(p)
            n += 1
    for p in glob.glob(os.path.join(state_dir(), "*_????????.npy")) + glob.glob(path("profile", "usual_*.npz")):
        if os.path.basename(p).rsplit("_", 1)[1][:8] < limit:
            os.remove(p)
            n += 1
    return n


def round_once(incidents, keep_days=14):
    """One collection round. Returns a small report."""
    new, bad = fetch_sensors()
    try:
        inc = incidents.fetch()
    except OSError:
        inc, bad = 0, bad + 1
    return {"sensor_files": new, "incidents": inc, "errors": bad, "pruned": prune(keep_days)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--keep-days", type=int, default=14)
    a = ap.parse_args()
    inc, wait = Incidents(), CYCLE_S
    while True:
        t0 = time.time()
        r = round_once(inc, a.keep_days)
        log("collect", r)
        if a.once:
            break
        wait = min(wait * 2, 1800) if r["errors"] and not r["sensor_files"] else CYCLE_S     # back off when down
        time.sleep(max(20, wait - (time.time() - t0)))


if __name__ == "__main__":
    main()
