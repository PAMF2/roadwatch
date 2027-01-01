/* Roadwatch page logic. Plain JavaScript; reads the JSON endpoints of roadwatch/server.py every 60 seconds. */
(function () {
  "use strict";
  var REFRESH_MS = 60000, MINUTES = 60;
  var FUSED_MINUTES = 180;         // a logged collision keeps its rank for 3 hours: the list asks for all of them
  var COLORS = { confirmed: "#b42318", month: "#d96b0b", week: "#c9a008", day: "#7c8aa0" };
  var RADIUS = { confirmed: 10, month: 8, week: 7, day: 5 };
  var NAMES = { confirmed: "Confirmed", month: "Monthly level", week: "Weekly level", day: "Daily level" };
  var NOTICE = "Research prototype, unverified alarm";
  var SEV = { "blocked": ["sev-blocked", "Blocked", "#5b21b6"], "queue": ["sev-queue", "Queue", "#8b5cf6"],
              "slowing": ["sev-slowing", "Slowing", "#c4b5fd"], "no measurable effect": ["sev-none", "No measurable effect", "#fff"],
              "no working sensor": ["sev-unknown", "No working sensor", "#fff"], "waiting for data": ["sev-unknown", "Waiting for sensor data", "#fff"] };
  var CLS = { "collision logged": "c-collision", "queue of an incident downstream": "c-queue", "other incident logged": "c-other",
              "road works": "c-works", "recurring congestion": "c-recurring", "unexplained": "c-unexplained" };
  var state = { levels: { fused: true, confirmed: true, unexplained: true, month: true, week: false, day: false }, more: false, district: "",
                model: null, data: null, markers: {}, listKey: "", fusedKey: "", known: null, audio: null };

  var CALIFORNIA = [[32.5, -124.4], [42.0, -114.2]];
  var map = L.map("map", { zoomControl: true }).fitBounds(CALIFORNIA);
  map.createPane("lines").style.zIndex = 620;            // above the incident markers (600)
  map.createPane("alarms").style.zIndex = 630;
  var drawLines = L.svg({ pane: "lines" }), drawAlarms = L.svg({ pane: "alarms" });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  var layerInc = L.layerGroup().addTo(map), layerLines = L.layerGroup().addTo(map), layerEv = L.layerGroup().addTo(map);
  var layerFused = L.layerGroup().addTo(map);

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function hm(t) { return t ? t.slice(11, 16) : ""; }
  function num(x, d) { return x == null ? "?" : Number(x).toFixed(d == null ? 0 : d); }
  function pct(x) { return x == null ? "?" : (100 * x).toFixed(1) + "%"; }
  function ival(i) { return i ? " (" + (100 * i[0]).toFixed(0) + " to " + (100 * i[1]).toFixed(0) + "%)" : ""; }
  function minutesBetween(a, b) { return Math.round((Date.parse(b.replace(" ", "T")) - Date.parse(a.replace(" ", "T"))) / 60000); }
  function getJSON(u) { return fetch(u, { cache: "no-store" }).then(function (r) { return r.json(); }); }

  function activeLevels() {
    var out = {};
    if (state.levels.fused) out.fused = true;
    if (state.levels.confirmed) out.confirmed = true;
    if (state.levels.unexplained) out.unexplained = true;
    if (state.more) ["month", "week", "day"].forEach(function (l) { if (state.levels[l]) out[l] = true; });
    return out;
  }
  function inDistrict(lat, lon) {
    if (!state.district || !state.model) return true;
    var b = state.model.districts[state.district].box, m = 0.15;
    return lat >= b[0][0] - m && lat <= b[1][0] + m && lon >= b[0][1] - m && lon <= b[1][1] + m;
  }

  function incidentText(e) {
    var i = e.incident;
    if (!i) return '<span class="l3">No incident logged within 3 km and 90 minutes (so far)</span>';
    var d = i.minutes_after_event, when = d === 0 ? "at the same minute" :
      Math.abs(d) + " min " + (d > 0 ? "after" : "before") + " the alarm";
    return '<span class="l3' + (e.match ? " hit" : "") + '">' + (e.match ? "Matches: " : "Nearby: ") +
      esc(i.type) + ", logged " + hm(i.logged) + " (" + when + "), " + num(i.km, 1) + " km away" +
      (i.same_route ? "" : ", other road") + "</span>";
  }
  /* How the event is explained (roadwatch/explain.py): its class, the cause and the rule that found it. */
  function whyText(e) {
    if (!e["class"]) return incidentText(e);
    var k = e["class"], c = e.cause, s = e.sign, w = e.works, r = e.recurring, t = "";
    if (c && (k === "collision logged" || k === "queue of an incident downstream" || k === "other incident logged")) {
      var d = c.minutes_after_event;
      t = esc(c.type) + ", logged " + hm(c.logged) + " (" + (d === 0 ? "at the same minute" : Math.abs(d) + " min " +
        (d > 0 ? "after" : "before") + " the alarm") + "), " + (c.rule === "near" ? num(c.km, 1) + " km away · near rule"
        : num(Math.abs(c.km), 1) + " km " + (c.km >= 0 ? "downstream" : "upstream") + " of the queue head · head rule");
    } else if (s && k === "other incident logged") {
      t = "message sign " + num(s.km_upstream, 1) + " km upstream shows “" + esc(s.message) + "” · sign rule";
    } else if (k === "road works" && w) {
      t = esc(w.work) + ", " + esc(w.type).toLowerCase() + " closure in place since " + hm(w.in_place);
    } else if (k === "recurring congestion" && r) {
      t = "this slow at this time on " + r.slow_days + " of the last " + r.days + " days of the same type";
    } else {
      t = "no logged incident within reach, no road works, no sign text, not recurring";
    }
    var out = '<span class="l3 why"><span class="cls ' + CLS[k] + '">' + esc(k) + "</span>" + t + "</span>";
    if (e.queue_stations > 1) out += '<span class="l3 follow">Queue: ' + e.queue_stations + " slow stations over " + num(e.queue_km, 1) +
      " km, head at " + esc(e.head ? e.head.name : "?") + "</span>";
    if (s && !(k === "other incident logged" && !c)) out += '<span class="l3 follow">Message sign ' + num(s.km_upstream, 1) +
      " km upstream: “" + esc(s.message) + "”</span>";
    var f = e.follow;
    if (f) {
      var il = f.incident_later;
      out += '<span class="l3 follow"><b>Nothing logged nearby when the alarm came out.</b> ' + (il ? esc(il.type) + " logged " +
        il.minutes_after_event + " min later, " + (f.at_place ? "at this place (within 800 m, same direction)"
          : il.rule === "near" ? num(il.km, 1) + " km away" : num(Math.abs(il.km), 1) + " km from the queue head")
        : f.recovered_after_min != null ? "Nothing logged; traffic recovered after " + f.recovered_after_min + " min"
        : f.settled ? "Nothing logged in 90 minutes; still slow" : "Being followed for 90 minutes") + ".</span>";
    }
    return out;
  }
  function isShown(e, act) { return act[e.level] || (act.unexplained && e.unexplained_strong); }

  /* Camera stills: the browser loads them straight from Caltrans, as published. The query only defeats the
     browser cache (a new value every 2 minutes). Nothing is stored, cropped, enlarged or analysed. */
  function stillUrl(c) { return c.url + (c.url.indexOf("?") < 0 ? "?" : "&") + "t=" + Math.floor(Date.now() / 120000); }
  function camAttrs(c) {
    return ' data-cam-url="' + esc(c.url) + '" data-cam-name="' + esc(c.name) + '" data-cam-km="' + esc(c.km) +
      '" data-cam-min="' + esc(c.update_min || "") + '"';
  }
  function cameraHtml(e) {
    if (e.cameras == null) return "";
    if (!e.cameras.length) return '<div class="l2 nocam">No camera within 2 km</div>';
    var c = e.cameras[0], more = e.cameras.slice(1).map(function (x, k) {
      return '<a href="#" class="camlink"' + camAttrs(x) + ">camera " + (k + 2) + " (" + num(x.km, 1) + " km)</a>";
    }).join(" · ");
    return '<figure class="cam"><img class="thumb" loading="lazy" referrerpolicy="no-referrer" src="' + esc(stillUrl(c)) +
      '" alt="Caltrans camera still: ' + esc(c.name) + '"' + camAttrs(c) + "><figcaption>" + esc(c.name) + " · " +
      num(c.km, 1) + " km away · Image: Caltrans" + (more ? "<br>" + more : "") + "</figcaption></figure>";
  }
  function openStill(el) {
    var url = el.getAttribute("data-cam-url"), min = el.getAttribute("data-cam-min");
    $("lightbox-img").src = stillUrl({ url: url });
    $("lightbox-img").alt = "Caltrans camera still: " + el.getAttribute("data-cam-name");
    $("lightbox-cap").textContent = el.getAttribute("data-cam-name") + " · " + el.getAttribute("data-cam-km") +
      " km from the alarm · Image: Caltrans, as published" + (min ? ", new about every " + min + " min" : "") +
      ". Click to close.";
    $("lightbox").classList.remove("hidden");
  }
  function beep() {
    try {
      var A = window.AudioContext || window.webkitAudioContext;
      state.audio = state.audio || new A();
      var o = state.audio.createOscillator(), g = state.audio.createGain(), t = state.audio.currentTime;
      o.frequency.value = 880; o.connect(g); g.connect(state.audio.destination);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.2, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.35);
      o.start(t); o.stop(t + 0.4);
    } catch (err) { /* no sound on this browser */ }
  }
  function stored(k, d) { try { var v = localStorage.getItem(k); return v == null ? d : v; } catch (e) { return d; } }
  function alertOn() { return stored("roadwatch.alert", "0") === "1"; }
  function alertWhat() { return stored("roadwatch.alert.what", "fused:queue"); }
  /* New things to tell the operator about, by the choice in the filter panel. The first load only sets the baseline. */
  function announce(events, fused) {
    var what = alertWhat(), ids = {}, fresh = [], order = ["blocked", "queue", "slowing"];
    var m = /fused:(\w+)/.exec(what), worst = m ? order.indexOf(m[1]) : -1;
    if (worst >= 0) fused.forEach(function (e) {
      var r = order.indexOf(e.severity);
      if (r < 0 || r > worst || minutesBetween(e.time, state.data.events.now) > MINUTES) return;   // as before: the last hour
      ids["f" + e.id] = true;
      if (state.known && !state.known["f" + e.id]) fresh.push("Logged collision, " + SEV[e.severity][1].toLowerCase() +
        ": Route " + e.route + " " + (e.measured_direction || e.direction || "") + ", " + (e.place || "") +
        (e.speed_mph == null ? "" : ", " + num(e.speed_mph) + " mph now"));
    });
    var wantC = what.indexOf("confirmed") >= 0, wantU = what.indexOf("unexplained") >= 0;
    if (wantC || wantU) events.forEach(function (e) {
      var k = e.class_at_alarm;
      if (!((wantC && e.level === "confirmed") || (wantU && e.unexplained_strong))) return;
      if (k === "road works" || k === "recurring congestion") return;       // explained away: never announced
      ids["s" + e.id] = true;
      if (state.known && !state.known["s" + e.id]) fresh.push((e.unexplained_strong ? "Sensor alarm, nothing logged nearby yet: " : "Confirmed sensor alarm (" +
        (k || "class not known yet") + "): ") + e.place + ", " + hm(e.time) +
        (e.speed_mph == null ? "" : ", " + num(e.speed_mph) + " mph, usual " + num(e.usual_speed_mph) + " mph"));
    });
    var first = state.known === null || state.knownFor !== what;
    state.known = ids; state.knownFor = what;
    if (first || !fresh.length || !alertOn()) return;
    beep();
    if (window.Notification && Notification.permission === "granted") {
      fresh.slice(0, 3).forEach(function (text) { new Notification(NOTICE, { body: text }); });
    }
  }
  function sevNow(e) { return e.severity_now || e.severity; }     // the class now; e.severity is the worst since the log
  function delayHtml(e) {
    if (e.delay_now_vh === undefined) return "";                   // a list built before the delay was measured
    if (e.delay_now_vh == null) return '<span class="delay none">no delay number: ' + esc(e.delay_status || "no working sensor") + "</span>";
    var perHour = 12 * e.delay_now_vh;
    return '<span class="delay" title="Vehicle-hours lost per hour against the usual speed, on ' + esc(e.stations_used) +
      " measuring stations from half a mile past the collision to 5 miles before it" +
      (e.sharing > 1 ? "; " + (e.sharing - 1) + " other logged collision" + (e.sharing > 2 ? "s lie" : " lies") + " on this stretch and carr" +
        (e.sharing > 2 ? "y" : "ies") + " the same delay (an equal share would be " + num(12 * e.delay_now_split_vh, 1) + " per hour)" : "") +
      (e.direction_inferred ? "; the log names no direction, the slower side is measured" : "") + '"><b>' +
      num(perHour, perHour > 0 && perHour < 10 ? 1 : 0) + "</b> vehicle-hours lost per hour</span>";
  }
  function impactText(e) {
    if (e.severity === "waiting for data") return "The sensor data for this time is not published yet (about 10 minutes behind).";
    if (e.severity === "no working sensor") return "No station within 3 km is measuring: impact unknown.";
    if (e.severity_now && e.severity_now !== e.severity) return impactNumbers(e) + " · worst since the log: " + esc(SEV[e.severity][1].toLowerCase());
    return impactNumbers(e);
  }
  function impactNumbers(e) {
    var t = "<b>" + num(e.speed_mph) + " mph</b> now" + (e.usual_speed_mph == null ? "" : ", usual " + num(e.usual_speed_mph)) +
      " · lowest since the log " + num(e.lowest_speed_mph) + " mph";
    if (e.severity === "no measurable effect") return t + " · no station slow (" + e.stations_measuring + " measuring)";
    return t + " · " + (e.queue_stations > 1 ? e.queue_stations + " stations slow in a row, " + num(e.queue_km, 1) + " km"
      : e.queue_stations === 1 ? "1 station slow" : "no station slow now") + " · slow for " + e.slow_minutes + " min" +
      (e.recovered ? " · <b>recovered</b>" : "");
  }
  // Beside the impact: the log entry (open or closed), the road by the loops (still slow / flowing again), blocking
  // codes of the dispatcher's lines, and a Caltrans sign matched by the strict rule. Nothing for an older list.
  function stateHtml(e) {
    var out = [], g = e.log, r = e.road_state, f = e.flags || {}, s = e.sign;
    if (g) out.push(g.open ? "Log entry open" : g.open === false ? "Log entry closed after " + hm(g.last_seen)
      : "Log entry: feed not read since " + hm(g.last_seen));
    if (g && g.type && g.type !== e.type) out.push("type now " + esc(g.type));
    if (r && r.state === "still slow") out.push('<span class="tag slow" title="From the loop sensors: a station at the scene at 80% of usual or less in the last 15 minutes. About half of such queues are background traffic (2024 study, see the note under the list).">Still slow</span> by the loops, since ' + hm(r.slow_from));
    if (r && r.state === "flowing again") out.push('<span class="tag flow" title="From the loop sensors: no station at the scene slow for 15 minutes.">Flowing again</span> by the loops, since ' +
      hm(r.slow_to) + " (" + r.slow_to_minutes_after_log + " min after the log)");
    if (e.blocking_5min) out.push('<span class="tag block" title="A dispatcher line written at most 5 minutes after the log carried a code for blocked lanes. Small evidence: see the note under the list.">Blocking reported in the first 5 min</span>' +
      (f.lanes ? " " + f.lanes.max + " lane" + (f.lanes.max > 1 ? "s" : "") + " stated" : ""));
    else if (f.blocking) out.push("blocking reported " + hm(f.blocking.time));
    if (f.lanes_open) out.push("lanes open reported " + hm(f.lanes_open.time));
    if (f.sigalert) out.push("SigAlert " + hm(f.sigalert.time));
    var t = out.length ? '<div class="l2 state">' + out.join(" · ") + "</div>" : "";
    if (s) t += '<div class="l2 state"><span class="tag sign" title="Same route and direction, at most 10 km before the collision, text first seen from 10 minutes before to 120 minutes after the log. Not a verified link.">' +
      (s.lanes ? "Lanes blocked, shown on a Caltrans sign" : "Shown on a Caltrans sign") + "</span> “" + esc(s.message) + "” · " +
      num(s.km_upstream, 1) + " km before · first seen " + hm(s.since) + (s.up ? ", still shown" : ", until " + hm(s.until)) + "</div>";
    return t + signTimeHtml(e);
  }
  // The minutes a sign before the collision shows to a place past it: only where no loop measures and the match
  // may be shown (`shown`: the stretch ends at a junction, or the sign stands at most 5 miles before), and never a
  // rank or a class (not tested). The lowest of 14 days is given once the sign has been read on 5 days. The API
  // carries every match.
  function signTimeHtml(e) {
    var s = e.sign_time, c = s && s.change_since_log;
    if (!s || !s.shown || e.severity !== "no working sensor") return "";
    return '<div class="l2 state"><span class="tag signtime" title="From the Caltrans message sign ' + esc(s.name) + ". " +
      (s.end_by === "junction" ? "Its stretch ends at the junction with the road it names"
        : "Where its stretch ends is taken from its lowest minutes at 65 mph: the place may lie on another road") +
      '. No rank and no class comes from it. See the note under the list.">Sign travel time, not tested</span> ' +
      "<b>" + s.minutes + " min</b> to " + esc(s.destination) + (s.via && !/via/i.test(s.destination) ? " via " + esc(s.via) : "") +
      (s.lowest_days >= 5 ? " · lowest in 14 days " + s.lowest : "") +
      (c == null ? "" : c === 0 ? " · as at the log" : " · " + Math.abs(c) + " min " + (c > 0 ? "more" : "less") + " than at the log") +
      " · sign " + num(s.miles_before, 1) + " miles before</div>";
  }
  function notesHtml(notes) {
    if (!notes) return "";
    return '<details class="hint"><summary>Still slow / flowing again, Caltrans signs, sign travel times and blocking: what these say, and how little was measured</summary>' +
      ["road_state", "sign", "sign_time", "blocking"].map(function (k) { return notes[k] ? "<p>" + esc(notes[k]) + "</p>" : ""; }).join("") + "</details>";
  }
  function modelText(e) {
    if (e.alarm === undefined) return "";
    if (!e.alarm) return '<span class="l3">Sensor model: no alarm</span>';
    var d = e.alarm.minutes_after_log;
    return '<span class="l3 hit">Sensor model: ' + esc(NAMES[e.alarm.strictest_level] || e.alarm.strictest_level).toLowerCase() +
      " alarm " + (d === 0 ? "at the logged minute" : Math.abs(d) + " min " + (d > 0 ? "after" : "before") + " the log") + "</span>";
  }
  function drawFused(act, now) {
    var d = state.data, all = (d.fused.events || []).filter(function (e) {
      return !state.district || String(e.district) === state.district;
    });
    $("n-fused").textContent = all.length;
    $("fused-panel").classList.toggle("hidden", !act.fused);
    // the number shown: the place in this list, 1, 2, 3 ... (e.rank counts over the whole state; with a district
    // chosen the list holds a part of it)
    var place = {}, ranked = 0;
    all.forEach(function (e) { if (e.rank) place[e.id] = ++ranked; });
    var shownIds = {};
    if (!act.fused) return shownIds;
    all.slice().reverse().forEach(function (e) {                 // worst last, so that it is drawn on top
      shownIds[e.id] = true;
      var s = SEV[sevNow(e)] || SEV["no working sensor"];
      var icon = L.divIcon({ className: "", html: '<div class="mk-fused ' + s[0] + '"></div>', iconSize: [14, 14] });
      var m = L.marker([e.lat, e.lon], { icon: icon, keyboard: false, zIndexOffset: 1000 - 100 * e.severity_rank });
      m.bindPopup('<b class="t">Logged collision: ' + esc(s[1]) + "</b>" + esc(e.type) + ", logged " + hm(e.time) + "<br>" +
        esc(e.place || "") + "<br>" + (place[e.id] ? "Number " + place[e.id] + " by delay now" +
          (state.district ? " in this district: " : ": ") : "") + delayHtml(e) +
        '<br><span class="speed">' + impactText(e) + "</span>" + stateHtml(e) + "<br>" + modelText(e) + cameraHtml(e),
        { minWidth: 240, maxWidth: 300 });
      m.addTo(layerFused);
      state.markers["f" + e.id] = m;
    });
    var counts = {};
    all.forEach(function (e) { var k = (SEV[sevNow(e)] || [])[1] || sevNow(e); counts[k] = (counts[k] || 0) + 1; });
    $("fused-count").textContent = ["Blocked", "Queue", "Slowing"].map(function (k) { return (counts[k] || 0) + " " + k.toLowerCase(); }).join(" · ") +
      " · " + all.length + " in all";
    var key = JSON.stringify([all.map(function (e) { return [e.id, e.severity, sevNow(e), place[e.id], e.delay_now_vh, e.speed_mph, e.queue_stations,
      e.slow_minutes, e.recovered, e.alarm && e.alarm.strictest_level, (e.cameras || []).length, e.log && [e.log.open, e.log.type],
      e.road_state && [e.road_state.state, e.road_state.slow_to], e.sign && [e.sign.message, e.sign.up], e.flags,
      e.sign_time && [e.sign_time.destination, e.sign_time.minutes, e.sign_time.lowest, e.sign_time.shown]]; }),
      Math.floor(Date.parse(now.replace(" ", "T")) / 120000)]);
    $("fused-note").textContent = d.fused.ranking_note || "";
    if (!$("fused-notes").firstChild) $("fused-notes").innerHTML = notesHtml(d.fused.notes);   // once: it stays open when opened
    if (key === state.fusedKey) return shownIds;
    state.fusedKey = key;
    // the server's order is kept: the ranked collisions by delay now, then the ones without a number, never mixed
    $("fused").innerHTML = all.length ? all.slice(0, 150).map(function (e, i) {
      var s = SEV[sevNow(e)] || SEV["no working sensor"];
      var quiet = s[0] === "sev-none" || s[0] === "sev-unknown";
      return (ranked && i === ranked ? '<li class="divider">Not ranked: no working sensor for a delay number, or the sensor data is not in yet. With no working sensor, blocking reported in the first 5 minutes comes first</li>' : "") +
        '<li class="' + s[0] + '" data-id="f' + esc(e.id) + '"><div class="l1">' + (place[e.id] ? '<span class="rank">' + place[e.id] + "</span>" : "") +
        "<time>" + hm(e.time) + '</time><span class="road">Route ' + esc(e.route) + " " + esc(e.measured_direction || e.direction || "") +
        '</span><span class="lvl ' + s[0] + '">' + esc(s[1]) + "</span></div>" +
        (delayHtml(e) ? '<div class="l2">' + delayHtml(e) + "</div>" : "") +
        '<div class="l2">' + esc(e.type) + (e.place ? " · " + esc(e.place) : "") + " · " + minutesBetween(e.time, now) + " min ago</div>" +
        '<div class="l2 speed">' + impactText(e) + "</div>" + stateHtml(e) + (quiet ? "" : modelText(e) + cameraHtml(e)) + "</li>";
    }).join("") : '<li class="empty" style="border:0;cursor:default">No collision logged on a freeway stretch with sensors in the last ' +
      FUSED_MINUTES / 60 + " hours.</li>";
    return shownIds;
  }

  function speedText(e) {
    if (e.speed_mph == null) return "";
    return '<span class="speed"><b>' + num(e.speed_mph) + " mph</b> now" +
      (e.usual_speed_mph == null ? "" : ", usual " + num(e.usual_speed_mph) + " mph") + "</span>";
  }

  function draw() {
    var d = state.data;
    if (!d) return;
    var act = activeLevels(), now = d.events.now;
    layerInc.clearLayers(); layerLines.clearLayers(); layerEv.clearLayers(); layerFused.clearLayers(); state.markers = {};
    var inFused = drawFused(act, now);

    d.incidents.incidents.forEach(function (i) {
      if (i.lat == null || !inDistrict(i.lat, i.lon) || inFused[i.id]) return;
      var icon = L.divIcon({ className: "", html: '<div class="' + (i.collision ? "mk-inc" : "mk-other") + '"></div>',
        iconSize: i.collision ? [9, 9] : [5, 5] });
      L.marker([i.lat, i.lon], { icon: icon, keyboard: false, zIndexOffset: i.collision ? 100 : 0 })
        .bindPopup('<b class="t">Highway patrol: ' + esc(i.type) + "</b>" + esc(i.place || "") +
          '<br><span class="m">logged ' + hm(i.logged) + " Pacific</span>").addTo(layerInc);
    });

    var counts = { confirmed: 0, month: 0, week: 0, day: 0 };
    var all = d.events.events.filter(function (e) { return !state.district || String(e.district) === state.district; });
    all.forEach(function (e) { counts[e.level] = (counts[e.level] || 0) + 1; });
    announce(all, (d.fused.events || []).filter(function (e) { return !state.district || String(e.district) === state.district; }));
    Object.keys(counts).forEach(function (l) { var el = $("n-" + l); if (el) el.textContent = counts[l]; });
    $("n-unexplained").textContent = all.filter(function (e) { return e.unexplained_strong; }).length;
    var shown = all.filter(function (e) { return isShown(e, act); });
    shown.sort(function (a, b) { return a.time < b.time ? 1 : a.time > b.time ? -1 : 0; });

    var order = ["day", "week", "month", "confirmed"];
    shown.slice().sort(function (a, b) { return order.indexOf(a.level) - order.indexOf(b.level); }).forEach(function (e) {
      if (e.lat == null) return;
      var to = e.cause || (e.match && e.incident);
      if (to) {
        L.polyline([[e.lat, e.lon], [to.lat, to.lon]], { color: "#1c2430", weight: 2, opacity: 0.85,
          dashArray: e.cause && e.cause.rule === "head" ? "5 4" : null, renderer: drawLines, interactive: false }).addTo(layerLines);
      }
      var m = L.circleMarker([e.lat, e.lon], { radius: RADIUS[e.level] || 6, color: e.unexplained_strong ? "#1c2430" : "#fff",
        weight: e.unexplained_strong ? 2.5 : 1.5, fillColor: COLORS[e.level] || "#555", fillOpacity: 0.92, renderer: drawAlarms });
      m.bindPopup('<b class="t">' + esc(e.place) + "</b>" + esc(NAMES[e.level] || e.level) + " alarm at " + hm(e.time) +
        (e.stations.length > 1 ? " · " + e.stations.length + " stations" : "") + "<br>" + speedText(e) +
        '<br><span class="m">score ' + num(e.score, 2) + " · District " + e.district + "</span><br>" + whyText(e) +
        cameraHtml(e), { minWidth: 240, maxWidth: 300 });
      m.addTo(layerEv);
      state.markers[e.id] = m;
    });

    $("event-count").textContent = shown.length + " shown";
    var list = $("events");
    // the list is rebuilt only when something in it changed, so that the stills do not reload every minute
    var key = JSON.stringify([shown.map(function (e) { return [e.id, e.level, e.stations.length, e.incident && e.incident.id, e.match,
      (e.cameras || []).length, e["class"], e.cause && e.cause.id, e.follow]; }), Math.floor(Date.parse(now.replace(" ", "T")) / 120000), all.length]);
    if (key === state.listKey) { drawLegend(act); return; }
    state.listKey = key;
    if (!shown.length) {
      var other = all.length - shown.length;
      list.innerHTML = '<li class="empty" style="border:0;cursor:default">No alarm event at the selected levels in the last ' +
        MINUTES + " minutes" + (other ? " (" + other + " at other levels)." : ".") + "</li>";
    } else {
      list.innerHTML = shown.slice(0, 120).map(function (e) {
        var age = minutesBetween(e.time, now);
        return '<li class="level-' + esc(e.level) + '" data-id="' + esc(e.id) + '">' +
          '<div class="l1"><time>' + hm(e.time) + '</time><span class="road">Route ' + esc(e.route) + " " + esc(e.direction) +
          '</span><span class="lvl">' + esc(NAMES[e.level] || e.level) + "</span></div>" +
          '<div class="l2">' + esc(e.place.replace(/^Route \S+ \S+,?\s*/, "")) + " · " + age + " min ago" +
          (e.stations.length > 1 ? " · " + e.stations.length + " stations" : "") + "</div>" +
          '<div class="l2">' + speedText(e) + "</div>" + whyText(e) + cameraHtml(e) + "</li>";
      }).join("");
    }
    drawLegend(act);
  }

  function drawLegend(act) {
    var h = "";
    if (act.fused) ["blocked", "queue", "slowing"].forEach(function (k) {
      h += '<div><i class="sq" style="background:' + SEV[k][2] + '"></i>Logged collision: ' + SEV[k][1].toLowerCase() + "</div>";
    });
    ["confirmed", "month", "week", "day"].forEach(function (l) {
      if (act[l]) h += '<div><i style="background:' + COLORS[l] + '"></i>' + NAMES[l] + " sensor alarm</div>";
    });
    if (act.unexplained) h += '<div><i style="background:#d96b0b;border:2px solid #1c2430;box-shadow:none"></i>Unexplained, strong sensor alarm (nothing logged nearby when it came out)</div>';
    h += '<div><i class="dia"></i>Logged collision, no effect or off the sensors</div><div><i class="dot"></i>Other incident</div>' +
      '<div><i class="lin"></i> Alarm and its cause (dashed: queue of an incident downstream)</div>';
    $("legend").innerHTML = h;
  }

  function cell(main, sub, unknown) {
    return '<td class="v">' + (unknown ? '<span class="unknown">' + esc(main) + "</span>" : "<b>" + esc(main) + "</b>") +
      (sub ? '<span class="sub">' + esc(sub) + "</span>" : "") + "</td>";
  }
  function drawScoreboard(sb) {
    var live = sb.live, sealed = sb.sealed_test || {};
    var hasSealed = !!(sealed.levels && Object.keys(sealed.levels).length);
    var ref = hasSealed ? sealed : (sb.validation || {}), sl = ref.levels || {};
    // a manifest says "sealed": false when its test days had been scored before or its thresholds were placed on them
    var testWord = sealed.sealed === false ? "Hold-out test (not sealed)" : "Sealed test";
    var refName = hasSealed ? testWord + ", police reports" : "Validation days, police reports (optimistic)";
    var refText = hasSealed
      ? testWord + ": " + sealed.period + ", " + sealed.collisions_in_range.toLocaleString("en-US") + " collisions, districts " +
        (sealed.districts || []).join(", ") + "."
      : (ref.period ? "Validation: " + ref.period + ", " + ref.collisions_in_range + " collisions; the thresholds were set on these days, so its numbers are optimistic. " : "") +
        (sealed.period ? "The hold-out test of this model (" + sealed.period + ", districts " + (sealed.districts || []).join(", ") +
          ") is not entered here yet." : "");
    $("score-period").textContent = (live && live.period
      ? "Live: measured by this installation from " + live.period.from + " to " + live.period.to + " Pacific, " +
        (live.incidents ? live.incidents.collisions_in_range : 0) + " logged collisions next to a working station. "
      : "Live numbers appear after the first scored steps. ") + refText;
    var html = "";
    var fs = sb.fused && sb.fused.summary;
    html += '<div class="tier"><h3><i style="background:#5b21b6;border-radius:0;transform:rotate(45deg) scale(.8)"></i>' +
      'Logged collisions, with measured impact</h3><p class="note">' + esc(sb.fused ? sb.fused.definition : "") + "</p>";
    if (fs && fs.collisions) {
      var bs = fs.by_severity, n = fs.collisions, bar = "", colors = { "blocked": "#5b21b6", "queue": "#8b5cf6", "slowing": "#c4b5fd",
        "no measurable effect": "#cfd5dc", "no working sensor": "#eef0f2" };
      Object.keys(colors).forEach(function (k) { bar += '<span style="width:' + (100 * (bs[k] || 0) / n) + "%;background:" + colors[k] + '"></span>'; });
      var wa = fs.with_alarm_by_severity || {};
      var alarmRow = ["blocked", "queue", "slowing", "no measurable effect"].map(function (k) {
        return wa[k] && wa[k][1] ? wa[k][0] + " of " + wa[k][1] + " " + k : null; }).filter(Boolean).join("; ");
      html += '<div class="sevbar" title="blocked, queue, slowing, no measurable effect, no working sensor">' + bar + "</div>" +
        "<table><tbody>" +
        '<tr><td class="k">Logged freeway collisions</td>' + cell(String(n), "logged " + fs.from + " to " + fs.to +
          ", near a stretch with stations; settled (at least 60 min old)") + "</tr>" +
        '<tr><td class="k">Measured impact</td>' + cell((bs.blocked || 0) + " blocked · " + (bs.queue || 0) + " queue · " + (bs.slowing || 0) + " slowing",
          (bs["no measurable effect"] || 0) + " no measurable effect · " + (bs["no working sensor"] || 0) + " without a working sensor") + "</tr>" +
        '<tr><td class="k">Sensor model also raised an alarm</td>' + (fs.measured
          ? cell(pct(fs.with_sensor_alarm / fs.measured), fs.with_sensor_alarm + " of " + fs.measured + " measured collisions" +
              (fs.alarm_minutes_after_log_median != null ? "; median " + num(fs.alarm_minutes_after_log_median) + " min after the log" : "") +
              (alarmRow ? ". By impact: " + alarmRow : ""))
          : cell("not measured yet", "", true)) + "</tr>" +
        '<tr><td class="k">With a camera within 2 km</td>' + (fs.with_camera && fs.with_camera[1]
          ? cell(pct(fs.with_camera[0] / fs.with_camera[1]), fs.with_camera[0] + " of " + fs.with_camera[1])
          : cell("not measured yet", "", true)) + "</tr></tbody></table>";
    } else {
      html += '<p class="note"><span class="unknown">No settled logged collision yet (a collision counts once it is 60 minutes old).</span></p>';
    }
    html += "</div>";
    // unexplained, strong: nothing logged nearby when the alarm came out; two follow-up counts and what chance gives
    var ex = sb.explained, us = ex && ex.unexplained_strong;
    html += '<div class="tier"><h3><i style="background:#fff;border:2.5px solid #1c2430;box-sizing:border-box"></i>Unexplained, strong</h3>' +
      '<p class="note">Sensor events of the monthly level or stricter with nothing logged nearby when the alarm came out. ' +
      "Each is followed for 90 minutes.</p>";
    if (us && us.events) {
      var ch = us.chance || {}, cs = ch.other_stations, cd = ch.other_days;
      var chanceRef = function (o, key, what) {
        return !o ? "" : o[key] != null ? pct(o[key]) + " " + what + " (" + o.moments + " moments)"
          : what + ": too few moments yet (" + o.moments + ")";
      };
      var chance = function (key) {
        var parts = [chanceRef(cs, key, "at other stations at the same minutes"), chanceRef(cd, key, "at the same stations and clock on other days")]
          .filter(function (x) { return x; });
        return parts.length ? "Without an alarm: " + parts.join("; ") : "";
      };
      html += "<table><tbody>" +
        '<tr><td class="k">Followed to the end</td>' + cell(String(us.events), us.open + " more still being followed; since " + ex.from) + "</tr>" +
        '<tr><td class="k">An incident was logged later, wide rule (within 3 km on the route or up to 10 km down the road, within 90 min)</td>' +
          cell(pct(us.incident_logged_later / us.events),
          us.incident_logged_later + " of " + us.events + ", of which " + us.collision_logged_later + " collisions" +
          (us.minutes_to_entry_median != null ? "; median " + num(us.minutes_to_entry_median) +
            " min from the alarm to that entry (time to the next entry nearby, not a lead over the first call)" : "") +
          (us.followed_nearby == null ? "" : ". Under its 3 km part alone, which is what can be compared: " +
            us.followed_nearby + " of " + us.events + " (" + pct(us.followed_nearby / us.events) + ")" +
            (chance("share_nearby") ? ". " + chance("share_nearby") : ""))) + "</tr>" +
        (us.followed_at_place == null ? "" :
        '<tr><td class="k">An incident was logged at the place (within 800 m, same route and direction, within 60 min)</td>' +
          cell(pct(us.followed_at_place / us.events), us.followed_at_place + " of " + us.events + ", of which " +
          us.collision_at_place + " collisions" + (chance("share_at_place") ? ". " + chance("share_at_place") : "")) + "</tr>") +
        '<tr><td class="k">Nothing logged, traffic recovered</td>' + cell(pct(us.recovered_without_a_log / us.events),
          us.recovered_without_a_log + " of " + us.events) + "</tr>" +
        '<tr><td class="k">Nothing logged, still slow after 90 min</td>' + cell(pct(us.still_slow_without_a_log / us.events),
          us.still_slow_without_a_log + " of " + us.events) + "</tr></tbody></table>";
    } else {
      html += '<p class="note"><span class="unknown">Not measured yet: no such event has been followed for 90 minutes' +
        (us && us.open ? " (" + us.open + " being followed)" : "") + ".</span></p>";
    }
    if (sb.follow_note) html += '<p class="note">' + esc(sb.follow_note) + "</p>";
    var th = sb.thresholds, bs = sb.budget_share || {};
    html += '</div><p class="hint" style="margin:8px 0 2px">The tiers below are roadwatch\'s own detections from the sensors alone, with their measured precision and the share of collisions they found. Level thresholds today: ' +
      (th && typeof th === "object" ? "set by the budget tracker from the scores of the last 7 days (monthly " + num(th.month, 2) + ", weekly " +
        num(th.week, 2) + ", daily " + num(th.day, 2) + ")" : "the model's fixed ones" + (bs.enabled ? " (the budget tracker has too little history yet)" : "")) + ".</p>";
    sb.tiers.forEach(function (t) {
      var L_ = live && live.tiers ? live.tiers[t.name] : null, S_ = sl[t.name];
      var rows = "";
      // precision
      var p = L_ && L_.precision;
      var X_ = ex && ex.tiers ? ex.tiers[t.name] : null;
      rows += '<tr><td class="k">Events with a logged collision within 3 km (near rule)</td>' +
        (p && p.events ? cell(pct(p.share_collision) + ival(p.interval_collision), p.with_collision + " of " + p.events + " settled events")
          : cell("not measured yet", "no settled event so far", true)) +
        (hasSealed && t.test && t.test.events
          ? cell(pct(t.test.share_800m) + ival(t.test.interval_800m), t.test.with_collision_800m + " of " + t.test.events +
              " events within 800 m and 30 min; within 3 km and 60 min: " + t.test.with_collision_3km + " (" +
              pct(t.test.share_3km) + ")")
          : t.validation && t.validation.events
          ? cell(pct(t.validation.with_collision_800m / t.validation.events), t.validation.with_collision_800m + " of " +
              t.validation.events + " events within 800 m and 30 min" + (t.validation.with_collision_3km != null ? "; " +
              t.validation.with_collision_3km + " within 3 km" : "") + "; on the days the rule was chosen on")
          : cell("not measured", "single alarms were counted", true)) + "</tr>";
      rows += '<tr><td class="k">… or up to 10 km downstream of the queue head (head rule)</td>' +
        (X_ && X_.events ? cell(pct(X_.share_collision_any_rule) + ival(X_.interval_any_rule), X_.collision_any_rule + " of " + X_.events +
            " settled events; logged from 120 min before to 60 after")
          : cell("not measured yet", "", true)) + cell("not measured", "", true) + "</tr>";
      rows += '<tr><td class="k">Events with any incident (near rule)</td>' +
        (p && p.events ? cell(pct(p.share_any) + ival(p.interval_any), p.with_any_incident + " of " + p.events + " settled events")
          : cell("not measured yet", "", true)) + cell("not measured", "", true) + "</tr>";
      if (X_ && X_.events) {
        var cl = X_.classes, parts = Object.keys(cl).filter(function (k) { return cl[k]; }).map(function (k) { return cl[k] + " " + k; });
        rows += '<tr><td class="k">Events explained by any class</td>' + cell(pct(X_.share_explained) + ival(X_.interval_explained),
          parts.join(" · ")) + cell("not measured", "", true) + "</tr>";
      }
      // found
      var f = L_ && L_.found;
      rows += '<tr><td class="k">Collisions found</td>' +
        (f ? (f.known ? cell(pct(f.share) + ival(f.interval), f.found + " of " + f.in_range + " in range")
          : cell("not known yet", f.found + " of " + f.in_range + " so far; a share is shown from " + live.min_collisions, true))
          : cell("not known yet", "", true)) +
        (S_ ? cell(pct(S_.found_share) + ival(S_.interval), (S_.found != null ? S_.found + " of " : "of ") + ref.collisions_in_range)
          : hasSealed && t.test && t.test.collisions_in_range
          ? cell(pct(t.test.collisions_found / t.test.collisions_in_range), t.test.collisions_found + " of " + t.test.collisions_in_range)
          : cell("not tested", "", true)) + "</tr>";
      // false alarms
      var a = L_ && L_.false_alarms;
      rows += '<tr><td class="k">False alarms per station per day</td>' +
        (a && a.per_station_day != null && a.station_days > 0
          ? cell(num(a.per_station_day, 3) + (a.interval ? " (" + num(a.interval[0], 3) + " to " + num(a.interval[1], 3) + ")" : ""),
              a.false + " of " + a.settled_alarms + " settled alarms, " + num(a.station_days, 0) + " station-days")
          : cell("not measured yet", "", true)) +
        (S_ ? cell(num(S_.false_alarms_per_station_day, 3), "allowed " + num(S_.allowed, 3))
          : hasSealed && t.test && t.test.events
          ? cell("not given as a rate", t.test.events + " events in 14 days on six districts, " +
              (t.test.events - t.test.with_collision_3km) + " without a recorded collision within 3 km", true)
          : cell("not tested", "", true)) + "</tr>";
      // alarms matching a collision
      var m = L_ && L_.alarm_match;
      rows += '<tr><td class="k">Single alarms with a collision</td>' +
        (m && m.settled_alarms ? cell(pct(m.with_collision / m.settled_alarms), m.with_collision + " of " + m.settled_alarms +
            " settled alarms, within 3 km and 90 min; any incident: " + m.with_any_incident) : cell("not measured yet", "", true)) +
        (S_ && S_.alarms ? cell(pct(S_.alarms_matching_a_collision / S_.alarms), S_.alarms_matching_a_collision.toLocaleString("en-US") + " of " +
            S_.alarms.toLocaleString("en-US") + " alarms, within 800 m and 30 min") : cell(S_ ? "not entered" : "not tested", "", true)) + "</tr>";
      // cameras
      var cm = L_ && L_.cameras;
      rows += '<tr><td class="k">Events with a camera within 2 km</td>' +
        (cm && cm.events ? cell(pct(cm.with_camera / cm.events), cm.with_camera + " of " + cm.events + " settled events")
          : cell("not measured yet", cm ? "no settled event so far" : "camera lists not fetched", true)) +
        cell("does not apply", "", true) + "</tr>";
      // delay
      var dl = L_ && L_.delay;
      rows += '<tr><td class="k">Median delay after the logged time</td>' +
        (dl && dl.n ? cell(num(dl.median) + " min", "middle half " + num(dl.q25) + " to " + num(dl.q75) + " min, " + dl.n + " collisions")
          : cell("not measured yet", "", true)) +
        (S_ && S_.median_delay_min != null ? cell(S_.median_delay_min + " min", "after the reported time")
          : hasSealed && t.test && t.test.median_delay_min != null ? cell(t.test.median_delay_min + " min", "after the reported time")
          : cell(S_ ? "not entered" : "not tested", "", true)) + "</tr>";
      html += '<div class="tier"><h3><i style="background:' + (COLORS[t.name] || "#555") + '"></i>' + esc(t.label || t.name) +
        (t.allowed_false_alarms_per_station_day ? " <small>target: " + num(t.allowed_false_alarms_per_station_day, 3) +
          " false alarms per station per day</small>" : "") + "</h3>" +
        (t.note ? '<p class="note">' + esc(t.note) + "</p>" : "") +
        "<table><thead><tr><th></th><th>Live, incident log</th><th>" + refName + "</th></tr></thead><tbody>" +
        rows + "</tbody></table></div>";
    });
    $("scoreboard").innerHTML = html;

    // banner: the measured rates, with date and count
    function rates(levels) {
      var names = { day: "daily", week: "weekly", month: "monthly" };
      return ["day", "week", "month"].filter(function (l) { return levels[l]; }).map(function (l) {
        return names[l] + " " + pct(levels[l].found_share) + " at " + num(levels[l].false_alarms_per_station_day, 2);
      }).join(", ");
    }
    function unmatched(w) {
      return w && w.alarms ? " " + (100 - 100 * w.alarms_matching_a_collision / w.alarms).toFixed(0) +
        "% of the weekly-level alarms matched no recorded collision." : "";
    }
    var txt = "Collisions found, at false alarms per station per day: ";
    if (rates(sl)) {
      txt += rates(sl) + (hasSealed ? " (" + (sealed.sealed === false ? "hold-out test, not sealed, " : "sealed test, ")
                                    : " (validation days, optimistic, ") + ref.period + ", " +
        ref.collisions_in_range.toLocaleString("en-US") + " collisions)." + unmatched(sl.week) + " ";
    }
    var em = sb.earlier_model;
    if (!hasSealed && em && em.sealed_test && em.sealed_test.levels) {
      txt += "Earlier model, three districts: " + rates(em.sealed_test.levels) + " (sealed test, " + em.sealed_test.period +
        ", " + em.sealed_test.collisions_in_range.toLocaleString("en-US") + " collisions)." +
        unmatched(em.sealed_test.levels.week) + " ";
    }
    var c = live && live.tiers && live.tiers.confirmed ? live.tiers.confirmed.precision : null;
    var ct = (sb.tiers.filter(function (t) { return t.name === "confirmed"; })[0] || {}).test;
    txt += "Confirmed tier: " + (hasSealed && ct ? ct.with_collision_800m + " of " + ct.events +
      " events had a recorded collision within 800 m on that test (" + pct(ct.share_800m) + "); " : "") + "live, " +
      (c && c.events ? c.with_collision + " of " + c.events + " settled events had a collision in the highway patrol log (" +
        pct(c.share_collision) + ")." : "precision not measured yet.");
    $("banner-rates").textContent = txt;
  }

  function drawStatus(st) {
    var newest = "";
    Object.keys(st.scored || {}).forEach(function (d) { if (st.scored[d] > newest) newest = st.scored[d]; });
    var lag = newest ? minutesBetween(newest, st.now) - 5 : null;
    $("clock").innerHTML = "Pacific time " + hm(st.now) + " · sensor data to " +
      (newest ? '<span class="' + (lag > 30 ? "stale" : "") + '">' + hm(newest).replace(/^$/, "?") + " (+5 min)</span>" : "none yet") +
      (st.cycle && st.cycle.error ? ' · <span class="stale">last cycle failed</span>' : "") + measuringHtml(st);
  }
  // Per district, the share of its stations that measure at its newest step. A district whose files still come
  // while no loop reports on three steps in a row is named as an outage: its collisions have no working sensor
  // for that reason. A newest step more than 30 minutes old is said in the text.
  function measuringHtml(st) {
    var m = st.cycle && st.cycle.detect && st.cycle.detect.measuring;
    if (!m || !Object.keys(m).length) return "";
    return '<div class="measuring">Stations measuring: ' + Object.keys(m).sort(function (a, b) { return a - b; }).map(function (d) {
      var x = m[d], name = (state.model && state.model.districts[d] || {}).name || "district " + d;
      var age = minutesBetween(x.step, st.now) - 5, old = age > 30;
      return '<span class="' + (x.outage || old ? "stale" : "") + '" title="' + esc(name) + ": " + x.measuring + " of " + x.stations +
        " stations with 50% or more observed in the step from " + hm(x.step) + '">' + esc(name) + " " +
        (x.share == null ? "?" : Math.round(100 * x.share) + "%") + (x.outage ? " (sensor feed outage)" : "") +
        (old ? " (newest data " + age + " min old)" : "") + "</span>";
    }).join(" · ") + "</div>";
  }

  function refresh() {
    return Promise.all([getJSON("api/status"), getJSON("api/events?minutes=" + MINUTES),
      getJSON("api/incidents?minutes=" + MINUTES), getJSON("api/scoreboard"), getJSON("api/fused?minutes=" + FUSED_MINUTES)]).then(function (r) {
      state.data = { status: r[0], events: r[1], incidents: r[2], scoreboard: r[3], fused: r[4] };
      drawStatus(r[0]); draw(); drawScoreboard(r[3]);
    }).catch(function (e) {
      $("clock").innerHTML = '<span class="stale">no answer from the server (' + esc(e.message) + ")</span>";
    });
  }

  function setChip(el, on) { el.classList.toggle("on", on); el.setAttribute("aria-pressed", on ? "true" : "false"); }
  Array.prototype.forEach.call(document.querySelectorAll(".chip"), function (el) {
    function flip() { var l = el.getAttribute("data-level"); state.levels[l] = !state.levels[l]; setChip(el, state.levels[l]); draw(); }
    el.addEventListener("click", flip);
    el.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); flip(); } });
  });
  $("more").addEventListener("change", function () {
    state.more = this.checked; $("more-levels").classList.toggle("hidden", !state.more); draw();
  });
  $("district").addEventListener("change", function () {
    state.district = this.value;
    if (state.model && state.district) map.fitBounds(state.model.districts[state.district].box, { padding: [20, 20] });
    else map.fitBounds(CALIFORNIA);
    draw();
  });
  document.addEventListener("click", function (ev) {
    var cam = ev.target.closest && ev.target.closest("[data-cam-url]");
    if (cam) { ev.preventDefault(); ev.stopPropagation(); openStill(cam); }
  }, true);
  document.addEventListener("error", function (ev) {          // a still that does not load: say so, plainly
    var t = ev.target;
    if (t && t.tagName === "IMG" && t.classList.contains("thumb")) {
      var s = document.createElement("span");
      s.className = "nocam"; s.textContent = "Camera still not available right now";
      t.replaceWith(s);
    }
  }, true);
  $("lightbox").addEventListener("click", function () { this.classList.add("hidden"); $("lightbox-img").removeAttribute("src"); });
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") $("lightbox").click(); });
  $("alert-what").value = alertWhat();
  $("alert-what").addEventListener("change", function () {
    try { localStorage.setItem("roadwatch.alert.what", this.value); } catch (e) { /* private mode */ }
  });
  $("fused").addEventListener("click", function (ev) {
    var li = ev.target.closest("li[data-id]");
    if (!li) return;
    var m = state.markers[li.getAttribute("data-id")];
    if (m) { map.setView(m.getLatLng(), Math.max(map.getZoom(), 11)); m.openPopup(); }
  });
  $("alert-me").checked = alertOn();
  $("alert-me").addEventListener("change", function () {
    try { localStorage.setItem("roadwatch.alert", this.checked ? "1" : "0"); } catch (e) { /* private mode */ }
    if (this.checked) {
      beep();                                                    // lets the browser allow sound later, and is a sample
      if (window.Notification && Notification.permission === "default") Notification.requestPermission();
    }
  });
  $("events").addEventListener("click", function (ev) {
    var li = ev.target.closest("li[data-id]");
    if (!li) return;
    var m = state.markers[li.getAttribute("data-id")];
    if (m) { map.setView(m.getLatLng(), Math.max(map.getZoom(), 11)); m.openPopup(); }
  });

  getJSON("api/model").then(function (m) {
    state.model = m;
    var sel = $("district");
    Object.keys(m.districts).forEach(function (d) {
      var o = document.createElement("option");
      o.value = d; o.textContent = "District " + d + " · " + m.districts[d].name;
      sel.appendChild(o);
    });
    var mf = m.manifest, tr = mf.training || {}, nd = (tr.districts || []).length;
    $("model-line").textContent = "Model " + mf.name + ", fitted on " + (tr.fit_period || "?") + " (districts " +
      (tr.districts || []).join(", ") + ")" + (nd && nd < 9 ? "; the other districts are scored with the same model and were not in its test." : ".");
    var c = (mf.tiers || []).filter(function (t) { return t.name === "confirmed"; })[0];
    $("tier-hint").textContent = "Confirmed = the strictest tier: a high score plus confirmation rules" +
      (c && c.test ? ". On its hold-out test " + c.test.with_collision_800m + " of " + c.test.events +
        " events had a recorded collision within 800 m, " + c.test.with_collision_3km + " within 3 km" : "") +
      " (details in the scoreboard). The other levels allow about one false alarm per station per month, week or day.";
  });
  refresh();
  setInterval(refresh, REFRESH_MS);
})();
