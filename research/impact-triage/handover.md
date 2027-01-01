# Handover: a delay rank for each logged collision

Nothing in the product (`../..`) was changed. This is a design with the numbers behind it (`results.md`) and the ones
that speak against making much of it. Sensor arrays of 2024: XTraffic, CC BY-NC 4.0; the fitted models in `models/`
inherit that licence and are for research, not for shipping.

## 1. What the study says, in six lines

- With hindsight 5% of logged collisions hold about three quarters of the net delay (76%; 66 to 91), and five or six
  a day hold half. A third of that concentration is congestion that is there whatever was logged.
- At log + 10 minutes, sorting by **the delay the loops measure right now** puts 37% (32 to 44) of the future delay in
  the top 5%; the log text alone 17%, log + place + clock 22%. No model is needed for the 37%.
- A gradient-boosting model on top reaches 42% (36 to 51): + 5 points (2.4 to 8.4) over the sort.
- No threshold says "major" with 90% precision. The 80% threshold held 66% (52 to 79) on the test, for one collision
  every two days.
- 62% of the collisions that turn major already have a slow station at the scene at log + 10. Of the other 38% the
  loops find 7%: not found.
- Half of the logged collisions have the sensors for any of this (district 7: 37%).

## 2. What the product already has per logged collision

| piece | where | what it gives | gap for a delay rank |
|---|---|---|---|
| incident row | `collect.py` `incident_row`, `data/incidents.jsonl` | id, type at first sight, `collision` flag, logged minute, first seen, coordinates, road text, route, direction when the text has one | no position along the road; entries for one collision are not merged; 38% of collision entries (29-31 Dec) have no route or no direction in the text |
| impact | `fuse.py` `impact`, `build` -> `data/fused.json` | stations of the route within 3 km (the worse direction when the text gives none), from the step before the log to at most 2 hours after; slow = speed at most 80% of usual; severity blocked / queue / slowing / no measurable effect / no working sensor / waiting for data; speed now and usual, lowest speed, longest row of slow stations (number, km), slow minutes, recovered; the sensor alarm; cameras | **speed only**: no flow, so no vehicle-hours; a circle, not a stretch: downstream and upstream are mixed and the queue is cut at 3 km; the class is "worst since the log", which only grows, and it is not a rank |
| order | `fuse.build` sorts by severity, then newest first | blocked first | inside "queue" (90 of the 1,170 fused events in the status of 31 Dec 15:25) and "slowing" (177) there is no order by size |
| road order | `explain.py` `Road` (`chain`, `locate`) | stations of a route and direction in driving order | `locate` snaps to the nearest station |
| flow, usual flow | `detect.py` `rows("flow")`, `usual_rows("flow")` | the same arrays this study used for 2026 (`data/state/flow_*.npy`, `profile/usual_*.npz`) | not read by `fuse.py` |

On the CHOOSE span, ranking by one number `fuse` already has: slow stations in the queue 26.6% of future delay in the
top 5%, lowest speed / usual 24.0%, lowest speed 14.2%; the delay measured now 33.3%; the model 42.3%
(`work/describe_choose.md`). So the product's present numbers go about half of the way from the log (18%) to the sort
by delay, and the missing piece is flow.

## 3. What to add

One new function in `fuse.py` (or a module `roadwatch/triage.py` called from `fuse.build`), no new data source.
Constants are those of the study (`tr.py`); the code to port is `core.py` (`_seg`, the "gross delay" and "queue"
blocks of `extract`) and, for step C, `feat.py`.

**A. Delay now (no model; most of the gain).** For each fused collision with a route and a direction:

1. Position `x` along the chain by interpolation between the two nearest stations of the route and direction
   (the handover of the secondary-collision study, point 2; that study is not published here), `x` growing upstream. No direction in the text: take `fuse`'s
   `measured_direction` and mark the row "direction inferred" (not tested here: the study used entries with a direction).
2. Stretch = stations from 0.5 mile downstream of `x` to 5 miles upstream. Has the sensors = at the newest step the
   measuring stations (`obs >= OBS_MIN`) cover at least half of the 5.5 miles (a station covers up to 1 mile to each
   side) and one of them lies between 0.5 mile downstream and 2 miles upstream. Otherwise show "no working sensor for
   a delay estimate" as today.
3. Per measuring station of the stretch at the newest step: `q = flow x max(0, 1/max(speed, 5) - 1/usual speed)`;
   `delay_now = sum(q x segment length)` in vehicle-hours per 5 minutes (segment = half-way to the neighbouring
   measuring stations, at most 1 mile to each side, cut at the ends of the stretch).
4. Show `delay_now` x 12 as "vehicle-hours lost per hour now" and sort the fused list by it inside each severity
   class, or across classes. Bands, measured on Sep-Oct 2024 (description, 222 collisions with sensors a day):

| delay now (vehicle-hours per 5 min) | collisions a day | of them major later | mean future delay (vehicle-hours, 170 min) | share of all future delay |
|---|---|---|---|---|
| 30 or more | 4.8 | 38% | 428 | 20% |
| 10 to 30 | 21.9 | 14% | 165 | 35% |
| 3 to 10 | 36.9 | 6% | 76 | 27% |
| under 3 | 158 | 2% | 12 | 18% |

   "Major" = at least 423 vehicle-hours of net delay in the 170 minutes after the decision (for scale: 1,000 vehicles
   25 minutes each). The lowest band still holds a third of the major ones, because it holds 71% of the collisions.
   On the test span the sort itself held 37.0% (31.9 to 43.7) in the top 5%; the bands were not re-measured there.

**B. Queue reach in road order** (already half there): going upstream from the scene, the first slow station within 2
miles starts the queue and it continues while the next measuring station (gap at most 3 miles) is slow. Gives "reach
in miles from the scene" instead of "longest row inside the circle". In 2024: a queue at some step for 55% of
collisions with sensors; median longest reach 1.5 miles, 90% under 4.0; median 55 minutes back to usual.

**C. The model (optional; + 5 points, research licence).** `models/COL_h10_S_reg.pkl` (ranking) and
`COL_h10_S_clf.pkl` (probability of major): scikit-learn histogram gradient boosting, 144 inputs listed in
`work/features_COL.json`, built by `feat.log_inputs`, `place_inputs`, `sensor_inputs`. They need, beyond A and B: the
last 6 steps of speed, flow, occupancy and their usual values in five zones (downstream 2.5-0.5 miles; scene; 1-3,
3-5, 5-10 miles upstream); two small tables from 2024 (`work/hist_fit.npz`: mean speed, flow and delay per station
and hour; `work/hist_inc_COL.parquet`: past collisions by route, direction, postmile), which have no district 11. If
it is shown, show the probability band with the share observed on the test (Nov-Dec 2024; bands drawn after the
test from its calibration table, intervals binomial):

| S says | collisions a day | major observed | share of the major ones |
|---|---|---|---|
| 40% or more ("heavy delay likely") | 3.7 | 54% (47 to 60) | 20% |
| 10 to 40% ("possible") | 20.7 | 20% (18 to 22) | 41% |
| under 10% ("unlikely") | 194 | 1.9% (1.7 to 2.2) | 38% |

   Do not show a yes / no "major" flag for collisions: the only threshold that existed (80% asked) gave 66% (52 to 79)
   on the test, for 0.5 collisions a day.

**D. Wording for a reader.** "Traffic here is losing about N vehicle-hours per hour now; of past collisions that looked
like this at 10 minutes, about one in X went on to a heavy delay." Not "this collision will cause a heavy delay", and
not "no delay expected" for the low band: most collisions that turn heavy from free flow sit there.

**E. Store, so that this can be tested on 2026** (today it cannot, section 4). Append one row per fused collision to a
new `data/triage.jsonl` at the first cycle at or after log + 10 minutes: incident id, logged minute, first seen,
route, direction (and whether inferred), `x`, the newest sensor step used, covered miles, `delay_now`, queue reach,
slow stations, fuse severity at that moment, and the model's two scores if C is built. Keep `incidents.jsonl` as
now. Keep the day arrays (`data/state/{speed,flow,occ,obs}_YYYYMMDD.npy`) and `profile/usual_*.npz` for **at least 35
days** instead of `keep_days = 14` (about 38 MB a day for the four arrays, 46 MB for a profile), or keep the parsed archive days, because the outcome needs the
same clock 7 to 28 days earlier and later. Sixty days of that give about 600 major collisions (10 a day in 2024),
which is what the 2024 intervals rest on.

Cost of A and B: one pass over the chains of the fused collisions per cycle; the study's extraction took under 1 s per
day of statewide data.

## 4. What the product's own two days showed (30-31 Dec 2026)

- The log is seen in time: median 4 minutes from the logged minute to first seen, 96% within 10. Sensor files are on
  disk 0.5 to 4.5 minutes after their interval ends. Deciding at log + 10 with the step that holds the log minute is
  what the collector can do today.
- **District 4 is dark**: from 30 Dec about 10:30 every district-4 station in the live feed reports 0% observed (values
  are still sent; they are estimates). The product's `obs >= 50` rule drops them, correctly; for the Bay Area
  everything above is "no working sensor" until the district measures again. In 2024 district 4 held 29% of the delay.
- 267 collisions had the sensors in the 29 hours of sensor state; 3 were major by the 2024 cut; the total net delay
  was below zero (New Year's week against early December). The frozen models ran unchanged on the product's arrays;
  no ranking could be told from another. This is a run of the code, not a test.

## 5. What is missing before anyone relies on it

- A 2026 test (section 3 E). The 2024 measuring flag is a classifier, the 2024 type text may be the final one, and the
  2024 log has an absolute postmile the live feed does not give.
- The collisions that turn major from free flow (38% of the major ones). The likely information is in the dispatcher's
  log lines (lanes blocked, big rig, overturned), which the product deliberately does not keep. A count of lanes
  blocked parsed on the fly and stored as a number, without the text, would let this be tested.
- Delay where no sensor measures: half of the logged collisions, 63% in district 7.
- Any measure of use. The study ranks; it does not show that a ranked list changes what an operator does.

## 6. Files

`plan.md` (definitions, written before the numbers; changes listed), `results.md`, `figure.png`, `STATE.md` (how to
rerun), `tr.py` (constants), `core.py` and `feat.py` (the code to port), `work/frozen.json`, `models/`,
`work/features_COL.json`, `work/test.json`, `work/y26/`.
