"""The collector: keeps the open 5-minute sensor files of nine Caltrans districts and the highway patrol
incident feed, into `data/`.

Sensor files: `https://pems.dot.ca.gov/feeds/D<n>/Data/5min/` lists the last 35 minutes or so; each file not on
disk yet is saved as `data/live/D<nn>_<YYYYMMDDHHMMSS>.gz`. Incidents: `https://quickmap.dot.ca.gov/data/chp-only.kml`;
each incident is appended once to `data/incidents.jsonl` with its number, type, logged time, coordinates and
the road text. The dispatcher's free-text log lines of the feed are **not** kept (they describe vehicles, and
carry plates and names). What is kept of them, in `data/incident_details.jsonl`, is read on the fly and holds no
text: the time and number of a line, and the codes found in it (lanes blocked and how many, all lanes, lanes
open, closure, SigAlert, ambulance, fire, tow, big rig, overturned, shoulder, centre divider, and a change of
the incident type, word for word only when it is a type the feed itself shows as a title, else its code alone).
The reading is a list of patterns (`DETAIL_FLAGS`), best effort, not a validated parser.

When an incident is no longer in the feed, one row goes to `data/incident_closes.jsonl`: the last fetch that still
held it (`last_seen`) and the first fetch without it (`gone`): the log entry closed between the two, and the
width of that window is `gone` minus `last_seen` (one round when the collector ran without a gap, longer after
downtime or a back-off), its last type, and when each of five codes was first written by
the dispatcher and first seen here (`flags`: blocking, lanes blocked if a number was stated, lanes open,
ambulance, SigAlert). A fetch that fails, or a feed that is empty or cut, closes nothing. The entries in the
feed at the last good fetch are kept in `data/incidents_open.json`, so a restart loses none.

Polite and resumable: one request at a time with a pause between requests, a user agent that names the project,
a growing wait after errors, nothing fetched twice. Retention (`config.json`, "retention"): the sensor files,
the scores and the recurrence tables are deleted after `raw_days` (14); the day arrays of speed, flow, occupancy
and % observed and the usual profiles after `outcome_days` (60), because the delay a collision went on to cause
can only be computed from them; the day files of the travel times on message signs (`context.py`) go with them.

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

from .common import (DISTRICTS, FEED_5MIN, FEED_INCIDENTS, append_jsonl, fmt, http_get, iter_jsonl, live_dir, log,
                     now_pacific, path, read_json, read_jsonl, retention, state_dir, write_json)

CYCLE_S = 240
COLLISION = re.compile(r"collision|hit and run", re.I)
ROUTE = re.compile(r"\b(?:I|SR|US|HWY|CA|RTE)[\s-]?0*(\d{1,3})\b(?:\s+([NSEW])\b)?", re.I)
OUTCOME_KINDS = ("speed", "flow", "occ", "obs")          # the day arrays the delay of a collision is computed from
DETAIL_LINE = re.compile(r"(\w{3} +\d+ \d{4} +\d+:\d+[AP]M)\s*\[(\d+)\]\s*(.*)", re.S)
NOT = r"(?<!NEG )(?<!NO )(?<!DECLINED )(?<!DECLINING )"
BLOCKING = re.compile(r"\b(?:BLKG|BLK'?ING|BLK'?D|BLOCK(?:ED|ING|S)?|HOLDING)\b")
# a denial or a doubt before the word, in the same part of the line: "NOT BLOCKING", "NO LANES BLOCKED", "UNK IF
# BLKG", "NOT SURE IF BLOCKING". "UNK WHICH LANE VEH IS BLKG" is blocking: the doubt is about the lane
DOUBT = re.compile(r"\b(?:NOT|NO|NEG|UNK(?:NOWN)? IF|DECLINED|DECLINING)\b")
PART = re.compile(r"//|--|[,;]| - ")


class _Blocking:
    """Matches a line in which some part (between //, --, a comma, a semicolon or a dash) says blocking without
    a denial or a doubt before the word."""

    @staticmethod
    def search(body):
        return any(not DOUBT.search(part[:m.start()]) for part in PART.split(body) for m in BLOCKING.finditer(part))


DETAIL_FLAGS = (                                         # read in the dispatcher's lines; the text is not kept
    ("blocking", _Blocking),
    ("all_lanes", re.compile(r"\b(?:ALL|BOTH)\s+(?:\w+\s+)?(?:LNS?|LANES?)\b(?!\s+(?:ARE\s+)?(?:OPEN|CLEAR))")),
    ("lanes_open", re.compile(r"\b(?:LNS?|LANES?)\s+(?:ARE\s+|NOW\s+)?(?:OPEN|CLEAR)|\bROADWAY\s+(?:IS\s+)?CLEAR")),
    ("closed", re.compile(NOT + r"\b(?:CLOSED(?! THEIR INCIDENT)|CLOSURE)\b")),
    ("sigalert", re.compile(r"\bSIG\s?ALERT")),
    ("ambulance", re.compile(NOT + r"\b(?:1141|AMBULANCE)\b")),
    ("fire", re.compile(NOT + r"\bFIRE\b|\bFD\b")),
    ("tow", re.compile(NOT + r"\b1185")),
    ("big_rig", re.compile(r"\b(?:BIG\s?RIG|SEMI|TRACTOR|JACK\s?KNIF\w*|TT)\b")),
    ("overturned", re.compile(NOT + r"\b(?:OVERTURN\w*|ROLL(?:ED)?\s?OVER|ON (?:ITS|IT'S|THEIR) (?:SIDE|ROOF)|"
                              r"ON (?:SIDE|ROOF)(?! OF)|O/T)\b")),
    ("shoulder", re.compile(r"\b(?:RS|RHS|R/S|LHS|SHOULDER|OFF (?:THE )?(?:RD|ROAD|FWY))\b")),
    ("divider", re.compile(r"\b(?:CD|CENTER DIVIDER)\b")))
LANES = re.compile(r"(?:#\s?|\b(?:LNS?|LANES?|BLKG|BLK'?ING|BLOCK(?:ED|ING|S)?|HOLDING)\s+)"
                   r"([1-8](?:\s*(?:,|/|AND|&|-|THRU)\s*#?\s?[1-8])*)\b(?!\s*VEH)")
# a type of the log: its code, then at most a few words ("1183-Trfc Collision-Unkn Inj", "CLOSURE of a Road")
TYPE_CODE = r"[A-Za-z0-9]{2,8}"
TYPE = TYPE_CODE + r"(?:[- ][A-Za-z0-9/&.-]{1,16}){0,5}?"
# the whole line must be the notice the log system writes itself; anything else on it, and nothing is kept
TYPE_CHANGE = re.compile(r"(?:\[Notification\] )?\[CHP\]-Problem changed from (%s) to (%s)(?: by CHP)?(?: \[Shared\])?"
                         % (TYPE, TYPE))
KEPT_FLAGS = ("blocking", "lanes_open", "ambulance", "sigalert")     # per incident: when each was first written


def incidents_path():
    return path("incidents.jsonl")


def details_path():
    return path("incident_details.jsonl")


def closes_path():
    return path("incident_closes.jsonl")


def open_path():
    return path("incidents_open.json")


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


def _lanes(text):
    """How many lanes a line names as blocked ('BLKG LN 1 AND 2' -> 2, '#1-3 BLOCKED' -> 3), or None."""
    m = LANES.search(text)
    if not m:
        return None
    nums = [int(x) for x in re.findall(r"[1-8]", m.group(1))]
    if len(nums) == 2 and re.search(r"-|THRU", m.group(1)):
        return abs(nums[1] - nums[0]) + 1
    return len(set(nums))


def detail_row(number, text, seen, types=()):
    """One dispatcher line ('Dec 31 2026  1:29PM [3] BLKG LN 1') -> a row without its text: incident, time,
    line number, the codes found, lanes blocked, a new incident type. None when the line has none of these.
    types: the incident types the feed itself shows as titles. A change of type is kept word for word only
    when it is one of them; otherwise only its code (the first 2 to 8 letters or digits) is kept, so nothing a
    person typed can get into the file this way."""
    m = DETAIL_LINE.match(text.strip())
    if not m or not _logged(m.group(1)):
        return None
    body = " ".join(m.group(3).split())
    change = TYPE_CHANGE.fullmatch(body)
    if change:
        known = lambda s: s if s in types else re.match(TYPE_CODE, s).group(0)
        return {"id": number, "time": _logged(m.group(1)), "line": int(m.group(2)), "seen": seen,
                "type_from": known(change.group(1)), "type_to": known(change.group(2))}
    if "Problem changed" in body:                         # a notice that does not read as one: nothing of it
        return None
    body = body.upper()
    flags = [name for name, rx in DETAIL_FLAGS if rx.search(body)]
    if not flags:
        return None
    row = {"id": number, "time": _logged(m.group(1)), "line": int(m.group(2)), "seen": seen, "flags": flags}
    if "blocking" in flags and "all_lanes" not in flags and _lanes(body):
        row["lanes"] = _lanes(body)
    return row


def parse_details(kml, seen=None, types=()):
    """The dispatcher's lines of the incident feed -> rows of codes (see detail_row); no text is returned.
    types: incident types known from earlier, beside the titles of this feed."""
    seen = seen or fmt(now_pacific())
    marks = [html.unescape(pm) for pm in re.findall(r"<Placemark>.*?</Placemark>", kml, re.S)]
    types = set(types) | {" ".join(k.split()) for t in marks for k in re.findall(r'iw-title">(.*?)</h2>', t, re.S)}
    out = []
    for t in marks:
        num = re.search(r"CHP Incident (\w+)", t)
        texts = re.findall(r'iw-text">(.*?)</p>', t, re.S)
        if not num or len(texts) < 2:
            continue
        for line in re.split(r"<br\s*/?>", texts[1]):
            row = detail_row(num.group(1), line, seen, types)
            if row:
                out.append(row)
    return out


def flags_of(rows, out=None):
    """Rows of coded lines (detail_row) -> {incident: {code: {"time": the minute the dispatcher wrote the first
    line with it, "seen": the fetch that first held that line}}} for blocking, lanes_open, ambulance and
    sigalert, and "lanes": the same with "n", the number of lanes blocked in the first line that states one, and
    "max", the largest stated. out: a result of earlier rows to add to (a line read again keeps its first
    `seen`)."""
    out = {} if out is None else out
    for r in rows:
        names = [k for k in KEPT_FLAGS if k in r.get("flags", ())] + (["lanes"] if r.get("lanes") else [])
        if not names:
            continue
        f = out.setdefault(r["id"], {})
        for k in names:
            old = f.get(k)
            if old is None or (r["time"], r["seen"]) < (old["time"], old["seen"]):
                f[k] = {"time": r["time"], "seen": r["seen"]}
                if k == "lanes":
                    f[k].update(n=r["lanes"], max=max(r["lanes"], old["max"] if old else 0))
            elif k == "lanes":
                old["max"] = max(old["max"], r["lanes"])
    return out


def log_state(closes=()):
    """What is known of the log entries themselves, for the fused list: {"fetched": the last good fetch of the
    feed, "open": {incident: its row of data/incidents_open.json}, "closed": {incident: its newest row among
    `closes` (rows of data/incident_closes.jsonl)}}; None before the first good fetch."""
    st = read_json(open_path(), None)
    if not st:
        return None
    return {"fetched": st["fetched"], "open": st["open"], "closed": {r["id"]: r for r in closes}}


class Incidents:
    """Appends each incident once, each coded line of its log once, and a row when it leaves the feed."""

    def __init__(self):
        self.seen, self.types = set(), set()              # types: the titles the feed has shown
        for r in iter_jsonl(incidents_path()):            # streamed: only the numbers and the types are kept
            self.seen.add(r["id"])
            self.types.add(r["type"])
        recent = fmt(now_pacific() - dt.timedelta(days=2))
        self.lines = {(r["id"], r["line"]) for r in iter_jsonl(details_path()) if r.get("seen", "") >= recent}
        # the entries in the feed at the last good fetch: {incident: logged, type, last_seen, flags}
        self.open = (read_json(open_path(), None) or {}).get("open", {})

    def add(self, rows):
        new = [r for r in rows if r["id"] not in self.seen and r["logged"]]
        if new:
            append_jsonl(incidents_path(), new)
            self.seen |= {r["id"] for r in new}
            self.types |= {r["type"] for r in new}
        return len(new)

    def add_details(self, rows):
        """Rows of parse_details for incidents that are kept; a line already written is not written again."""
        new = [r for r in rows if r["id"] in self.seen and (r["id"], r["line"]) not in self.lines]
        if new:
            append_jsonl(details_path(), new)
        # only the incidents still in the feed are remembered: one that leaves the feed and comes back would be
        # written again, and a reader drops the repeats by (id, line)
        self.lines = {(r["id"], r["line"]) for r in rows if r["id"] in self.seen}
        return len(new)

    def track(self, rows, details, now):
        """One good fetch of the feed: write a row for every incident that was in the feed at the last good
        fetch and is not in this one, and remember the ones in this one with their type now and their codes.
        rows, details: parse_incidents and parse_details of the whole feed; now: the time of this fetch.
        Returns the number of rows written."""
        flags = flags_of(details, {i: o["flags"] for i, o in self.open.items() if o.get("flags")})
        here = {r["id"]: r for r in rows if r["id"] in self.seen}
        gone = [{"id": i, "logged": o["logged"], "type": o["type"], "last_seen": o["last_seen"], "gone": now,
                 **({"flags": o["flags"]} if o.get("flags") else {})} for i, o in self.open.items() if i not in here]
        if gone:
            append_jsonl(closes_path(), gone)
        self.open = {i: {"logged": r["logged"], "type": r["type"], "last_seen": now,
                         **({"flags": flags[i]} if i in flags else {})} for i, r in here.items()}
        write_json(open_path(), {"fetched": now, "open": self.open})
        return len(gone)

    def fetch(self):
        kml = http_get(FEED_INCIDENTS, timeout=40, tries=2).decode("utf-8", "replace")
        now = fmt(now_pacific())
        rows = parse_incidents(kml, now)
        n = self.add(rows)
        details = parse_details(kml, now, types=self.types)
        self.add_details(details)
        if rows and "</kml>" in kml[-200:]:               # an empty or cut feed says nothing about what has closed
            self.track(rows, details, now)
        return n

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
def prune(keep_days=None, outcome_days=None):
    """Delete what is older than its retention (defaults: config.json, see common.retention). keep_days: the
    sensor files, the scores and the recurrence tables. outcome_days (never shorter than keep_days): the day
    arrays of speed, flow, occupancy and % observed and the usual profiles, which the delay after a logged
    collision is computed from, and the day files of the sign travel times. Alarms, incidents and the triage
    rows are small and are kept."""
    keep = retention()
    keep_days = keep["raw_days"] if keep_days is None else keep_days
    outcome_days = max(keep_days, keep["outcome_days"] if outcome_days is None else outcome_days)
    day = lambda n: (now_pacific() - dt.timedelta(days=n)).strftime("%Y%m%d")
    raw, outcome = day(keep_days), day(outcome_days)
    n = 0
    for p in glob.glob(os.path.join(live_dir(), "D*_*.gz")):
        if os.path.basename(p)[4:12] < raw:
            os.remove(p)
            n += 1
    for p in (glob.glob(os.path.join(state_dir(), "*_????????.npy")) + glob.glob(path("profile", "usual_*.npz")) +
              glob.glob(path("profile", "recur_????????.npy*"))):
        kind, stamp = os.path.basename(p).rsplit("_", 1)
        if stamp[:8] < (outcome if kind in OUTCOME_KINDS + ("usual",) else raw):
            os.remove(p)
            n += 1
    for p in glob.glob(path("sign_times", "????????.jsonl")):
        if os.path.basename(p)[:8] < outcome:
            os.remove(p)
            n += 1
    return n


def round_once(incidents, keep_days=None, outcome_days=None):
    """One collection round. Returns a small report."""
    new, bad = fetch_sensors()
    try:
        inc = incidents.fetch()
    except OSError:
        inc, bad = 0, bad + 1
    return {"sensor_files": new, "incidents": inc, "errors": bad, "pruned": prune(keep_days, outcome_days)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--keep-days", type=int, help="days of sensor files and scores kept (default: config.json, 14)")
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
