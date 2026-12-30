"""Writes demo.html from table.json and results.json. Stills are referenced from blind/ (local, private)."""
import html, json, os, re
import common as C

H = C.HERE
rows = {r["sheet"]: r for r in json.load(open(H + "/table.json", encoding="utf-8"))}
res = json.load(open(H + "/results.json", encoding="utf-8"))
PICK = ["s011", "s012", "s067", "s165", "s167", "s138", "s235", "s072", "s092", "s209", "s052", "s201"]   # chosen after unblinding, see results.md
E = html.escape
LEVEL = {"confirmed": "strictest level", "month": "level: 1 false alarm per station per month", "week": "level: 1 per station per week", "day": "level: 1 per station per day"}
CALL = {"incident": "Incident visible", "congestion": "Congestion only", "normal": "Normal traffic", "cannot": "Cannot tell"}
YN = {"y": "yes", "n": "no", "?": "cannot say"}
PLAIN = {"Trfc Collision-1141 Enrt": "Traffic collision, ambulance on the way", "Trfc Collision-No Inj": "Traffic collision, no injury",
         "Trfc Collision-Unkn Inj": "Traffic collision, injury not known", "Traffic Hazard": "Traffic hazard", "Roadway Flooding": "Roadway flooding"}
def kind_of(t):
    t = re.sub(r"^\S+?-", "", t); return PLAIN.get(t, t)


def verdict(r):
    c, l = r["call"], r["label"]
    if c == "cannot": return "blind", "Camera could not judge"
    if c == "incident": return ("win", "Camera saw the scene, patrol logged a collision") if l == "collision" else ("warn", "Camera saw a scene, patrol logged no collision")
    if c == "congestion":
        if l == "collision": return "part", "Camera saw a queue, patrol logged a collision"
        if l == "other incident": return "part", "Camera saw a queue, patrol logged another incident"
        return "warn", "Camera saw a queue, patrol logged nothing"
    if l == "collision": return "miss", "Camera saw normal traffic, patrol logged a collision"
    if l == "other incident": return "miss", "Camera saw normal traffic, patrol logged another incident"
    return "quiet", "Camera saw normal traffic, patrol logged nothing"


def still_time(p): return C.clock(int(re.search(r"(\d+)\.jpg$", p).group(1)))[11:]


def card(r):
    e, j = r["event"], r["judgment"]; kind, text = verdict(r)
    now, usual = e["speed_mph"], e["usual_speed_mph"]
    bar = lambda v, cls: '<div class="bar %s" style="width:%d%%"><span>%s mph</span></div>' % (cls, min(100, round(v / 80 * 100)), ("%.0f" % v))
    speed = '<div class="lab">now</div>' + bar(now, "now")
    speed += ('<div class="lab">usual at this hour</div>' + bar(usual, "usual")) if usual is not None else '<div class="lab muted">usual speed not stored for this alarm</div>'
    stills = ""
    for slot, cap in (("ref", "reference"), ("t0", "at the alarm"), ("a1", "about 5 min later"), ("a2", "about 10 min later")):
        stills += '<figure class="%s"><img src="blind/%s" alt="camera still, %s" width="320" height="260"><figcaption><b>%s</b> %s</figcaption></figure>' % (
            "ref" if slot == "ref" else "", r["blind"][slot], cap, still_time(r["stills"][slot]), cap)
    qs = " · ".join("%s: %s" % (n, YN[j[k]]) for n, k in (("queue", "queue"), ("stopped vehicle", "stopped"), ("emergency vehicle", "emergency"), ("debris or people", "debris"), ("worse than reference", "change")))
    inc = r["incident"]
    if inc:
        d = round((inc["t"] - r["t0"]) / 60)
        when = "%d min before the alarm" % -d if d < 0 else ("%d min after the alarm" % d if d > 0 else "at the alarm time")
        patrol = "<b>%s</b><br>logged %s, %s<br>%.1f km from the camera%s" % (E(kind_of(inc["type"])), inc["logged"][11:], when, r["incident_camera_km"], ", on %s" % E(inc["place"]) if inc.get("place") else "")
    else:
        other = r.get("incident_any_route")
        patrol = "<b>Nothing</b> on this route within 3 km, from 30 min before to 60 min after the alarm."
        if other: patrol += "<br><span class='muted'>On another road within 3 km: %s, logged %s.</span>" % (E(kind_of(other["type"])), other["logged"][11:])
        if not r["settled"]: patrol += "<br><span class='muted'>The 60 minutes were not over when the log was read.</span>"
    return """
<article class="card %s">
  <header><time>%s</time><h2>Route %s %s <small>%s</small></h2><span class="chip">%s</span></header>
  <div class="grid">
    <section class="sensor"><h3>1 · Sensor alarm</h3><p class="lvl">%s</p>%s<p class="muted">station %s, %d station%s in the event</p></section>
    <section class="cam"><h3>2 · Camera <small>%s, %.1f km from the station</small></h3><div class="strip">%s</div></section>
    <section class="check"><h3>3 · Camera check</h3><p class="call">%s</p><p>%s</p><p class="muted">%s</p></section>
    <section class="patrol"><h3>4 · Highway patrol log</h3><p>%s</p></section>
  </div>
</article>""" % (kind, r["time"][11:], e["route"], e["direction"], E(e.get("name") or ""), text, LEVEL[e["level"]], speed, e["station"], len(e["stations"]), "" if len(e["stations"]) == 1 else "s",
                 E(r["camera_name"]), r["camera_km"], stills, CALL[r["call"]], E(j["note"][0].upper() + j["note"][1:]) + ".", qs, patrol)


A = res["A all"]; r1 = A["incident visible"]; r2 = A["incident visible or congestion"]; base = A["no camera"]
pc = lambda s: "%.0f%%" % (100 * s["share"]) if s["share"] is not None else "n/a"
ci = lambda s: "%.0f to %.0f%%" % (100 * s["ci95"][0], 100 * s["ci95"][1])
nb = res["B"]; night_cannot = nb["night data2_collision"]["cannot tell"]["k"] + nb["night data2_calm_twin"]["cannot tell"]["k"]
cards = "".join(card(rows[s]) for s in sorted(PICK, key=lambda s: (rows[s]["time"], s)))
page = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sensor alarm, then a look at the camera: 12 real cases</title>
<style>
:root{--ink:#17212b;--mute:#5d6b78;--line:#dfe4e8;--bg:#f4f5f3;--card:#fff;--win:#1f7a4d;--part:#1c6f86;--warn:#a8650a;--miss:#b3372f;--quiet:#66727d;--blind:#3d4650}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Segoe UI",system-ui,-apple-system,Arial,sans-serif}
.top{background:#17212b;color:#eef1f3;padding:34px 24px 28px}.wrap{max-width:1180px;margin:0 auto}
.top h1{font-size:28px;line-height:1.2;margin:0 0 8px;font-weight:650;letter-spacing:-.01em}.top p{margin:0;max-width:820px;color:#c2cbd3}
.private{display:inline-block;margin-bottom:14px;padding:3px 10px;border:1px solid #6f7d89;border-radius:99px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#d5dce2}
.nums{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:26px}
.num{background:#222e3a;border-radius:10px;padding:14px 16px}.num b{display:block;font-size:30px;line-height:1.1;font-weight:650;color:#fff}.num span{display:block;font-size:13px;color:#b5c0ca;margin-top:6px}
.num.bad b{color:#ffb4a8}.top p.verdict{margin-top:18px;padding:14px 16px;border-left:4px solid #ffb4a8;background:#222e3a;border-radius:0 10px 10px 0;color:#eef1f3;max-width:none}
main{padding:26px 24px 60px}.legend{display:flex;flex-wrap:wrap;gap:8px 18px;margin:0 0 22px;color:var(--mute);font-size:13px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:baseline}
.card{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--quiet);border-radius:10px;margin:0 0 22px;overflow:hidden}
.card header{display:flex;align-items:baseline;gap:14px;padding:14px 18px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.card time{font:650 22px/1 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}.card h2{font-size:17px;margin:0;font-weight:650;flex:1}
.card h2 small,.card h3 small{font-weight:400;color:var(--mute);font-size:13px;margin-left:6px}
.chip{font-size:13px;font-weight:600;color:#fff;background:var(--quiet);padding:4px 11px;border-radius:99px}
.grid{display:grid;grid-template-columns:210px 1fr 340px;grid-template-areas:"sensor cam cam" "check check patrol"}
.grid section{padding:14px 18px}.sensor{grid-area:sensor;border-right:1px solid var(--line)}.cam{grid-area:cam}
.check{grid-area:check;border-top:1px solid var(--line);border-right:1px solid var(--line)}.patrol{grid-area:patrol;border-top:1px solid var(--line)}
h3{font-size:12px;letter-spacing:.07em;text-transform:uppercase;color:var(--mute);margin:0 0 10px;font-weight:650}h3 small{text-transform:none;letter-spacing:0}
p{margin:0 0 6px}.muted{color:var(--mute);font-size:13px}.lvl{font-size:13px;color:var(--mute)}.lab{font-size:12px;color:var(--mute);margin-top:6px}
.bar{height:22px;border-radius:4px;background:#c9d1d8;position:relative;min-width:64px}.bar span{position:absolute;left:8px;top:1px;font-size:13px;font-weight:650}
.bar.now{background:#17212b;color:#fff}.bar.usual{background:#cfd6dc}
.strip{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}figure{margin:0}figure img{display:block;width:100%%;height:auto;border-radius:5px;background:#000}
figure.ref img{opacity:.92;outline:2px dashed #aab3bb;outline-offset:1px}figcaption{font-size:12px;color:var(--mute);margin-top:4px}figcaption b{color:var(--ink);font-variant-numeric:tabular-nums}
.call{font-size:18px;font-weight:650;margin-bottom:4px}
.win{border-left-color:var(--win)}.win .chip{background:var(--win)}.part{border-left-color:var(--part)}.part .chip{background:var(--part)}
.warn{border-left-color:var(--warn)}.warn .chip{background:var(--warn)}.miss{border-left-color:var(--miss)}.miss .chip{background:var(--miss)}
.blind{border-left-color:var(--blind)}.blind .chip{background:var(--blind)}
footer{max-width:1180px;margin:0 auto;padding:0 24px 50px;color:var(--mute);font-size:13px}footer h4{color:var(--ink);font-size:14px;margin:18px 0 6px}footer li{margin-bottom:4px}
@media(max-width:900px){.nums{grid-template-columns:repeat(2,1fr)}.grid{display:block}.grid section{border-right:0;border-top:1px solid var(--line)}.strip{grid-template-columns:repeat(2,1fr)}}
</style></head><body>
<div class="top"><div class="wrap">
<span class="private">Private · stills stay on this machine</span>
<h1>Sensor alarm, then a look at the nearest camera</h1>
<p>Blind test on every alarm event of 30 December 2026, 09:35 to 13:05 Pacific, that had a monitored Caltrans camera on the same route within 2 km: %d events, %d cameras, all in daylight, most of them in rain. Truth is the highway patrol log (same route, within 3 km, from 30 minutes before to 60 after).</p>
<div class="nums">
<div class="num"><b>%s</b><span>of the %d alarms had a logged collision (%d). Any incident: %s. This is the alarm alone.</span></div>
<div class="num bad"><b>%s</b><span>precision of "alarm AND camera shows incident or congestion": %d of %d kept alarms had a collision (95%% interval %s). Any incident: %s.</span></div>
<div class="num"><b>%d of %d</b><span>alarms where the camera showed the incident scene itself. That one was a logged collision. One case is not a rate.</span></div>
<div class="num"><b>%s · %d of 40</b><span>camera could not judge: %d of %d alarms by day (camera pointed at trees or a bush); %d of 40 separate night cases (dark, glare, drops on the lens).</span></div>
</div>
<p class="verdict"><b>90%% precision is not reached.</b> The camera rule that keeps a useful number of alarms (%d of %d) has %s precision for collisions, against %s for the alarm alone: the intervals overlap, so no gain is shown. The camera saw normal traffic at %d of the %d alarms that did have a logged collision. What the camera did do: it never called "incident visible" on a case without a logged collision (0 of 200 cases in the whole test), and it did so on 4 of 67 cases with one.</p>
</div></div>
<main><div class="wrap">
<div class="legend"><span><i style="background:var(--win)"></i>camera saw the scene, patrol agrees</span><span><i style="background:var(--part)"></i>camera saw a queue, patrol logged something</span><span><i style="background:var(--warn)"></i>camera saw a queue, patrol logged nothing</span><span><i style="background:var(--miss)"></i>patrol logged a collision, camera saw normal traffic</span><span><i style="background:var(--quiet)"></i>both quiet</span><span><i style="background:var(--blind)"></i>camera could not judge</span></div>
%s
</div></main>
<footer>
<h4>How to read this page</h4>
<ul>
<li>The 12 cards are real cases of that morning in time order, chosen after the key was opened to show every kind of outcome. They are not a sample: wins are over-represented. The numbers at the top are from all %d events.</li>
<li>The camera check was done blind by an AI model (Claude) on the four stills only, with fixed questions, before the patrol log was matched. The text under "Camera check" is what was written down at that moment.</li>
<li>"Nothing logged" does not mean nothing happened: a queue with no call to the patrol is counted as a false alarm here.</li>
<li>The logged incident can be up to 3 km from the station and the camera up to 2 km, so the scene is often out of view.</li>
<li>One morning, one day, one judge. No alarm happened at night; the night figure comes from 40 separate cases around logged collisions, not from alarms.</li>
<li>Files: plan.md (protocol, written first), judgments.jsonl with its hash, results.md, results.json. Built %s Pacific.</li>
</ul>
</footer></body></html>
""" % (A["events"], res["A cameras"]["distinct"],
       pc(base["precision collision"]), A["events"], A["collision"], pc(base["precision any incident"]),
       pc(r2["precision collision"]), r2["precision collision"]["k"], r2["kept"], ci(r2["precision collision"]), pc(r2["precision any incident"]),
       r1["kept"], A["events"],
       pc(A["cannot tell"]), night_cannot, A["cannot tell"]["k"], A["events"], night_cannot,
       r2["kept"], A["events"], pc(r2["precision collision"]), pc(base["precision collision"]), A["calls by label"]["collision"].get("normal", 0), A["collision"],
       cards, A["events"], res["computed"])
open(H + "/demo.html", "w", encoding="utf-8", newline="\n").write(page)
print("demo.html written,", len(PICK), "cards,", len(page), "bytes")
