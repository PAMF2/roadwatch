# Handover: "sensors first: nothing logged yet" in the product

Source of every number: `results.md` (2024: detector GB of `../2024-dispatch-log`, levels fixed on November,
reported on December; 8 districts). Nothing in `roadwatch` was changed or run by this study.

## 1. What the study allows the product to say

- A strong alarm with **nothing in the log within 3 km in the 90 minutes before** is not a rare thing: 48% of
  the month-level alarm events in 2024 (100 a day); 30% of the product's strong events in its first 33 hours
  (57 a day).
- **3 in 100** of them get a log entry at that place (800 m, same route and direction) within the next hour.
  The same place and clock on other weeks: 2 in 100. Within 3 km on the route: 14 in 100 against 10.
- Minutes from the alarm to that entry: median 25 in the archive (quartiles 14 and 37); live, take off the
  feed delay (median 7 minutes after the end of the 5-minute interval in the stored files).
- No level, however strict, gets near "more likely than not". The label must therefore **not** promise an
  incident. It can say that nothing is logged and how often something follows.

## 2. How `explain.py` would show it

Today: `class_at_alarm == "unexplained"` and a strong level give `unexplained_strong`; `follow.incident_later`
takes the first incident under the near rule (3 km, same route) or the head rule (up to 10 km downstream) in the
90 minutes after; `summary()` prints "N of M had an incident logged later". Under this study's rules the 33
events in the stored file give 0 entries at the place within 60 minutes and 12 within 3 km and 90 minutes,
while stations without any alarm reach 11% under that wide rule. The stored "16 of 32" rests on the width of
the rule.

Proposed (not written into the product; for whoever owns `explain.py`):

1. **A flag known at alarm time.** In `explain()`, beside `class_at_alarm`:
   `e["silent_at_alarm"]` = no incident of any type, on any road, within `NEAR_M` (3 km) of the event's
   station with `first_seen` at or before the moment the alarm was produced and `logged` in the 90 minutes
   before. Use `first_seen`, not `logged`: a call written at 10:02 that the feed showed at 10:09 was not known
   at 10:05. (The study had no `first_seen` for 2024 and used `logged` with 5 minutes of grace; the product's
   stored log shows an entry a median of 4 minutes after its logged minute, 7 at the 90th percentile.)
   The existing `KNOWN_AFTER_MIN = 10` looks 10 minutes into the future; it is right for the scoreboard and
   wrong for a label shown live.
2. **The label.** For `strong and silent_at_alarm and class_at_alarm == "unexplained"` (so not road works, not
   recurring congestion, no sign, no incident farther down by the head rule):

   > Sensors first: nothing logged within 3 km yet. In 2024, 3 in 100 alarms like this were followed by a log
   > entry here within an hour (2 in 100 by chance); 14 in 100 by one within 3 km on this route (10 by chance).

   Shown as a note on the event, not as an alert and not pushed. If the product later has a level like the
   study's p70 (about 25 alarm events a day statewide, 7 of them silent), the numbers for it are 6 in 100
   against 1 in 100 on other weeks (1 to 4 in 100 at equally slow moments), which is still a note.
3. **A follow-up that can be tested.** In `follow`, beside `incident_later` (kept, it is what the map shows):
   `at_place` = first incident within 800 m of the event's station, same route and direction, `logged` more
   than 5 and at most 60 minutes after the event, with `minutes`, `type`, `collision`. In `summary()`, for the
   silent strong events: count, followed at the place, and the same count for the same stations and clock 7,
   14 and 21 days earlier (needs the history of section 3). Until about 1,500 silent strong events exist the
   line reads "too few days to compare with chance".
4. **Route and direction of log entries.** 3,190 of 8,440 stored entries have no route (the place text is empty
   when the entry is first seen). The 800 m same-route rule cannot see them. `incident_details.jsonl` or a
   later poll should fill `route` and `direction` back into `incidents.jsonl`.
5. **Do not alert on these.** `NOT_ALERTED` could gain the silent events of loose levels; at the day level a
   silent alarm is followed hardly more often than the same place on another week (lift 1.1 and 1.3).

What the product might do instead with a silent strong alarm (suggestion, **not measured**): the never-followed
ones split into queues of an incident already logged farther down the road (27%), the tail of usual congestion
(18%), brief dips (8%) and so on; about 4 in 100 (4 a day in 2024) are a sustained slowdown starting at the
station with a free road ahead and no entry anywhere near for two hours. Those are the candidates for "an
event the log never got". A camera still at the alarm is the only way to know.

## 3. What must be stored to test it on 2026

Already kept: `alarms.jsonl` (all), `incidents.jsonl` (all, with `logged` and `first_seen`).
Missing or pruned too early:

| what | why | now |
|---|---|---|
| **Events with what was known at the alarm**, appended once and never rewritten: id, time, station, level, stations, `class_at_alarm`, `silent_at_alarm`, the ids of the incidents known then, head, tail, speed, usual speed, recurring, works, sign; and the follow-up once settled | `events.json` holds the last 24 hours and is rebuilt with later knowledge | not stored |
| **The wall-clock minute at which each alarm was produced** | real lead = log minute minus this, not minus stamp + 5 | only the file time on disk |
| **Scores per day** (`state/score_YYYYMMDD.npy`) for at least 60 days | the harder baseline (equally slow, not flagged) needs the flagged steps, not only the alarm starts | `raw_days` = 14 |
| Day arrays of speed, occupancy, % observed and the usual profiles | same baseline; reading cases | `outcome_days` = 60: enough |
| **The log for 3 weeks before the first tested alarm**, without gaps (a gap must be recorded as a gap) | other-week baseline | starts 29 Dec 07:00 |
| **Lane closures as they were**, appended when they change | roadwork could not be judged in 2024 (no such field); `closures.json` is only the present | overwritten |
| Route and direction on every log entry; closing time of the entry | the 800 m rule; telling a blocking event from a call that closed in a minute | 62% have a route; no closing time |
| **One camera still at the alarm and one 10 minutes later** for silent strong events (about 57 a day) | the only truth for an alarm the log never follows | stills are not kept |
| A weather flag per district and hour | could not be separated in 2024 | none |

## 4. The test to run when the data exist

Same definitions as `plan.md` sections 4 and 5 (`lib.py` holds them; `03_live.py` reads the product's files):
silent = nothing within 3 km on any road from 90 minutes before to the alarm (known by `first_seen`);
followed = an entry within 800 m, same route and direction, 5 to 60 minutes after; chance A = the same station
and clock 7, 14, 21 days earlier with a silent log; chance B = the same station, another day, equally slow,
not flagged; intervals by resampling days. Result rule as in `plan.md` section 8.

Size: about 1,500 silent strong events to show an excess of the 2024 size at the place (26 days at 57 a day),
about 900 under the 3 km rule (16 days), after 3 weeks of stored log: **mid-February 2027** at the earliest.
Fix the level and the rule before looking; the best of 142 settings on November 2024 (12% followed) gave 0 of
43 in December.

## 5. Limits to keep in mind

- 2024 is another model (GB on the XTraffic archive, 8,601 sensors, 8 districts without San Diego) than the
  product's; its month level was set the same way (one false alarm per sensor per month) but is not the same
  threshold. The two days of 2026 agree with it at the place (3 of 77 silent strong events followed within
  the hour).
- The 2024 log has no stalled-vehicle or debris type, no lane closures, no weather.
- The logged minute is the call, not the event.
