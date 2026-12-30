"""Roadside cameras near an alarm event, so a person can look before believing an alarm.

Caltrans publishes one camera list per district for use in applications, free of charge
(`https://cwwp2.dot.ca.gov/data/d<n>/cctv/cctvStatusD<nn>.json`; conditions of use: https://dot.ca.gov/conditions-of-use).
This module fetches the nine lists at most once a day and keeps, for every camera in service, its name, route,
viewing direction, coordinates and the address of its current still (`data/cameras.json`).

For an event it names up to 3 cameras on the same route within 2 km, nearest first; a camera that looks another
way than the event's direction of travel counts as 500 m further. Only the address of the still is passed on:
the browser loads the picture straight from Caltrans. roadwatch never downloads, stores, crops, enlarges or
analyses a picture.

  python -m roadwatch.cameras            fetch the lists now and print the count
"""
import json
import os
import re
import time

import numpy as np

from .common import DISTRICTS, http_get, log, metres, path, read_json, write_json

FEED = "https://cwwp2.dot.ca.gov/data/d%d/cctv/cctvStatusD%02d.json"
RADIUS_M = 2000.0
MAX_CAMERAS = 3
OTHER_WAY_M = 500.0
MAX_AGE_S = 24 * 3600


def cameras_path():
    return path("cameras.json")


def parse_list(text):
    """One district list (JSON text) -> rows for the cameras that are in service and have a still."""
    out = []
    for x in json.loads(text).get("data", []):
        c = x.get("cctv", {})
        loc, static = c.get("location", {}), c.get("imageData", {}).get("static", {})
        url = static.get("currentImageURL") or ""
        m = re.search(r"(\d+)", loc.get("route") or "")
        if c.get("inService") != "true" or not url.startswith("https://") or not m:
            continue
        try:
            lat, lon = float(loc["latitude"]), float(loc["longitude"])
        except (KeyError, ValueError):
            continue
        out.append({"name": " ".join((loc.get("locationName") or "").split()), "route": int(m.group(1)),
                    "direction": (loc.get("direction") or "")[:1].upper(), "lat": lat, "lon": lon, "url": url,
                    "update_min": static.get("currentImageUpdateFrequency") or None})
    return out


def refresh(force=False):
    """Fetch the lists when the saved copy is older than a day. Returns the number of cameras, or None when
    nothing was fetched. A district that does not answer keeps its cameras of the last good fetch."""
    old = read_json(cameras_path(), {"fetched": 0, "districts": {}})
    if not force and time.time() - old["fetched"] < MAX_AGE_S:
        return None
    districts = dict(old["districts"])
    for d in DISTRICTS:
        try:
            districts[str(d)] = parse_list(http_get(FEED % (d, d), timeout=60, tries=2).decode("utf-8", "replace"))
        except (OSError, ValueError) as e:
            log(f"camera list of district {d} failed: {e}")
    write_json(cameras_path(), {"fetched": time.time(), "districts": districts})
    return sum(len(v) for v in districts.values())


class Cameras:
    """The saved camera list, reloaded when the file changes."""

    def __init__(self):
        self.mtime, self.rows = None, []

    def load(self):
        p = cameras_path()
        m = os.path.getmtime(p) if os.path.exists(p) else None
        if m != self.mtime:
            self.mtime = m
            self.rows = [c for v in read_json(p, {"districts": {}})["districts"].values() for c in v]
            self.route = np.array([c["route"] for c in self.rows])
            self.lat = np.array([c["lat"] for c in self.rows])
            self.lon = np.array([c["lon"] for c in self.rows])
        return self.rows

    def near(self, route, direction, lat, lon):
        """Up to 3 cameras for a place on a route: [{name, url, km, direction, update_min}], best first."""
        if not self.load() or lat is None or lon is None:
            return []
        idx = np.nonzero(self.route == route)[0]
        if len(idx) == 0:
            return []
        d = metres(lat, lon, self.lat[idx], self.lon[idx])
        keep = d <= RADIUS_M
        idx, d = idx[keep], d[keep]
        rank = d + np.array([0.0 if self.rows[i]["direction"] == direction else OTHER_WAY_M for i in idx])
        out = []
        for k in np.argsort(rank)[:MAX_CAMERAS]:
            c = self.rows[idx[k]]
            out.append({"name": c["name"], "url": c["url"], "km": round(float(d[k]) / 1000, 1),
                        "direction": c["direction"], "update_min": c["update_min"]})
        return out

    def attach(self, events):
        """Add `cameras` to each event: a list (possibly empty), or None when no camera list was fetched yet."""
        have = bool(self.load())
        for e in events:
            e["cameras"] = self.near(e["route"], e["direction"], e["lat"], e["lon"]) if have else None
        return events


def main():
    print("cameras in service with a still:", refresh(force=True))


if __name__ == "__main__":
    main()
