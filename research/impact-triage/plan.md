# Plan: which logged collisions will hold the delay

Written 2026-12-31, 19:40 machine clock (23:40 UTC), **before any delay, share, score or model number was
computed**. Read so far: file layouts, column names, row counts, the type vocabulary of the 2024 log, which days the
sensor folders hold, and the save times of the product's live sensor files (section 3). Anything changed later is
listed in the last section with the time and the reason.

Question. The CHP log is the detector. At 10 minutes after a collision is logged, can the loops pick the few
incidents that will hold most of the delay, and how much better than the log text, the place and the clock alone?

## 0. Data and spans

| name | what | span |
|---|---|---|
| L24 | CHP log 2024, freeway entries (`../2024-dispatch-log/data/incidents_y2024.csv`): minute, route, direction, absolute postmile, type text, type code, location text, area, duration | whole year |
| S24 | 2024 sensor arrays of `../../local/pooled/work24` (speed, flow, occupancy, 5-minute steps, 8,601 mainline sensors, districts 3,4,5,6,7,8,10,12; measuring = that folder's classifier flag `obs >= 50`; usual speed / flow / occupancy = same weekday of the three earlier weeks) | usable 22 Mar-31 Dec 2024 |
| L26 | the product's stored log `../../data/incidents.jsonl` | first seen 29 Dec 2026 18:08 onward |
| S26 | the product's own day arrays `../../data/state/*_2026MMDD.npy` (30 and 31 Dec, true % observed) and usual profiles `data/profile/usual_*.npz`; for the other weeks `../../local/pooled/work26` (1 Nov-28 Dec 2026, all nine districts, same station columns) | see section 9 |

Spans by the day of the log minute (2024): **FIT 22 Mar-31 Aug** (163 days), **CHOOSE 1 Sep-31 Oct** (61 days),
**TEST 1 Nov-31 Dec** (61 days; opened once, after `work/frozen.json` exists). Entries logged after 20:55 on 31 Dec
have no full three hours and are left out.

## 1. Incidents and how overlapping ones are handled

Two sets, each run through the same code:

- **COL** (the headline): log entries whose type text matches the product's own test `collision|hit and run`.
- **ALL**: every log entry, whatever its type.

An entry needs a route, a direction (N/S/E/W) and an absolute postmile. Position `x` = postmile times -1 for N and E,
+1 for S and W, so that `x` grows upstream. A **chain** = the sensors of one route and direction in road order.

**Grouping (one event, several entries).** Inside a set, entries are taken in time order per route and direction. An
entry within 2 miles and 30 minutes of an earlier kept entry is merged into it (the rule of the secondary-collision study, which is not published here).
The kept entry is the **incident**: its minute `t`, place and type are the incident's. The number of merged entries
logged up to the decision time is an input; later ones are not.

**Shared delay (one queue, several incidents).** Two incidents that are not merged can still share road and time
(a second collision in the queue of the first). A station-step is *covered* by an incident when the station lies on
the incident's stretch (section 2) and the step in its three hours. The delay of a station-step covered by `k`
incidents of the set is **split equally, 1/k to each**, so that the total over incidents counts every vehicle-hour
once. Reported next to it: the share of all delay that sits in shared station-steps, and the hindsight
concentration without the split (every incident credited the whole stretch). Equal split is neutral: it does not
say which of the incidents caused the queue; the data cannot.

## 2. Outcome

Per station-step, where the station is measuring and has a usual speed:

    q = flow x max(0, 1/max(speed, 5) - 1/usual speed)        vehicle-hours per mile of road per 5 minutes

(flow in vehicles per 5 minutes, speeds in mph; zero when not slower than usual). **Net** value
`e = q - mean of q at the same station and clock 7, 14, 21, 28 days earlier and later` (those of the eight that
fall inside 22 Mar-31 Dec and where the station was measuring; at least two needed, else the station-step does not
enter the outcome). `e` can be negative. Recurring congestion is taken out twice: the usual speed already holds
it, and the other weeks take out what is left, including the average other-week incident at that place.

For an incident at `x`, logged at minute `t`, `i0` = the 5-minute step that holds `t`:

- **stretch**: the chain from 0.5 mile downstream of `x` to **N = 5 miles** upstream (N = 2 and 10 as description);
- **segment length** of a station at a step: half-way to its neighbours among the stations that enter at that step,
  at most 1 mile to each side, cut at the ends of the stretch;
- **delay of a step** = sum over stations of `e` x segment length x 1/k (vehicle-hours);
- **delay of the incident, D** = sum over the 36 steps `i0 .. i0+35` (three hours);
- **queue at a step**: slow = measuring and speed <= 0.8 x usual (the product's `SLOW`). Going upstream from 0.5
  mile downstream of `x`: the first slow station within 2 miles upstream starts the queue; it continues while the next
  measuring station (gap at most 3 miles, up to 15 miles) is slow. Reach = miles from `x` to the last slow
  station (0 when that is the scene station). **Maximum queue length** = largest reach in the three hours;
- **back to usual**: minutes from `i0` to the end of the last step with a queue before the first 15 minutes without
  one, for queues present in the first 60 minutes; 0 when none; 180 = not recovered inside the window.

Totals and shares use the **net** delay as it is, negative values included: the sum over incidents is then an
unbiased count of excess vehicle-hours, and the share held by a ranking that does not see the future is unbiased
too. A ranking by hindsight picks up positive noise, so the hindsight ceiling is a ceiling, not a target; a version
with negative values set to zero is given beside it.

**Noise check (placebo).** The same incidents moved 14 days earlier (later for the first 14 days), same place and
clock, no split: the spread of their "delay" is what the outcome measures where nothing was logged at that minute.
Reported: mean, the 95th and 99th percentile next to those of the true incidents.

Step 1 reports: number of incidents; distribution of D; share of all D in the top 1%, 5%, 10% of incidents ranked
by D (hindsight), per span; maximum queue; back to usual; grouping and sharing counts; the placebo.

## 3. Decision time and what is known then

Decision time **t0 = t + 10 minutes** (t + 5 and t + 20 as description).

Sensor lag, measured on the product's files of 31 Dec 2026 (`data/live`, 172 files of district 7, save time against
the interval start in the file name): saved 5.5 to 9.5 minutes after the interval start, that is 0.5 to 4.5 minutes
after the interval ends (one outlier). Rule used: **step i is known from minute 5(i+1) + 5**. So at t0 = t + h the
newest known step is `K = i0 + h/5 - 2`: the step that holds the log minute for h = 10, the one before for h = 5,
two after for h = 20. Step `K+1` is on its way and not known.

**Future delay (the target), F_h** = net delay of steps `i0 + h/5 .. i0 + 35`: for h = 10, 170 of the 180 minutes.
The step `i0 + 1` is in the future set although part of it lies before t0, because it is not known at t0.

Nothing stamped after `K` enters an input. Inputs that use history use the FIT span only, or weeks before the
incident (the usual profile). The outcome's other-week baseline uses later weeks; it is never an input.

**Has the sensors** (decided at t0 with what is known): at step `K(h=10) = i0`, measuring stations cover at least
half of the 5.5 miles of the stretch (a station covers up to 1 mile to each side) and at least one of them lies
between 0.5 mile downstream and 2 miles upstream of `x`. All tables are on these incidents; the coverage table says
how many they are. The same set is used for h = 5 and h = 20.

## 4. Rankings compared

- **L, log only**: type text (as a category), type code, flags read from the type text (ambulance en route, injury
  unknown, no injury, hit and run), hour, minute of day (sine, cosine), weekday, weekend, district, route number,
  direction, flags read from the location text (off-ramp, on-ramp, connector, "Jno/Jso/Jeo/Jwo"), number of merged
  entries logged up to t0. **Not used: `duration`** (it is the length of the incident, known only afterwards) and the
  CHP area (the product does not store it, and the 2026 test needs the same inputs).
- **P = L + the place and the clock**: position (postmile, x), station count and measuring coverage of the stretch at
  `K` (which sensors work is not a traffic measurement; giving it to P keeps it out of S's gain); usual speed, flow,
  occupancy of the stretch at that weekday and time (the three earlier weeks) and usual speed against the station's
  free-flow speed; from the FIT span: mean speed ratio, mean flow and mean gross `q` of the stretch at that hour on
  weekdays / weekends; past incidents there in the FIT span: number per day within 1 and 3 miles on the chain, their
  mean D, mean log(1 + D), share that were major. For incidents of the FIT span every FIT-span statistic leaves out
  the incident's own day.
- **S = P + what the loops measured up to K**, in five zones along the chain (downstream 2.5-0.5 miles; scene -0.5 to
  1 mile; upstream 1-3, 3-5, 5-10 miles): lowest and mean speed / usual, lowest speed, occupancy minus usual, highest
  occupancy, flow / usual flow, flow per station, at K and its change over the last 1, 2, 3 steps; queue reach and
  number of slow stations at K and its growth over the last 1, 2, 3 steps; gross delay `q` x length on the stretch at K
  and over the last 2, 3, 6 known steps; **demand**: flow arriving in the 3-5 and 5-10 mile zones, absolute and
  against usual; **capacity lost**: flow / usual flow downstream of the scene, the same minus the upstream value, and
  its change over the last 3 steps.
- **Q, persistence alone**: no model. Rank by the gross delay (`q` x segment length, stretch, no other-week
  subtraction since that needs the future) summed over the last m known steps. m in {1, 2, 3, 6}; the m with the
  largest top-5% share on CHOOSE is the one reported on TEST. Ties in random order (fixed seed).
- **Hindsight**: rank by F_h itself.

## 5. Models

Same type as the product: scikit-learn histogram gradient boosting. Per input set (L, P, S) and set of incidents:

- **regression**, target `log(1 + max(F_h, 0))`, squared error; its prediction is the **ranking** L, P, S;
- **classification**, target **major = F_h at or above the 95th percentile of F_h among the FIT-span incidents with
  sensors** (the cut in vehicle-hours is frozen and used on every later span, 2026 included).

Fitted on FIT only. Chosen on CHOOSE from a fixed grid (learning rate 0.05; leaves 15 / 31; smallest leaf 50 / 200;
100 / 200 / 400 / 800 trees): for the regression the largest share of CHOOSE future delay in its top 5%, for the
classifier the largest average precision; ties to the smaller model. Operating thresholds of the classifier: the
lowest score at which precision on CHOOSE is at least 90% (and 80%) with at least 20 incidents above it; "not
reached" otherwise. Everything is then written to `work/frozen.json` and the model files, and TEST is run once.
For h = 5 and h = 20 the settings chosen at h = 10 are reused and the models fitted on FIT; they are description.

## 6. Measures on TEST (each with a 95% interval: 2,000 resamples of calendar days, the whole statistic redone)

1. Share of all future delay held by the top 1%, 5%, 10% of incidents, for L, P, Q, S and hindsight; paired
   differences S - L, S - P, S - Q on the same resamples.
2. Classifier at the 90% and 80% thresholds: precision, recall, incidents flagged per day (the eight districts),
   share of all future delay they hold. For L and P the same, or "not reached".
3. Calibration: predicted probability of major against the observed share, in bins; predicted against observed mean
   delay by tenth of the regression score.
4. List length: how many incidents per day, taken from the top of each ranking over the whole span, hold 50% and
   80% of the future delay.
5. Splits of 1 (top 5%) and 2: day (06:00-19:59) / night; district; **queue visible at t0** (a slow station between
   0.5 mile downstream and 2 miles upstream at step K) or not. Among the major incidents of TEST: the share with no
   queue visible at t0, and the recall of S, P on those (this is the part that is not persistence).
6. The figure: share of future delay held against share of incidents looked at, for L, P, Q, S and hindsight.

**What counts as a result.** S is **better than a baseline** if the paired difference of the top-5% share has an
interval above zero on TEST. It is **worth an operator's attention** if also (a) S's top-5% share exceeds the best
of L, P, Q by at least 5 points of all delay with the interval of the difference above zero, and (b) the 90% or the
80% threshold exists and flags at least one incident a day holding at least 5% of all future delay. **Null**: the
interval of S - Q or of S - P includes zero (the loops add nothing over persistence, or nothing over place and
clock). If S beats P but not Q, the plain reading is "show the delay already measured; no model needed". All of it
is reported whichever way it falls.

## 7. Coverage

Per district (district of the nearest station of the 2026 table within 15 km; none: "no sensors near"): logged
collision entries, entries with route, direction and postmile, incidents after grouping, incidents on a chain with
any station on the stretch, incidents that have the sensors at t0 (section 3). The same for ALL.

## 8. All incident types

Sections 2-6 on the set ALL, with its own models, cut and thresholds: step-1 concentration, measure 1, 2 and 4.

## 9. 2026

The product's log starts 29 Dec 2026 18:08; the prepared 2026 arrays end 28 Dec. They do not overlap. What overlaps
is the product's own sensor state: day arrays of 30 and 31 Dec with true % observed (from 30 Dec about 08:45, with
gaps). The test is run on that: collisions of `incidents.jsonl` with a route and a direction in the road text,
logged where the day arrays have the step `K` and the three hours after it; position along the road from the
coordinates (rule of `01_place.py` of the secondary-collision study, which is not published here: weighted postmile of the nearest reference points of the
route); measuring = `% observed >= 50`; usual profile = the product's; other weeks for the outcome = 7, 14, 21, 28
days **earlier** only (later weeks do not exist), from `../../local/pooled/work26`; FIT-span place history from 2024
by route, direction and postmile (district 11 has none). The frozen models, the frozen cut and thresholds are
applied unchanged. Reported: number of incidents at each stage, measures 1, 2 and 4 with intervals from resampling
**hours** (there are not enough days), and what cannot be said from a day and a half around New Year's Eve. The
product's `first seen` minute is compared with the logged minute to say how often an entry is known at t + 10 at all.

## 10. Machine rules

Below-normal priority, 4 threads, under 3 GB (2 GB aimed), plain file reads, no network, each step resumable per day
or month. Nothing is written outside this folder.

## Changes after the plan

The plan as first written is kept byte for byte in `work/plan_as_first_written.md` (file time 31 Dec 2026 19:34:41).

Times below are file times of the machine clock (the first version of this list carried guessed times, 19:55 and
20:50; they were corrected at 20:18 from the file times: `05_step1.py` 19:43, `work/step1_FIT_CHOOSE.md` 19:57:23,
this file 19:57:52, `work/frozen.json` 20:16:44).

1. **19:43, while coding step 1, before any number.** Step 1 (the hindsight distribution) is first reported on FIT and
   CHOOSE only. The TEST rows of step 1 are computed in the same run that opens TEST (`07_test.py`), so that no
   number of TEST, not even a hindsight one, exists before `work/frozen.json`.
2. **19:43.** FIT-span place tables per station and hour need at least 30 measuring steps (after the incident's own
   day is taken out); the free-flow speed of a station is its highest hourly mean speed of the FIT span (cells with
   at least 50 measuring steps). Not said in the plan; fixed before any number.
3. **19:58, after step 1 on FIT and CHOOSE, before any fit.** Step 1's placebo shows that the outcome is noisy: 1.6% (FIT)
   and 1.9% (CHOOSE) of the placebo moments reach the 95th percentile of the logged collisions. A ranking that reads the
   loops can therefore score by finding congestion that is there whatever was logged. Added, as description after the
   test (nothing is chosen with it): the frozen S, P and Q are applied to the **placebo moments of TEST** (the same
   incidents, 14 days earlier, same inputs built at that moment; "major" by the same frozen cut). Reported: how many
   placebo moments a day the 90% and 80% thresholds flag, and the top-5% share among placebo moments. If S flags
   placebo moments nearly as often as true collisions, what it reads is the state of the road, not the collision.
4. **19:58.** 2026 place tables are moved from the 2024 stations to the 2026 station columns by station id (8,159 of the
   8,601 ids exist in 2026); past incidents by route, direction and postmile as planned.
5. **20:30, after the 2026 numbers were seen.** The 267 incidents of 2026 have a total future net delay below zero
   (30-31 Dec against the four earlier weeks of December), so "share of all future delay" has no meaning there. Added
   for 2026 only, and marked as chosen after the fact: mean future delay of each ranking's top 5% and top 10%, the
   share of the positive delay they hold, and the places of the major incidents in each ranking. The planned table is
   kept in `work/y26/test26.json`.
6. **20:30.** The figure is drawn from the curves stored in `work/test.json` (`10_figure.py`), on a plain axis from 0
   to 30% of incidents instead of the first drawing's logarithmic axis, whose "no ranking" line was wrong. No
   number changed; TEST was not run again.
