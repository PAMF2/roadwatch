"""Replay the collected day through the explanation logic and the budget tracker; write docs/fusion.md.

Reads only what is in `data/` (scores, sensor arrays, incidents, closures, signs) and the parsed archive days;
writes nothing but the report. It answers, with counts and 95% bootstrap intervals:

 - how many alarm events each tier had, and which class explains them;
 - the precision of each tier under the old rule (a logged collision within 3 km) and with the head rule added;
 - what the alerted set looks like when road works and recurring congestion are not alerted;
 - what happened to the "unexplained, strong" events in the 90 minutes after;
 - the false-alarm rates with the model's fixed thresholds and with the budget tracker's thresholds.

  python -m roadwatch.replay [--archive DIR]
"""
import argparse
import datetime as dt
import os

import numpy as np

from . import context, drift, evaluate, explain, profile
from .collect import incidents_path
from .common import DAY, DISTRICTS, ROOT, fmt, parse_time, read_json, read_jsonl, time_of, write_text
from .detect import Detector, alarms_path, build_events

SENSOR_ALERT_TIERS = ("confirmed", "month")


def pct(k, n):
    return "not measured" if not n else f"{100 * k / n:.1f}%"


def share(flags, rng):
    """'k of n = p% (lo to hi%)' for a list of booleans."""
    n, k = len(flags), int(sum(flags))
    if not n:
        return "no event"
    _, ci = evaluate._boot_share(flags, rng)
    return f"{k} of {n} = {100 * k / n:.0f}% ({100 * ci[0]:.0f} to {100 * ci[1]:.0f}%)"


def variant(det, shares, first, newest, incidents, closures, signs, recurrence, tiers, since):
    """Alarms, scoreboard and explained events of the day with the given tracker shares ({} = fixed thresholds)."""
    det.shares, det._tracked = shares, {}
    lines = []
    for dist in DISTRICTS:
        own = np.nonzero(det.S.district.values == dist)[0]
        lines += det.alarm_lines(dist, own, first, newest)
    sb = evaluate.scoreboard(alarms=lines)
    older = fmt(parse_time(since) - dt.timedelta(minutes=60))
    per_tier = {}
    for tier in tiers:
        L = [e for e in build_events([a for a in lines if a["alarm_time"] >= older], tiers, only=tier) if e["time"] >= since]
        per_tier[tier] = explain.explain(det, L, incidents, closures, signs, recurrence, tiers, newest)
    merged = [e for e in build_events(lines, tiers) if e["time"] >= since]
    explain.explain(det, merged, incidents, closures, signs, recurrence, tiers, newest)
    return {"lines": lines, "scoreboard": sb, "per_tier": per_tier, "merged": merged}


def report(archive=None):
    rng = np.random.default_rng(0)
    det = Detector(archive=profile.Archive([archive]), download=False, tracker=False)
    tiers = [t["name"] for t in det.M.tiers]
    fixed_th = {t["name"]: t["min_score"] for t in det.M.tiers}
    state = read_json(det.state_path)
    newest = max(state["last_scored"].values())
    day = newest // DAY
    scored = np.isfinite(det.day("score", day)).any(1)
    first = day * DAY + int(np.nonzero(scored)[0][0])
    t_first, t_new = fmt(time_of(first) + dt.timedelta(minutes=5)), fmt(time_of(newest) + dt.timedelta(minutes=5))
    since = fmt(time_of(first))
    settled = fmt(parse_time(t_new) - dt.timedelta(minutes=60))
    incidents = [r for r in read_jsonl(incidents_path()) if r.get("logged")]
    for r in incidents:
        r["_t"] = evaluate.minutes(r["logged"])
    closures, signs = context.load_closures(), context.load_signs(since)
    recurrence = explain.Recurrence(det.archive, det.S)
    budget = (det.M.manifest.get("budget_share") or {}).get("levels", {})
    tracked = drift.thresholds(day, budget)

    live = {(a["station"], a["time"], a["level"]) for a in read_jsonl(alarms_path()) if since <= a["time"]}
    A = variant(det, {}, first, newest, incidents, closures, signs, recurrence, tiers, since)
    mine = {(a["station"], a["time"], a["level"]) for a in A["lines"]}
    B = variant(det, budget, first, newest, incidents, closures, signs, recurrence, tiers, since) if tracked else None

    in_place = [c for c in closures if context.active_span(c) and context.active_span(c)[0] <= t_new
                and context.active_span(c)[1] >= t_first]
    sign_from = min((s["since"] for s in signs), default=None)
    S = lambda L: [e for e in L if e["time"] <= settled]
    o = []
    w = o.append
    w("# Fusion replay: every alarm explained, before and after\n")
    w(f"Written by `python -m roadwatch.replay` on {fmt(dt.datetime.now())} local time, from this installation's own data. "
      f"One day only: **{t_first} to {t_new} Pacific, 30 December 2026, a holiday week**; read every number with that in mind. "
      "Nothing here was tuned: the distances and time windows of the rules were fixed before this replay "
      "(`roadwatch/explain.py`), and one replay is not a test.\n")
    w("## What went in\n")
    sb = A["scoreboard"]
    w(f"- Model `{det.M.name}`, scores of {int(np.isfinite(det.day('score', day)).sum()):,} station-steps "
      f"({sb.get('station_days_settled', 0):,.0f} station-days old enough to settle).")
    w(f"- Alarms recomputed from the stored scores with the fixed thresholds: {len(mine):,}; the live file holds "
      f"{len(live):,} for the same span; {len(mine & live):,} are in both"
      + (" (identical)." if mine == live else f" ({len(mine - live)} only in the replay, {len(live - mine)} only live: "
         "alarms at district borders depend on which file arrived first).")) 
    w(f"- Highway patrol log: {sum(1 for r in incidents if r['logged'] >= since):,} incidents logged in the span, "
      f"{sum(1 for r in incidents if r['logged'] >= since and r['collision']):,} of them collisions; "
      f"{sum(1 for r in incidents if r['logged'] >= since and r.get('route') is not None):,} name a state route.")
    w(f"- Lane closures: {len(closures):,} listed, {len(in_place):,} reported in place at some time in the span.")
    w(f"- Message signs: {len(signs)} incident texts seen" + (f", **collected only from {sign_from}** (the feed has no history), "
      "so signs explain almost nothing in this replay." if sign_from else "; none collected yet."))
    w(f"- Recurrence: speeds of {len(recurrence.dates) or 'no'} earlier days of the same type "
      f"({', '.join(recurrence.dates) if recurrence.dates else 'the table is built at the first event'}).\n")

    def class_table(V, title):
        w(f"### {title}\n")
        w("| tier | settled events | " + " | ".join(explain.CLASSES) + " |")
        w("|---|---|" + "---|" * len(explain.CLASSES))
        for t in tiers:
            L = S(V["per_tier"][t])
            w(f"| {t} | {len(L)} | " + " | ".join(
                f"{sum(e['class'] == c for e in L)} ({pct(sum(e['class'] == c for e in L), len(L))})" for c in explain.CLASSES) + " |")
        w("")

    w("## 1. Events per tier and what explains them\n")
    w("An event = alarms of one tier on neighbouring stations merged. Settled = at least 60 minutes old. "
      "The class is the first that applies, in the order of the columns.\n")
    class_table(A, "Fixed thresholds (what ran live)")

    w("## 2. Precision of each tier: old rule and new rule\n")
    w("Old rule (near): a logged collision within 3 km on the same route, from 30 minutes before to 60 after. "
      "New rule adds the head rule: a collision from 1 km upstream to 10 km downstream of the queue's head, same "
      "direction, logged from 120 minutes before to 60 after. \"Any logged cause\" = collision or other incident by "
      "either rule, or a message sign.\n")
    w("| tier | events with a collision, old rule | with the head rule added | with any logged cause | explained by any class |")
    w("|---|---|---|---|---|")
    logged = ("collision logged", "queue of an incident downstream", "other incident logged")
    for t in tiers:
        L = S(A["per_tier"][t])
        w(f"| {t} | {share([e['collision_near'] for e in L], rng)} | {share([e['collision_any_rule'] for e in L], rng)} | "
          f"{share([e['class'] in logged for e in L], rng)} | {share([e['class'] != 'unexplained' for e in L], rng)} |")
    w("")

    w("## 3. The alerted set: before and after\n")
    w("Before: every event of the tier would alert. After: an event classed as road works or recurring congestion "
      "when it came out is not alerted. Precision is given under both rules for both sets.\n")
    w("| tier | set | events | collision, old rule | collision, head rule added | any logged cause |")
    w("|---|---|---|---|---|---|")
    drop_note = []
    for t in SENSOR_ALERT_TIERS:
        L = S(A["per_tier"][t])
        keep = [e for e in L if e["class_at_alarm"] not in explain.NOT_ALERTED]
        gone = [e for e in L if e["class_at_alarm"] in explain.NOT_ALERTED]
        for name, X in (("before: all", L), ("after: not road works, not recurring", keep)):
            w(f"| {t} | {name} | {len(X)} | {share([e['collision_near'] for e in X], rng)} | "
              f"{share([e['collision_any_rule'] for e in X], rng)} | {share([e['class'] in logged for e in X], rng)} |")
        drop_note.append(f"{t}: {len(gone)} events no longer alerted ({sum(e['class_at_alarm'] == 'road works' for e in gone)} road works, "
                         f"{sum(e['class_at_alarm'] == 'recurring congestion' for e in gone)} recurring), of which "
                         f"{sum(e['collision_any_rule'] for e in gone)} did have a logged collision by either rule")
    w("")
    w("Dropped from the alerts: " + "; ".join(drop_note) + ".\n")

    w("## 4. Unexplained, strong: nothing logged nearby when the alarm came out\n")
    us = explain.summary(A["merged"], {}, t_new)["unexplained_strong"]
    strong = [e for e in A["merged"] if e["strong"] and e["time"] <= settled]
    w(f"Of {len(strong)} settled events of the monthly level or stricter (all tiers merged), "
      f"{sum(e['unexplained_strong'] for e in strong)} had no explanation when they came out. "
      f"{us['events']} of those are at least 90 minutes old:\n")
    if us["events"]:
        w(f"- an incident was logged later under the wide rule for {us['incident_logged_later']} of {us['events']} "
          f"({pct(us['incident_logged_later'], us['events'])}), {us['collision_logged_later']} of them collisions"
          + (f"; median {us['minutes_to_entry_median']:.0f} minutes from the alarm to that entry"
             if us["minutes_to_entry_median"] is not None else "") + f"; {us['followed_nearby']} under its 3 km part alone;")
        w(f"- an incident was logged at the place (within 800 m, same route and direction, within 60 minutes) for "
          f"{us['followed_at_place']} of {us['events']}, {us['collision_at_place']} of them collisions;")
        w(f"- nothing was logged and traffic recovered for {us['recovered_without_a_log']} "
          f"({pct(us['recovered_without_a_log'], us['events'])});")
        w(f"- nothing was logged and traffic was still slow after 90 minutes for {us['still_slow_without_a_log']}.")
    w("\nThe wide rule is the near rule or the head rule, with the log entry between 10 and 90 minutes after the event. "
      "The minutes are the time to the next entry under that rule; they are not a lead over the first call, and no "
      "chance level is taken here (the live page shows one). On the 2024 archive 2.9% of such alarms were followed at "
      "the place within 60 minutes, against 1.6% at the same place and clock on other weeks.\n")

    w("## 5. False-alarm rates, and the budget tracker\n")
    w("False alarm (the scoreboard's rule, unchanged): a single-station alarm with no incident of any type within 3 km "
      "and 90 minutes; only alarms at least 90 minutes old; per scored station per day. \"Unexplained events\" is the "
      "new count: settled events of the tier with class unexplained, per station-day.\n")
    targets = {t["name"]: t.get("allowed_false_alarms_per_station_day") for t in det.M.tiers}
    w("| tier | thresholds | threshold | alarms | false alarms per station per day (target) | events | unexplained events per station per day | collisions found |")
    w("|---|---|---|---|---|---|---|---|")
    rows = [("fixed", A, fixed_th)] + ([("tracker", B, {**fixed_th, **tracked["thresholds"]})] if B else [])
    verdict = []
    for t in tiers:
        for name, V, th in rows:
            x = V["scoreboard"]["tiers"][t]
            fa, sd = x["false_alarms"], V["scoreboard"]["station_days_settled"]
            L = S(V["per_tier"][t])
            un = sum(e["class"] == "unexplained" for e in L)
            w(f"| {t} | {name} | {th[t]:.3f} | {x['alarms']:,} | "
              f"{fa['per_station_day']:.3f} ({fa['false']} of {fa['settled_alarms']} settled alarms; target "
              f"{targets[t] if targets[t] is not None else 'none'}) | {len(L)} | {un / sd:.3f} ({un} events) | "
              f"{x['found']['found']} of {x['found']['in_range']} |")
        if B and t in budget:
            a, b = A["scoreboard"]["tiers"][t]["false_alarms"]["per_station_day"], B["scoreboard"]["tiers"][t]["false_alarms"]["per_station_day"]
            verdict.append((t, a, b, targets[t], A["scoreboard"]["tiers"][t]["found"]["found"], B["scoreboard"]["tiers"][t]["found"]["found"]))
    w("")
    if tracked:
        w(f"Tracker thresholds: the (1 - share) quantile of {tracked['scores']:,} scores of {', '.join(tracked['days'])} "
          "(archive days scored with the same model; 29 December was not in the archive yet). Shares per level come from "
          "the days the model's thresholds were set on (`model/manifest.json`, `budget_share`).\n")
        nearer = [abs(b - g) < abs(a - g) for _, a, b, g, _, _ in verdict]
        for (t, a, b, g, fa_, fb_), ok in zip(verdict, nearer):
            w(f"- {t}: {a:.3f} fixed, {b:.3f} tracked, target {g}: the tracker is {'nearer to' if ok else 'further from'} the target; "
              f"collisions found {fa_} fixed, {fb_} tracked.")
        w("")
        w(f"**Tracker nearer to the target at {sum(nearer)} of {len(nearer)} levels.**\n")
    else:
        w("The budget tracker had fewer than 4 days of score history; it was not replayed.\n")

    if B:
        class_table(B, "Classes with the tracker's thresholds")
    return "\n".join(o), {"tracked": tracked, "verdict": verdict, "A": A, "B": B, "settled": settled, "us": us,
                          "signs_from": sign_from, "closures_in_place": len(in_place)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archive")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "fusion_replay.md"))
    a = ap.parse_args()
    text, _ = report(a.archive)
    write_text(a.out, text + "\n")
    print(text)


if __name__ == "__main__":
    main()
