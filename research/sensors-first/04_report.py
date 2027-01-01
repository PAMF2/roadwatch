"""Write results.md from work/*.json (numbers) and the hand-written readings of the 30 cases below.

  python 04_report.py
"""
import json
import os

import numpy as np
from scipy.stats import beta

from lib import OUT, ROOT, read_json, write_text

LV = ("day", "week", "month", "p70", "p80", "p90", "pc")
NAME = {"day": "day", "week": "week", "month": "month", "p70": "p70", "p80": "p80", "p90": "p90", "pc": "pc (strictest)",
        "op": "op (frozen on November)", "op_wide": "op_wide"}
SP = {"nov": "November", "dec": "December"}

# (entry, rule class, what the series shows, call)  -- read one by one from work/cases_dec.md; the date, time,
# route and sensor of each case are left out of the published file (they would name entries of the dispatch log)
CASES = [
    ("hazard +25 min, 0.4 km down", "no slowdown", "station was leaving a queue (36 -> 47 mph, usual 55); alarm on the wobble of the recovery; free flow when the hazard is logged", "coincidence"),
    ("hit and run +47, 0.2 km up", "inside queue, logged farther on", "morning queue arriving early and hard (64 -> 22) at both stations; an incident was already logged farther down; the hit and run comes 47 min into the queue", "crash inside a queue"),
    ("defective signals +15, 0.6 km down", "no slowdown", "speed stuck at 15 mph for 90 min, occupancy drops to 0: stuck values in the usual queue", "sensor fault"),
    ("collision +59, 0.6 km down", "at the tail", "slow (21-34 against usual 48) for the whole 90 min, from before the alarm; downstream stuck at 20; collision logged an hour later", "crash inside a queue"),
    ("traffic break +12, 0.4 km down", "head, standing", "15 mph under usual for over an hour, downstream free; back to 60 mph half an hour after the traffic break", "same event likely"),
    ("hazard +55, 0.5 km down", "no slowdown", "alarm station falls 44 -> 28 for 50 min; the two stations just past the entry stay at 54-58: the slow stretch ends at the entry's place (the rule takes the station 0.2 km past the entry as 'upstream' and misses it)", "same event likely"),
    ("collision +6, 0.7 km up", "head, standing", "station upstream of the entry at 18-22 mph (usual 44) from 30 min before; alarm station past it faster than usual; queue standing long before the call", "same place, cause or result unclear"),
    ("animal +12, 0.2 km up", "inside queue, logged farther on", "stop and go at 5-12 mph where usual is 12: the daily queue", "coincidence"),
    ("collision +30, 0.7 km up (log open 2 h)", "inside queue, nothing logged", "station upstream of the entry collapses 64 -> 9 mph from 10 min before the alarm; alarm station past the entry only 61 -> 46; fresh blockage at the entry's place (the rule calls the 46 'slow')", "same event likely"),
    ("hazard +31, 0.8 km up", "no slowdown", "60-64 mph against usual 67, occupancy jumping between 0 and 10: nothing", "coincidence"),
    ("collision +29, 0.1 km up", "no slowdown", "42 mph where usual is 34: faster than usual", "coincidence"),
    ("collision +7, 0.3 km down", "head, fresh", "66 -> 28 -> 10 mph, occupancy 5 -> 50, downstream free at 52; starts 15 min before the log", "same event likely"),
    ("collision +26, 0.3 km down", "inside queue, logged farther on", "speed jumping 19-51 for an hour, downstream at 4-8 mph since before; an animal hazard was logged there earlier", "crash inside a queue"),
    ("hazard +17, 0.1 km up", "no slowdown", "59-64 mph, as usual", "coincidence"),
    ("collision +15, 0.5 km down", "no slowdown", "rush-hour queue clearing early: 24 -> 33 -> 46 where usual is 25; alarm on the recovery", "coincidence"),
    ("hazard +43, 0.5 km down", "no slowdown", "58 against usual 64: a small dip", "coincidence"),
    ("collision +19, 0.4 km down (log open 80 min)", "head, fresh", "60 -> 27 mph from 20 min before the alarm, downstream free at 67; speed is already recovering when the collision is logged", "same place, cause or result unclear"),
    ("closure +9, 0.7 km down", "head, fresh", "three stations drop together 59 -> 30 (one to 14) for 15 min and recover: traffic held for a short closure at night", "same event likely"),
    ("hazard +16, 0.4 km down", "no slowdown", "second wave of a midday slowdown passing both stations (64 -> 41), already slow 30 min before", "coincidence"),
    ("collision +18, 0.8 km down (log open 0 min)", "at the tail", "alarm as an unlogged queue dissolves (11 -> 36 -> 55 mph); free flow when the collision is logged", "coincidence"),
    ("collision +18, 0.5 km up", "inside queue, nothing logged", "both stations slow from 30 min before (37-40, usual 58); upstream gets worse after the collision (26 -> 14)", "crash inside a queue"),
    ("hazard +9, 0.3 km up", "no slowdown", "44 against usual 48; nothing", "coincidence"),
    ("collision +55, 0.5 km up", "head, fresh", "rush hour: station before the entry at 19-31 (usual 49) for an hour before the collision; alarm station past it at usual speed", "same place, cause or result unclear"),
    ("hazard +15, 0.3 km down", "no slowdown", "speed 18 and occupancy 27 without change for 90 min, neighbours flat at 16: stuck or filled-in values", "sensor fault"),
    ("hit and run +28, 0.1 km up", "head, standing", "evening queue lasting longer than usual and clearing at the alarm (14 -> 33), then stuck values", "coincidence"),
    ("hazard +29, 0.2 km down", "no slowdown", "speed 14 and occupancy 41 without change for 90 min: stuck values", "sensor fault"),
    ("hazard +34, 0.1 km down (log open 0 min)", "head, standing", "7-10 mph against usual 58 for more than 90 min, from 30 min before; next station 2 km on nearly free; Friday before Christmas", "same place, cause or result unclear"),
    ("hazard +57, 0.1 km down", "no slowdown", "59 mph where usual is 30 at the alarm; speed falls only 25 min later", "coincidence"),
    ("hazard +27, 0.2 km up", "no slowdown", "56 -> 25 mph in 20 min (usual 42), the next station follows 20 min later; hazard logged as speeds bottom", "same event likely"),
    ("hit and run +14, 0.4 km down (log open 63 min)", "no slowdown", "57-65 mph at the alarm; both stations fall only after the hit and run is logged", "coincidence"),
]


def pc(x, d=1):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def rng(v, d=1):
    return f"{100 * v[0]:.{d}f} to {100 * v[1]:.{d}f}"


def sh(v, d=1):
    return f"{pc(v[0], d)} ({rng(v[1:], d)})"


def num(v, d=1):
    return f"{v[0]:.{d}f} ({v[1]:.{d}f} to {v[2]:.{d}f})"


def exact(k, n):
    if n == 0:
        return "n/a"
    lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(0.975, k + 1, n - k)
    return f"{100 * lo:.1f} to {100 * hi:.1f}"


def lift(x):
    if not np.isfinite(x["lift"]):
        return "n/a"
    return f"{x['lift']:.1f} ({x['lift_ci'][0]:.1f} to {x['lift_ci'][1]:.1f})"


def base(f, b):
    if b not in f:
        return "n/a | n/a | n/a"
    x = f[b]
    return f"{pc(x['base'])} | {100 * x['diff']:+.1f} ({100 * x['diff_ci'][0]:+.1f} to {100 * x['diff_ci'][1]:+.1f}) | {lift(x)}"


def follow_table(M, kind, H, levels=LV + ("op",)):
    L = ["| span | level | silent alarms | followed | share (95%) | exact interval | chance A: other weeks | difference, points | lift | "
         "chance B: equally slow, not flagged | difference, points | lift |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for sp in ("nov", "dec"):
        for lv in levels:
            f = M[sp]["levels"][lv]["follow"][kind][str(H)]
            L.append(f"| {SP[sp]} | {NAME[lv]} | {f['n']} | {f['followed']} | {sh(f['share'])} | {exact(f['followed'], f['n'])} | "
                     f"{base(f, 'A')} | {base(f, 'B')} |")
    return "\n".join(L)


def main():
    M = {sp: read_json(os.path.join(OUT, f"meas_{sp}.json")) for sp in ("nov", "dec")}
    S = {sp: read_json(os.path.join(OUT, f"split_{sp}.json")) for sp in ("nov", "dec")}
    live = read_json(os.path.join(OUT, "live.json"))
    fz = read_json(os.path.join(ROOT, "frozen_first.json"))
    grid = read_json(os.path.join(OUT, "grid_nov.json"))
    R = []
    A = R.append
    dm = M["dec"]["levels"]["month"]
    nm_ = M["nov"]["levels"]["month"]
    f60, c60 = dm["follow"]["any"]["60"], dm["follow"]["collision"]["60"]

    A("# Alarms that fire while the log is silent: results\n")
    A("Plan: `plan.md` (written before any number; one dated addition before December was computed). "
      "Numbers: `work/meas_nov.json`, `work/meas_dec.json`, `work/split_*.json`, `work/live.json`; this file is written "
      "by `04_report.py` from them. Every interval is 95%, from 2,000 resamples of whole days, unless marked "
      "\"exact\" (binomial, alarms counted as independent; given because a resample of days cannot move a count of 0).\n")
    A("## Short answer\n")
    A(f"- **The log is almost always first.** At the strict levels 72% to 92% of alarms already have an entry within "
      f"3 km when they fire. What is left silent in December 2024: **{dm['silent_day'][0]:.0f} alarms a day** at the month "
      f"level ({pc(dm['silent_share'][0], 0)} of that level), "
      f"{M['dec']['levels']['p70']['silent_day'][0]:.1f} a day at p70, about 1 a day at p80 and p90, "
      f"{M['dec']['levels']['pc']['silent_day'][0]:.1f} a day at the strictest level (8 districts).")
    A(f"- **Few silent alarms are followed.** Month level, December: an entry of any type within 800 m on the same "
      f"route and direction in the next 60 minutes for **{sh(f60['share'])}** of silent alarms "
      f"({f60['followed']} of {f60['n']}); a collision for {sh(c60['share'])}.")
    A(f"- **That is above chance, by about one point.** Same station and clock on other weeks: {pc(f60['A']['base'])}; "
      f"difference {100 * f60['A']['diff']:+.1f} points ({100 * f60['A']['diff_ci'][0]:+.1f} to {100 * f60['A']['diff_ci'][1]:+.1f}), "
      f"lift {lift(f60['A'])}. Equally slow moments the model did not flag: {pc(f60['B']['base'])}; difference "
      f"{100 * f60['B']['diff']:+.1f} ({100 * f60['B']['diff_ci'][0]:+.1f} to {100 * f60['B']['diff_ci'][1]:+.1f}), lift {lift(f60['B'])}. "
      f"For collisions: lift {lift(c60['A'])} over other weeks, {lift(c60['B'])} over equally slow moments (not separable from 1).")
    p7 = M["dec"]["levels"]["p70"]["follow"]["any"]["60"]
    A(f"- **No level comes near one half.** Best of 142 settings on November: 11.8% (8 of 68). Frozen and applied to "
      f"December: **0 of 43** (exact interval 0 to 8.2%). The strictest level: 2 of 18 in November, 0 of 7 in December. "
      f"The level with the clearest excess is p70: {sh(p7['share'])} followed in December against {pc(p7['A']['base'])} "
      f"and {pc(p7['B']['base'])} by chance, 6.8 silent alarms a day, so **about one followed silent alarm every "
      f"two to three days statewide**, median {M['dec']['levels']['p70']['lead']['60']['q'][1]:.0f} minutes from the alarm to that entry in the archive (not a lead over the first call).")
    A("- **Verdict.** There is no class of alerts where the sensors are reliably first. A silent strong alarm is "
      "followed by an entry at its place 3 to 6 times in 100; chance gives 1 to 2 (section 2). The excess is real and small. "
      "By the rule fixed in the plan this is a null at the month level (the excess is clear but the lift is under 2) "
      "and a measurable but unusable signal at p70 (lift well over 2, 6% followed).\n")

    A("## 1. Silent alarms: how many, what share\n")
    A("Silent = no entry of any type within 3 km on any road from 90 minutes before the alarm to 5 minutes after. "
      "Alarm = alarm event (neighbouring stations merged).\n")
    A("| span | level | setting | alarms a day | silent a day | silent share of the level |\n|---|---|---|---|---|---|")
    for sp in ("nov", "dec"):
        for lv in LV + ("op",):
            e = M[sp]["levels"][lv]
            s = e["setting"]
            dd = lambda v: 0 if v >= 100 else (1 if v >= 10 else 2)
            A(f"| {SP[sp]} | {NAME[lv]} | score >= {s['th']:.2f}, {s['k']} step(s), {s['conf']} | "
              f"{num(e['events_day'], dd(e['events_day'][0]))} | {num(e['silent_day'], dd(e['silent_day'][0]))} | "
              f"{sh(e['silent_share'])} |")
    A("\nThe looser the level, the more of its alarms are silent (73% at the day level, 18% at p80): loose alarms fire "
      "on ordinary traffic where nothing is ever logged.\n")
    A("**Minutes of grace after the alarm (0, 5, 10).** Month level, share followed within 60 minutes (any type), "
      "with chance A beside it:\n")
    A("| span | grace | silent alarms | followed | share | chance A | difference (95%) |\n|---|---|---|---|---|---|---|")
    for sp in ("nov", "dec"):
        for G in ("0", "5", "10"):
            e = M[sp]["levels"]["month"] if G == "5" else M[sp]["grace"]["month"][G]
            f = e["follow"]["any"]["60"]
            A(f"| {SP[sp]} | {G} min | {e['silent']} | {f['followed']} | {sh(f['share'])} | {pc(f['A']['base'])} | "
              f"{100 * f['A']['diff']:+.1f} ({100 * f['A']['diff_ci'][0]:+.1f} to {100 * f['A']['diff_ci'][1]:+.1f}) |")
    A("\nWith no grace the share is higher (entries written in the 5 minutes after the alarm count as 'followed'); with "
      "10 minutes it is lower. The excess over chance stays between about 1 and 2 points in every case. A quarter to a "
      "third of the alarms that count as followed with no grace owe it to an entry written within 10 minutes of the "
      "alarm, too soon to be of use. Five minutes is also what the product can know: its stored log shows an entry a "
      f"median of {live['log_seen_after_min']['q10_50_90'][1]:.0f} minutes after its logged minute "
      f"({live['log_seen_after_min']['q10_50_90'][0]:.0f} to {live['log_seen_after_min']['q10_50_90'][2]:.0f} for the "
      f"middle 80% of {live['log_seen_after_min']['entries']} entries).\n")

    A("## 2. What follows a silent alarm\n")
    cv = [M[sp]["levels"][lv]["controls"] for sp in M for lv in LV + ("op",)]
    sl = [M[sp]["levels"][lv]["silent"] for sp in M for lv in LV + ("op",)]
    A(f"Chance A = the same station and clock 1, 2 and 3 weeks before and after, where the log was silent too "
      f"(found for {pc(min(c['A_alarms'] / n for c, n in zip(cv, sl)), 0)} to 100% of silent alarms). Chance B = the same "
      f"station on another day of the month, speed over usual within 0.05 of the alarm's, log silent, model not flagging "
      f"(found for {pc(min(c['B_alarms'] / n for c, n in zip(cv, sl)), 0)} to {pc(max(c['B_alarms'] / n for c, n in zip(cv, sl)), 0)}). "
      f"Differences and lifts use the alarms that have a control, so they can differ slightly from share minus chance. "
      f"A lift is \"n/a\" when chance is 0 in the sample.\n")
    A("### Any type, within 60 minutes, 800 m, same route and direction\n")
    A(follow_table(M, "any", 60))
    A("\n### Collision, within 60 minutes\n")
    A(follow_table(M, "collision", 60))
    A("\nReading: at the day level a silent alarm is followed no more often than the same place and clock on another "
      "week in November (lift 1.1) and slightly more in December (1.3). From the week level up the excess is steady, "
      "about half a point to one point. Only p70 shows a lift clearly over 2 in both months against other weeks; "
      "against equally slow moments it holds in December and not in November. At p80, p90, pc and the frozen operating "
      "level December has no followed alarm at all.\n")
    A("### The two months together, strict levels (the levels were not chosen on this measure)\n")
    A("| level | silent alarms, Nov + Dec | followed within 60 min, any type | share | exact interval | collision | share | exact interval |\n|---|---|---|---|---|---|---|---|")
    for lv in ("p70", "p80", "p90", "pc"):
        n = sum(M[sp]["levels"][lv]["follow"]["any"]["60"]["n"] for sp in M)
        k = sum(M[sp]["levels"][lv]["follow"]["any"]["60"]["followed"] for sp in M)
        c = sum(M[sp]["levels"][lv]["follow"]["collision"]["60"]["followed"] for sp in M)
        A(f"| {NAME[lv]} | {n} | {k} | {pc(k / n)} | {exact(k, n)} | {c} | {pc(c / n)} | {exact(c, n)} |")
    A("\nEven the upper ends are far from one half.\n")
    A("### By window (month level and p70, any type)\n")
    A("| span | level | 15 min | 30 min | 60 min | 120 min | chance A at 15 / 30 / 60 / 120 |\n|---|---|---|---|---|---|---|")
    for sp in ("nov", "dec"):
        for lv in ("month", "p70"):
            f = M[sp]["levels"][lv]["follow"]["any"]
            A(f"| {SP[sp]} | {NAME[lv]} | " + " | ".join(sh(f[str(H)]["share"]) for H in (15, 30, 60, 120)) + " | " +
              " / ".join(pc(f[str(H)]["A"]["base"]) for H in (15, 30, 60, 120)) + " |")
    lf = lambda sp, H: M[sp]["levels"]["month"]["follow"]["any"][str(H)]["A"]["lift"]
    A(f"\nLift over other weeks at the month level, by window: November {lf('nov', 15):.1f} / {lf('nov', 30):.1f} / "
      f"{lf('nov', 60):.1f} / {lf('nov', 120):.1f}; December {lf('dec', 15):.1f} / {lf('dec', 30):.1f} / "
      f"{lf('dec', 60):.1f} / {lf('dec', 120):.1f}. What the alarm adds comes early and fades by two hours.\n")
    A("### By type (month level, within 60 minutes; an alarm can count in more than one)\n")
    A("| type | November: alarms followed | share | chance A | December: alarms followed | share | chance A |\n|---|---|---|---|---|---|---|")
    for g in ("collision", "hazard", "animal", "debris", "fire", "closure", "roadwork", "weather", "other"):
        a, b = nm_["follow"][g]["60"], dm["follow"][g]["60"]
        A(f"| {g} | {a['followed']} | {sh(a['share'], 2)} | {pc(a.get('A', {}).get('base'), 2)} | {b['followed']} | "
          f"{sh(b['share'], 2)} | {pc(b.get('A', {}).get('base'), 2)} |")
    A("\nCollisions and \"traffic hazard\" make up nearly all of it. **Stalled vehicle and debris cannot be given:** the "
      "2024 file has no such types; both are inside \"1125-Traffic Hazard\" and the detail text is not in the file. "
      "Fire, closure and roadwork after a silent alarm are too rare to tell from chance (0 to 4 alarms a month).\n")
    A("### Minutes from the alarm to the first entry\n")
    A("| span | level | followed within 60 min | quartile, median, quartile | median (95%) | followed within 120 min | quartile, median, quartile |\n|---|---|---|---|---|---|---|")
    for sp in ("nov", "dec"):
        for lv in ("day", "week", "month", "p70"):
            a, b = M[sp]["levels"][lv]["lead"]["60"], M[sp]["levels"][lv]["lead"]["120"]
            A(f"| {SP[sp]} | {NAME[lv]} | {a['n']} | {a['q'][0]:.0f}, {a['q'][1]:.0f}, {a['q'][2]:.0f} | "
              f"{a['median_ci'][0]:.0f} to {a['median_ci'][1]:.0f} | {b['n']} | {b['q'][0]:.0f}, {b['q'][1]:.0f}, {b['q'][2]:.0f} |")
    fd = live["feed_delay_min"]["q10_50_90"]
    A(f"\nAbout 25 minutes at the month level, about 20 at p70. A pure coincidence inside a 5-to-60-minute window would "
      f"have a median near 32; the day level shows exactly that (30 to 32). These are archive times: live, the "
      f"5-minute file reached the product a median of {fd[1]:.0f} minutes after the end of its interval "
      f"({fd[0]:.0f} to {fd[2]:.0f} for the middle 80% of {live['feed_delay_min']['fetched_live']} files fetched live), "
      f"which comes off the lead.\n")
    A("### Wider rule: 3 km on the same route, either direction (secondary; close to the product's)\n")
    A("| span | level | silent | followed within 60 | share | chance A | lift | chance B | lift | within 90: share | chance A |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for sp in ("nov", "dec"):
        for lv in ("month", "p70", "p80", "p90", "pc", "op_wide"):
            f, g = M[sp]["levels"][lv]["follow"]["wide_any"]["60"], M[sp]["levels"][lv]["follow"]["wide_any"]["90"]
            A(f"| {SP[sp]} | {NAME[lv]} | {f['n']} | {f['followed']} | {sh(f['share'])} | {pc(f['A']['base'])} | {lift(f['A'])} | "
              f"{pc(f['B']['base'])} | {lift(f['B'])} | {sh(g['share'])} | {pc(g['A']['base'])} |")
    A("\nWith 3 km and 90 minutes a fifth to two fifths of silent strong alarms are \"followed\", but so are 13% to 21% of "
      "the same places on other weeks. The rule is wide enough to catch an entry by chance; the excess is 3 to 4 points "
      "at the month level and not separable from 0 at the strictest levels in December.\n")
    A("### Road rule (added after November was seen; no verdict attached)\n")
    A("Road-silent = silent, and nothing on the same route and direction from 1 km upstream to 10 km downstream in the "
      "120 minutes before. Followed = an entry in that stretch afterwards.\n")
    A("| span | level | road-silent alarms | a day | followed within 60, any | share | chance A | lift | collision: share | chance A |\n|---|---|---|---|---|---|---|---|---|---|")
    for sp in ("nov", "dec"):
        for lv in ("month", "p70", "p80", "pc"):
            r = M[sp]["levels"][lv]["road"]
            f, c = r["any"]["60"], r["collision"]["60"]
            A(f"| {SP[sp]} | {NAME[lv]} | {r['road_silent']} | {r['road_silent_day'][0]:.1f} | {f['followed']} | "
              f"{sh(f['share']) if 'share' in f else 'n/a'} | {pc(f['A']['base']) if 'A' in f else 'n/a'} | "
              f"{lift(f['A']) if 'A' in f else 'n/a'} | {sh(c['share']) if 'share' in c else 'n/a'} | "
              f"{pc(c['A']['base']) if 'A' in c else 'n/a'} |")
    A("\nLooking 10 km down the road raises the share to 11-14% and the chance level to 8-9%: the same picture.\n")

    A("## 3. Same event or coincidence\n")
    A("Rule (plan section 6): the nearest measuring station on each side of the later entry, at the alarm step; slow = "
      "speed at most 80% of usual.\n")
    A("| class | November, month | December, month | November, p70 | December, p70 |\n|---|---|---|---|---|")
    names = list(S["nov"]["followed"]["month"]["classes"])
    for nm in names:
        row = [f"| {nm}"]
        for sp, lv in (("nov", "month"), ("dec", "month"), ("nov", "p70"), ("dec", "p70")):
            c = S[sp]["followed"][lv]["classes"][nm]
            row.append(f"{c['n']}: {sh(c['share'], 0)}")
        A(" | ".join(row) + " |")
    A("| **followed alarms** | " + " | ".join(str(S[sp]["followed"][lv]["n"]) for sp, lv in
                                               (("nov", "month"), ("dec", "month"), ("nov", "p70"), ("dec", "p70"))) + " |")
    hd = sum(S["dec"]["followed"]["month"]["classes"][k]["n"] for k in names[1:3])
    A(f"\n- **Head at the entry** (slow before it, free after it: what a blockage there looks like): "
      f"{hd} of {S['dec']['followed']['month']['n']} in December (27%), 24 of 102 in November (24%).")
    A("- **No slowdown at the entry's place at all: 45% to 48%.** The alarm fired on something else and an entry "
      "happened to come.")
    A("- Inside a queue or at its tail: a quarter. The later entry is a crash or a hazard in traffic that was already "
      "queued; in 5% the queue belongs to an incident already logged 3 to 15 km farther on.")
    A("- At p70 the followed alarms are few (13 and 12); in December 6 of the 12 have a fresh head at the entry, "
      "in November 3 of 13.")
    n60 = nm_["follow"]["any"]["60"]
    ex = [1 - x["base"] / x["share"] for x in (f60["A"], f60["B"], n60["A"], n60["B"])]
    A(f"- Rule-free check: chance alone accounts for {pc(f60['A']['base'] / f60['A']['share'], 0)} (other weeks) to "
      f"{pc(f60['B']['base'] / f60['B']['share'], 0)} (equally slow) of the followed alarms in December, "
      f"{pc(n60['A']['base'] / n60['A']['share'], 0)} to {pc(n60['B']['base'] / n60['B']['share'], 0)} in November. "
      f"So the part that can be the same event is {pc(min(ex), 0)} to {pc(max(ex), 0)} of the followed alarms.\n")
    A("### 30 cases read one by one (month level, December, seed 1; the series, and the date, place and sensor of each case, are not published: they would name entries of the dispatch log)\n")
    A("| # | later entry | rule class | what the series shows | reading |\n|---|---|---|---|---|")
    for i, c in enumerate(CASES, 1):
        A(f"| {i} | {c[0]} | {c[1]} | {c[2]} | **{c[3]}** |")
    tally = {}
    for c in CASES:
        tally[c[3]] = tally.get(c[3], 0) + 1
    A("\n| reading by eye | cases of 30 |\n|---|---|")
    for k, v in sorted(tally.items(), key=lambda kv: -kv[1]):
        A(f"| {k} | {v} |")
    A("\nSix of 30 (20%) look like the event the sensors saw first, four more share the place but the queue was standing "
      "long before the call (a crash in the queue, or a late call: the data cannot say), four are crashes inside a queue "
      "that started elsewhere, thirteen are plain coincidences (no slowdown, an alarm on a recovery, the daily queue) and "
      "three are stuck sensors. The mechanical rule and the eye agree on the share (a quarter) but not always on the "
      "case: of the 8 cases the rule calls \"head at the entry\" 3 read as the same event and 4 as unclear; 3 cases it "
      "calls otherwise read as the same event (a station just past the entry taken as its upstream side; the 80% cut applied at the single alarm step).\n")
    A(f"Put together: of {dm['silent_day'][0]:.0f} silent month-level alarms a day, about 3 are followed within the hour, "
      f"and **about 1 a day statewide, or fewer, is an event the sensors had first**.\n")

    A("## 4. The silent alarms that are never followed\n")
    A("Never followed = no entry of any type within 800 m on the same route and direction in the next 120 minutes: "
      "94% to 95% of silent alarms at the month level. First rule that applies (plan section 6):\n")
    A("| class | November, month | December, month | December, p70 | Nov + Dec, pc (strictest) |\n|---|---|---|---|---|")
    nn = list(S["nov"]["never"]["month"]["classes"])
    for nm in nn:
        pcn = S["nov"]["never"]["pc"]["classes"][nm]["n"] + S["dec"]["never"]["pc"]["classes"][nm]["n"]
        A(f"| {nm} | {sh(S['nov']['never']['month']['classes'][nm]['share'])} | {sh(S['dec']['never']['month']['classes'][nm]['share'])} | "
          f"{sh(S['dec']['never']['p70']['classes'][nm]['share'])} | {pcn} of {S['nov']['never']['pc']['n'] + S['dec']['never']['pc']['n']} |")
    A(f"| **alarms** | {S['nov']['never']['month']['n']} | {S['dec']['never']['month']['n']} | {S['dec']['never']['p70']['n']} | "
      f"{S['nov']['never']['pc']['n'] + S['dec']['never']['pc']['n']} |")
    le = S["dec"]["never"]["month"]["logged_elsewhere"]
    A("\nInside \"logged, but not at this place\" (December, month level; description added later), as a share of all "
      "never-followed alarms:\n")
    for k, v in le.items():
        A(f"- {k}: {v['n']} ({pc(v['share_of_never'])})")
    sus = S["dec"]["never"]["month"]["classes"]["sustained slowdown starting here, nothing logged"]
    A(f"\nReading:\n\n- **Half have a log entry, just not here.** For 27% an incident was already logged farther down the "
      f"same road before the alarm: the station was in the queue of that incident, which the log had first. The silence radius of "
      f"3 km is shorter than a queue.\n- **A fifth are the tail of usual congestion** (the same slowness at that clock in "
      f"earlier weeks, or a queue already standing at the next station).\n- 8% are brief dips gone within 15 minutes; 8% "
      f"fall at a moment when the whole district is unusually slow or a weather entry is near (proxy only: there is no "
      f"weather data here).\n- Roadwork or a closure is in the log near 3% to 4%. **The 2024 file has no lane-closure "
      f"field**, so roadwork the patrol did not log is inside the other classes.\n- Sensor faults by these rules: 3% "
      f"(one station alone 2.3%, flat or impossible values 0.7%); the 30 cases suggest stuck values are more common "
      f"than the rule catches.\n- **{sus['n']} alarms in December ({sh(sus['share'])}; about "
      f"{sus['n'] / 31:.0f} a day) are a sustained slowdown that starts at the station with a free road ahead and no "
      f"entry within 3 km for two hours after, nor on the 15 km of road ahead.** These look like events the log never "
      f"got. Whether they are cannot be checked with these data.\n")

    A("## 5. Operating point for the product\n")
    ok = [r for r in grid if r["silent"] >= 30]
    best = sorted(ok, key=lambda r: -r["share"])[:3]
    A(f"Rule (plan section 7): on November, among settings with at least 30 silent alarms, the one where at least half "
      f"are followed within 60 minutes. **No setting qualifies.** Of {len(grid)} settings ({len(ok)} with 30 or more "
      f"silent alarms) the three highest November shares are " +
      "; ".join(f"{pc(r['share'])} ({r['followed']} of {r['silent']}; score >= {r['th']:.2f}, k = {r['k']}, {r['conf']})" for r in best) +
      ". The first was frozen as the operating level before December was computed.\n")
    A("| level | span | alarms a day | silent a day | followed within 60, any | share | exact interval | collision | chance A | chance B | wide rule (3 km), share | median minutes to the entry |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
    for lv in ("op", "pc", "p70"):
        for sp in ("nov", "dec"):
            e = M[sp]["levels"][lv]
            f, c, w = e["follow"]["any"]["60"], e["follow"]["collision"]["60"], e["follow"]["wide_any"]["60"]
            ld = e["lead"]["60"]
            A(f"| {NAME[lv]} | {SP[sp]}{' (chosen here)' if lv == 'op' and sp == 'nov' else ''} | {num(e['events_day'])} | {num(e['silent_day'], 2)} | "
              f"{f['followed']} of {f['n']} | {sh(f['share'])} | {exact(f['followed'], f['n'])} | {c['followed']} ({pc(c['share'][0])}) | "
              f"{pc(f['A']['base'])} | {pc(f['B']['base']) if 'B' in f else 'n/a'} | {sh(w['share'])} | "
              f"{(str(int(ld['q'][1])) + ' min') if ld['n'] else 'none followed'} |")
    A("\nThe November share of the chosen setting was the best of many and did not repeat: 8 of 68, then 0 of 43. "
      "The strictest level has a silent alarm every two to four days and 2 followed in two months. p70 is the only level "
      "with enough silent alarms to measure and a steady share (5.4% and 5.7%).\n")

    A("## 6. 2026 live check (description only)\n")
    st = live["tiers"]["strong (confirmed or month)"]
    co = live["control_other_stations"]
    own = live["product_unexplained_strong"]
    A(f"Stored alarms: {live['alarms_from']} to {live['alarms_to']} ({live['hours_of_alarms']:.0f} hours, "
      f"{live['station_alarms']} station alarms); stored log from 29 Dec 07:00, {live['entries_in_log']} entries, of which "
      f"{live['entries_with_route']} carry a route and {live['entries_with_direction']} a direction (an entry without a "
      f"route cannot satisfy the 800 m same-route rule; \"any road\" is given beside). Events rebuilt with the product's "
      f"merging rule. Files read {__import__('time').strftime('%Y-%m-%d %H:%M', __import__('time').localtime(os.path.getmtime(os.path.join(OUT, 'live.json'))))} "
      f"machine clock (UTC-4); the product keeps collecting. Intervals here are exact binomial over events of two "
      f"stormy days: description, not a test.\n")
    A("| tier | events | a day | silent (this study's rule) | silent a day | followed 60 min, 800 m same route and direction | 800 m any road | 3 km same route, 60 min | 3 km same route, 90 min |\n|---|---|---|---|---|---|---|---|---|")
    for nm, t in live["tiers"].items():
        A(f"| {nm} | {t['events']} | {t['events_per_day']:.0f} | {t['silent']} ({pc(t['silent_share'][0], 0)}) | {t['silent_per_day']:.0f} | "
          f"{t['main_60']['followed']}: {sh(t['main_60']['share'])} | {t['anyroad_60']['followed']}: {sh(t['anyroad_60']['share'])} | "
          f"{t['wide_60']['followed']}: {sh(t['wide_60']['share'])} | {t['wide_90']['followed']}: {sh(t['wide_90']['share'])} |")
    A(f"\nControl, other stations at the same minutes (no alarm in the hour before, log silent; {co['main_60']['moments']} "
      f"station-moments at {co['alarm_times']} alarm times): followed within 60 minutes {pc(co['main_60']['share_pooled'])} "
      f"(800 m same route and direction), {pc(co['wide_60']['share_pooled'])} (3 km same route), "
      f"{pc(co['wide_90']['share_pooled'])} within 90 minutes. This control keeps the clock and the storm but not the "
      f"place; busy places alarm more and are logged more, so it flatters the alarms.\n")
    A(f"Strong tier, silent: {st['main_60']['followed']} of {st['silent_settled']} followed at the place within 60 minutes "
      f"({pc(st['main_60']['share'][0])}; control {pc(co['main_60']['share_pooled'])}); lead of the "
      f"{st['lead_wide_90']['n']} followed under the 3 km, 90-minute rule: median {st['lead_wide_90']['q'][1]:.0f} minutes "
      f"(quartiles {st['lead_wide_90']['q'][0]:.0f} and {st['lead_wide_90']['q'][2]:.0f}). At the place this is the "
      f"order of 2024 (2.9%); under the wide rule it is higher than 2024 (35% against 19% at 90 minutes), and so is the "
      f"gap to its control, on two days of storm.\n")
    ss = own["stored_summary"]
    A(f"**The product's own stored tier** (`events.json`, built {own['built']}, last 24 hours): {ss['events']} "
      f"\"unexplained, strong\" events, {ss['incident_logged_later']} with an incident logged later, "
      f"{ss['collision_logged_later']} of them collisions, median {ss['minutes_of_lead_median']} minutes "
      f"(the count that prompted this study, 13 of 29 with a median of 44 minutes, is presumably an earlier build of the same file). "
      f"The {own['settled']} such events in the file under this study's rules: {own['silent_by_this_study']} are silent "
      f"(the others had an entry within 3 km in the 90 minutes before, on another road or older than the product's 30 "
      f"minutes); an entry within 800 m on the same route and direction "
      f"within 60 minutes: **{own['all_main_60']['followed']}**; within 90 minutes: {own['all_main_90']['followed']}; "
      f"within 3 km on the same route within 90 minutes: {own['all_wide_90']['followed']} "
      f"({pc(own['all_wide_90']['share'][0], 0)}). The product's 16 come from its wider rules: "
      f"{own['product_later_by_rule']['near']} by \"3 km, same route\" and {own['product_later_by_rule']['head']} by "
      f"\"up to 10 km downstream of the queue head\", median distance {own['product_later_km_median']} km, up to 90 "
      f"minutes later. Other stations at the same minutes reach {pc(co['wide_90']['share_pooled'], 0)} under the 3 km, "
      f"90-minute rule without any alarm. So **the product's \"half are logged later\" rests on the width of its rule: "
      f"at the place itself, within the hour, none of the {own['settled']} was followed**.\n")
    # days needed
    def need(p1, p0, m):
        return 7.84 * (p1 * (1 - p1) + p0 * (1 - p0) / m) / (p1 - p0) ** 2
    m_ = dm["controls"]["A_moments"] / dm["controls"]["A_alarms"]
    n_main = need(f60["A"]["share"], f60["A"]["base"], m_)
    w60 = dm["follow"]["wide_any"]["60"]
    n_wide = need(w60["A"]["share"], w60["A"]["base"], m_)
    per_day = st["silent_per_day"]
    A(f"**Days needed for a real test.** With the 2024 sizes at the month level ({pc(f60['A']['share'])} against "
      f"{pc(f60['A']['base'])} at the place; {pc(w60['A']['share'])} against {pc(w60['A']['base'])} under the 3 km rule), "
      f"{m_:.1f} other-week moments per alarm and day-to-day scatter no larger than binomial (true in 2024), an excess "
      f"is shown with 80% power by about **{n_main:,.0f} silent strong alarms** at the place, or {n_wide:,.0f} under the "
      f"3 km rule. At the {per_day:.0f} silent strong alarms a day seen so far that is **{n_main / per_day:.0f} days of "
      f"alarms** ({n_wide / per_day:.0f} for the 3 km rule). The other-week baseline also needs the log (and the alarms) "
      f"stored without gaps for 3 weeks before the first tested alarm: **about 7 weeks from 29 December**, so "
      f"mid-February 2027, if only earlier weeks are used. Two days, both in a storm, test nothing.\n")

    A("## 7. Against the rule fixed in the plan (December, month level, 60 minutes)\n")
    A("| | any type | collision |\n|---|---|---|")
    A(f"| R1: difference over other weeks excludes 0 **and** lift at least 2 | difference {100 * f60['A']['diff']:+.1f} "
      f"({100 * f60['A']['diff_ci'][0]:+.1f} to {100 * f60['A']['diff_ci'][1]:+.1f}): yes; lift {lift(f60['A'])}: **under 2. Not met** | "
      f"difference {100 * c60['A']['diff']:+.1f} ({100 * c60['A']['diff_ci'][0]:+.1f} to {100 * c60['A']['diff_ci'][1]:+.1f}); lift {lift(c60['A'])}: **not met** |")
    A(f"| R2: difference over equally slow, not flagged, excludes 0 | {100 * f60['B']['diff']:+.1f} "
      f"({100 * f60['B']['diff_ci'][0]:+.1f} to {100 * f60['B']['diff_ci'][1]:+.1f}): met | {100 * c60['B']['diff']:+.1f} "
      f"({100 * c60['B']['diff_ci'][0]:+.1f} to {100 * c60['B']['diff_ci'][1]:+.1f}): **not met** |")
    A("| R3: a level frozen on November with at least half followed in December | 0 of 43: **not met** | 0 of 43: **not met** |")
    p7c = M["dec"]["levels"]["p70"]["follow"]["collision"]["60"]
    A(f"\nBy the plan's wording the month level is a **null** (R1 fails on the size of the lift, not on its existence). "
      f"At p70 R1 and R2 hold in December for any type (lift {lift(p7['A'])} and {lift(p7['B'])}) and for collisions "
      f"(lift {lift(p7c['A'])} and {lift(p7c['B'])}); in November R1 holds and R2 does not "
      f"(difference over equally slow moments +1.9, -1.5 to +5.7). R3 fails everywhere, by a wide margin.\n")

    A("## 8. What could not be measured\n")
    A("- **Whether a never-followed alarm was a real event.** The log is the only truth here and it misses events. "
      "About 4 silent month-level alarms a day look like one (section 4). Cameras could settle it; the archive has none.\n"
      "- **Stalled vehicle and debris** as separate types: not in the 2024 file.\n"
      "- **Roadwork from lane closures**: the 2024 set has no lane-closure field; only what the patrol logged.\n"
      "- **Weather**: no weather data on this machine; only a proxy (weather entries in the log, district-wide slowness).\n"
      "- **The strictest levels with any precision**: 7 to 35 silent alarms a month. March to August 2024 exist as sensor "
      "files but were not scored (three hours of a shared machine; no verdict could change: the upper ends of the "
      "intervals are already far under one half).\n"
      "- **The moment of the event.** The logged minute is the call. An alarm 10 minutes before the entry may be the "
      "event's true start or a slow call.\n"
      "- **Live lead.** Archive values are taken as known 5 minutes after their stamp; live they came a median of "
      f"{fd[1]:.0f} minutes later.\n"
      "- **2026**: two days of alarms, both stormy; no other-week baseline possible yet.\n"
      "- **District 11** (San Diego) is not in the 2024 set; December 2024 had been opened once by the earlier study "
      "for other measures.\n")
    A("## 9. Files\n")
    A("`plan.md`, `frozen_first.json` (levels and the operating level, written by the November run), `lib.py`, "
      "`01_measure.py` (sections 1, 2, 5), `02_split.py` (sections 3, 4), `03_live.py` (section 6), `04_report.py`, "
      "`work/` (per-alarm tables `al_<span>_<level>.npz`, `grid_nov.json`, `cases_nov.md`, `cases_dec.md`), "
      "`handover.md`, `STATE.md`.\n")
    write_text(os.path.join(ROOT, "results.md"), "\n".join(R))
    print("written", len("\n".join(R)), "characters")


if __name__ == "__main__":
    main()
