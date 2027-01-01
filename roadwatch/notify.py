"""Alerts to the operator's own channels: one JSON POST per new event. Off unless configured.

Configure in `config.json` beside `run.py` (copy `config.example.json`; the file is not committed):

  {"alerts": {"enabled": true, "format": "generic", "url": "https://example.org/my-hook",
              "page_url": "http://localhost:8787", "tiers": ["fused"], "min_severity": "queue",
              "max_per_hour": 12}}

  tiers          which tiers alert: "fused" (collisions the highway patrol logged, with measured impact) and / or
                 sensor tiers by name ("confirmed", "month", ...) and / or "unexplained" (sensor events of the
                 monthly level or stricter that nothing explained when they came out). Default: fused only.
                 A sensor event classed as road works or recurring congestion is never alerted.
  min_severity   for the fused tier: alert when the measured impact reaches this class or worse
                 ("slowing", "queue" or "blocked"). Default: queue.

  format "generic"   POST {notice, text, event, precision, incident, cameras, page} to `url`
  format "discord"   POST {"content": text} to a Discord webhook `url`
  format "telegram"  POST {"chat_id", "text"} to the bot API; give `telegram_bot_token` and `telegram_chat_id`

Every alert text starts with "research prototype, unverified alarm". An event is alerted once, also across
restarts (`data/alerts.jsonl` remembers it); only sensor events younger than 30 minutes and logged collisions
younger than 2 hours are sent; at most `max_per_hour` alerts leave in any hour, the rest are written down as
dropped and never sent later.
These alerts are for the person who runs this installation. Do not point them at police, fire or civil
defence: that needs their agreement and a validated false-alarm rate first (see the README).

  python run.py --test-alert        send one test message through the configured channel
"""
import datetime as dt

from . import evaluate, explain, fuse
from .cameras import Cameras
from .collect import incidents_path
from .common import (Tail, append_jsonl, config_path, fmt, http_post_json, log, manifest_file, now_pacific, path,
                     read_json, read_jsonl)
from .detect import alarms_path

NOTICE = "research prototype, unverified alarm"
FRESH_MIN = 30
FRESH_FUSED_MIN = 120
DEFAULTS = {"enabled": False, "format": "generic", "url": "", "telegram_bot_token": "", "telegram_chat_id": "",
            "page_url": "http://localhost:8787", "tiers": ["fused"], "min_severity": "queue", "max_per_hour": 12}


def load_config():
    return {**DEFAULTS, **(read_json(config_path(), {}) or {}).get("alerts", {})}


def alerts_path():
    return path("alerts.jsonl")


def precision_of(tier):
    """The tier's measured precision from the live scoreboard, or None when no settled event exists yet."""
    sb = read_json(path("scoreboard.json"), None) or {}
    p = (sb.get("tiers", {}).get(tier) or {}).get("precision")
    if not p or not p.get("events"):
        return None
    return {"settled_events": p["events"], "with_collision": p["with_collision"],
            "with_any_incident": p["with_any_incident"], "share_collision": p["share_collision"],
            "interval_collision": p["interval_collision"], "period": sb.get("period")}


def fused_text(e, page_url):
    """Alert text for a collision the highway patrol logged, with the impact the sensors measure."""
    way = e.get("measured_direction") or e.get("direction") or ""
    lines = [f"[{NOTICE}] Collision in the highway patrol log ({e['type']}), logged {e['time'][11:]} Pacific at "
             f"{e['place'] or 'Route ' + str(e['route'])}. Measured traffic impact on Route {e['route']} {way}: "
             f"{e['severity'].upper()}" + (", traffic has recovered." if e.get("recovered") else ".")]
    if e.get("speed_mph") is not None:
        usual = f" (usual {e['usual_speed_mph']:.0f})" if e.get("usual_speed_mph") is not None else ""
        lines.append(f"Slowest station now {e['speed_mph']:.0f} mph{usual}; lowest since the log "
                     f"{e['lowest_speed_mph']:.0f} mph; {e['queue_stations']} neighbouring station(s) slow over "
                     f"{e['queue_km']} km; slow for {e['slow_minutes']} min so far.")
    a = e.get("alarm")
    if a:
        d = a["minutes_after_log"]
        lines.append(f"The sensor model raised an alarm ({a['strictest_level']}) {abs(d)} min "
                     f"{'after' if d >= 0 else 'before'} the log.")
    else:
        lines.append("The sensor model raised no alarm here.")
    lines.append("The collision comes from the police log, not from roadwatch; the impact is measured, not verified.")
    for c in e.get("cameras") or []:
        lines.append(f"Camera (Image: Caltrans): {c['url']}")
    lines.append(f"Map: https://www.openstreetmap.org/?mlat={e['lat']}&mlon={e['lon']}#map=15/{e['lat']}/{e['lon']}")
    lines.append(f"Page: {page_url}")
    return "\n".join(lines)


def class_text(e):
    """One line that says how the event is explained (explain.py), or '' when it was not looked at yet."""
    k = e.get("class_at_alarm")
    if not k:
        return ""
    c, s, w, r = e.get("cause"), e.get("sign"), e.get("works"), e.get("recurring")
    if c and k in ("collision logged", "queue of an incident downstream", "other incident logged"):
        where = (f"{c['km']} km away" if c["rule"] == "near" else
                 f"{abs(c['km'])} km {'downstream' if c['km'] >= 0 else 'upstream'} of the queue head")
        return f"Class: {k}: {c['type']}, logged {c['logged'][11:]}, {where}."
    if s and k == "other incident logged":
        return f"Class: {k}: message sign {s['km_upstream']} km upstream shows \"{s['message']}\"."
    if w and k == "road works":
        return f"Class: {k}: {w['work']}, {w['type']} closure in place since {w['in_place'][11:]}."
    if r and k == "recurring congestion":
        return f"Class: {k}: this slow at this time on {r['slow_days']} of the last {r['days']} days of the same type."
    return ("Class: UNEXPLAINED: no logged incident within reach, no road works, no message sign, "
            "not recurring congestion. Nothing was logged nearby when the alarm came out; that is not a sign of "
            "an event nobody has reported.")


def text_of(e, precision, page_url):
    if e.get("tier") == "fused":
        return fused_text(e, page_url)
    lines = [f"[{NOTICE}] Unusual slowdown on {e['place']}, {e['time'][11:]} Pacific, tier {e['level']}."]
    if class_text(e):
        lines.append(class_text(e))
    if e.get("speed_mph") is not None:
        usual = f", usual {e['usual_speed_mph']:.0f} mph" if e.get("usual_speed_mph") is not None else ""
        lines.append(f"Speed {e['speed_mph']:.0f} mph{usual}; {len(e['stations'])} station(s).")
    if precision:
        lines.append(f"Measured here so far: {precision['with_collision']} of {precision['settled_events']} earlier "
                     f"{e['level']} events had a collision in the highway patrol log nearby.")
    else:
        lines.append(f"The precision of the {e['level']} tier is not measured yet.")
    i = e.get("incident")
    if i:
        lines.append(f"Nearest logged incident: {i['type']}, logged {i['logged'][11:]}, {i['km']} km away"
                     + ("" if i["same_route"] else ", other road") + ".")
    else:
        lines.append("No incident logged within 3 km and 90 minutes so far.")
    for c in e.get("cameras") or []:
        lines.append(f"Camera (Image: Caltrans): {c['url']}")
    if e.get("lat") is not None:
        lines.append(f"Map: https://www.openstreetmap.org/?mlat={e['lat']}&mlon={e['lon']}#map=15/{e['lat']}/{e['lon']}")
    lines.append(f"Page: {page_url}")
    return "\n".join(lines)


def request_of(e, cfg, precision):
    """(url, JSON body) of the alert for an event in the configured format."""
    text = text_of(e, precision, cfg["page_url"])
    if cfg["format"] == "discord":
        return cfg["url"], {"content": text[:1900]}
    if cfg["format"] == "telegram":
        url = cfg["url"] or f"https://api.telegram.org/bot{cfg['telegram_bot_token']}/sendMessage"
        return url, {"chat_id": cfg["telegram_chat_id"], "text": text, "disable_web_page_preview": True}
    if e.get("tier") == "fused":
        event = {k: v for k, v in e.items() if k != "cameras"}
    else:
        event = {"tier": e["level"], **{k: e.get(k) for k in (
            "id", "time", "first_time", "level", "route", "direction", "district", "place", "lat", "lon",
            "speed_mph", "usual_speed_mph", "stations", "score", "class_at_alarm", "cause", "sign", "works",
            "recurring", "head", "tail", "queue_km", "unexplained_strong")}}
    return cfg["url"], {"notice": NOTICE, "text": text, "event": event,
                        "precision": precision, "incident": e.get("incident"),
                        "cameras": [c["url"] for c in e.get("cameras") or []], "page": cfg["page_url"]}


class Notifier:
    """Sends each new event of the configured tiers once."""

    def __init__(self):
        self.cfg = load_config()
        self.tiers = [t["name"] for t in read_json(manifest_file())["tiers"]]
        self.alarms, self.incidents = Tail(alarms_path, "alarm_time", hours=3), Tail(incidents_path, "logged", hours=5)
        self.cameras = Cameras()
        self.log = read_jsonl(alerts_path())
        self.done = {r["event"] for r in self.log}

    def _note(self, e, status):
        row = {"event": _key(e), "time": e["time"], "level": e.get("level") or e["tier"], "status": status,
               "at": fmt(now_pacific())}
        append_jsonl(alerts_path(), [row])
        self.log.append(row)
        self.done.add(row["event"])

    def cycle(self):
        """Send what is new. Returns {"sent", "dropped", "failed"}; all zero when alerts are off."""
        out = {"sent": 0, "dropped": 0, "failed": 0}
        cfg = self.cfg
        if not cfg["enabled"] or not (cfg["url"] or cfg["telegram_bot_token"]):
            return out
        now = now_pacific()
        incidents = self.incidents.get()
        for r in incidents:
            if "_t" not in r:
                r["_t"] = evaluate.minutes(r["logged"])
        since = fmt(now - dt.timedelta(minutes=FRESH_MIN))
        events = []
        if "fused" in cfg["tiers"]:                       # logged collisions whose impact reached the class asked for
            worst = fuse.RANK.get(cfg["min_severity"], fuse.RANK["queue"])
            fresh = fmt(now - dt.timedelta(minutes=FRESH_FUSED_MIN))
            found = [e for e in (read_json(fuse.fused_path(), None) or {}).get("events", [])
                     if e["severity_rank"] <= worst and e["time"] >= fresh]
            # under the rate limit the worst class goes first, then the newest; the file is in another order
            # (by delay now, for the page)
            found.sort(key=lambda e: e["time"], reverse=True)
            events += sorted(found, key=lambda e: e["severity_rank"])
        if set(cfg["tiers"]) - {"fused"}:
            explained = [e for e in (read_json(explain.events_path(), None) or {}).get("events", []) if e["time"] >= since]
            # without an explanation file (first cycle) the plain events are used; their class is not known yet
            for e in explained or evaluate.current_events(self.alarms.get(), incidents, self.tiers, since, self.cameras):
                wanted = e["level"] in cfg["tiers"] or ("unexplained" in cfg["tiers"] and e.get("unexplained_strong"))
                if wanted and e.get("class_at_alarm") not in explain.NOT_ALERTED:
                    events.append(e)
        hour_ago = fmt(now - dt.timedelta(hours=1))
        for e in events:
            if _key(e) in self.done:
                continue
            if sum(r["status"] == "sent" and r["at"] >= hour_ago for r in self.log) >= cfg["max_per_hour"]:
                self._note(e, "dropped (rate limit)")
                out["dropped"] += 1
                continue
            try:
                http_post_json(*request_of(e, cfg, None if e.get("tier") == "fused" else precision_of(e["level"])))
            except (OSError, ValueError) as err:          # not written down: tried again while the event is fresh
                log(f"alert for {_key(e)} failed: {err}")
                out["failed"] += 1
                continue
            self._note(e, "sent")
            out["sent"] += 1
        return out


def _key(e):
    """What `data/alerts.jsonl` remembers an event by."""
    return ("fused:" if e.get("tier") == "fused" else "") + e["id"]


def test_alert():
    """Send one clearly marked test message through the configured channel (even when `enabled` is false).
    Without a configured address the message is only printed."""
    cfg = load_config()
    now = fmt(now_pacific())
    e = {"id": "TEST", "time": now, "first_time": now, "level": "confirmed", "route": 0, "direction": "N",
         "district": 0, "place": "TEST MESSAGE, no real event (Route 0 N, nowhere)", "lat": None, "lon": None,
         "speed_mph": 20.0, "usual_speed_mph": 60.0, "stations": [0], "score": 0.0, "incident": None, "cameras": []}
    url, body = request_of(e, cfg, precision_of("confirmed"))
    if not (cfg["url"] or cfg["telegram_bot_token"]):
        print(f"alerts are not configured ({config_path()} has no alerts.url); this would be sent:\n")
        print(body.get("text") or body.get("content"))
        return False
    status = http_post_json(url, body)
    print(f"test alert sent in format '{cfg['format']}': HTTP {status}")
    return True
