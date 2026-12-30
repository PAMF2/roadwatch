## Reading the result

**What works.**
- The model is far above both no-skill lines at every level (weekly: 22.5% against 3.2%; interval of the
  difference 17.9 to 20.8 points) and above the three classic rules (paired intervals exclude 0; weekly: +10.5
  over speed-under-usual, +14.0 over sudden fall, +12.5 over the California algorithm).
- The thresholds held: December false-alarm rates 0.62, 0.112 and 0.029 per sensor per day for allowed 1, 0.143
  and 0.033; November and December shares agree (weekly 23.4% and 22.5%).
- The profile-free model is almost as good (weekly 22.3%), so the live run does not depend on having weeks of
  history; neighbours carry most of the information the profile would give.
- Training on the complete CHP log matches the live label, and it shows: night collisions are found nearly as
  often as rush-hour ones at the weekly level once chance is taken off (18.6% against 2.7% at night, 28.4%
  against 4.9% in rush hour).

**What does not work.**
- Most collisions are missed at any tolerable rate. The ceiling explains most of it: only 35% of in-range
  collisions slow a near sensor by 20% at all (16% on other weeks at the same clock); a 5-minute loop sensor
  every half mile does not see the rest. Of the visibly slowed ones the model finds 57% (daily level), 48%
  (weekly), 33% (monthly).
- Most alarms are not collisions: 2.5% of alarms at the daily level, 6.9% at the weekly and 12.7% at the
  monthly level have a collision at that sensor within 30 minutes. Under the lenient definition 81% of sensor
  time is "clear", so the lenient false-alarm rate is close to the alarm rate.
- By the rule fixed in advance the weekly level is "signal, not a usable detector" (47.9% of the visibly slowed
  collisions, 50% needed); the daily level passes the rule, but one false alarm per sensor per day is about
  6,000 alarms a day over these districts.
- Against the first version (June 2017, 325 sensors, crash reports): the weekly and monthly shares are the same
  within noise (22.5% and 14.9% here; 23.4% and 15.3% there) although the window here is wider. More data, three
  channels and the exact label did not raise the share; they made the result broader (8 districts, 9,774
  collisions instead of 334, intervals of about +-1.5 points) and directly usable live.

## High precision: the plain answer

- **90% precision is not reachable** with these sensors and this definition. On November no setting with at
  least 100 events in the month passed 83% for "any incident" or 76% for "a collision". The settings frozen in
  place of the 90% target gave in December **85.9% (any incident) and 80.4% (collision) at 3 alarm events per
  day in the 8 districts** (interval 77-93% and 71-88%; 92 events in the month; 0.84% of the logged collisions),
  and 79.4% / 69.1% at 4.4 events per day (the setting chosen for "b >= 90%").
- **80%** (any incident): frozen setting gave 78.2% in December (interval 71.6-84.0), 6.1 events per day, 1.4% of
  all logged collisions (1.9% of the coverable ones). **70%**: 68.2% (63.8-72.2), 24 events per day, 4.5% of all
  logged collisions (5.7% of the coverable), 2.4% of all incidents. Chance alone gives 16-17% (any incident) and
  8% (collision), so even the 70% level is four times chance.
- Confirmation rules add a few points at most once the threshold is very high. On November the occupancy
  signature added 8 points at one threshold and 2-step persistence 8 to 9; in December the signature setting
  (79.4%) was no better than a plain higher threshold with 2-step persistence (78.2%). The best December
  setting was 3-step persistence with a neighbour agreeing (85.9%), on 92 events, so its interval is wide.
  The minimum speed drop and "30% under usual" never helped: the score already uses them.
- At these levels the alarm is late: the median event comes 15-18 minutes after the collision was logged
  (plus the 8-10 minutes the public feed needs); 10-16% come before the log.
- **What the false ones are.** The strictest "any incident" level had 28 false events in December; all 28 were
  read (`false_events.md`). In every one the upstream neighbour was also slow (at most 60% of its usual speed):
  these are real queues, not sensor faults. 9 had an incident logged on the same route within 3 km but outside
  the time window (typically logged 31-51 minutes before the alarm: the queue reached this sensor late, or more
  than an hour after); 12 had an incident on the route 3 to 10 km away (the tail of a queue is upstream of its
  cause, or an unrelated log); 3 were recurring congestion deeper than usual; 4 had nothing in the log (two of
  them late evening). No sensor fault and no logged works explained any of them.
  So the precision counted here is a lower bound of "there is a real disturbance": a wider match (10 km or 2
  hours) would call about three quarters of these false events true, but that is not the definition asked for
  and chance matches would rise too.

## What did not help (so far)

- Alarm persistence (k = 2) at the daily and weekly levels (November chose k = 1 there; k = 2 only at the
  monthly level).
- The usual-value profile adds little over the profile-free model (+0.2 points weekly, +1.3 monthly, +1.6 daily).
- Lowering the threshold beyond about 0.7 false alarms per sensor per day: the share found goes *down*, because
  runs of flags merge and an alarm counts only at the start of a run (the daily level sits at 0.62, not 1.0).
- Confirmation rules for precision (above).

## Limits

- One sealed month, one year (2024), 8 districts (district 11 is not in the set). Thresholds come from
  November; both months have a holiday week.
- The CHP minute is the minute the call was logged; the wide window (-15 to +30 min) is generous. The narrow
  window (0 to +30) gives 25.0% / 19.7% / 13.9%.
- Estimates filled in by PeMS: one kind (copy of the week before, 20% of sensor-steps) was found and removed
  before any score; other kinds cannot be seen in this file and may still blunt some sensors. Collisions near
  sensors that only had estimates are not "in range" (12,564 collisions had a mainline sensor within 800 m,
  9,774 had a measuring one).
- 800 m is measured as the crow flies with the same route number and direction; a parallel carriageway of the
  same route and direction within 800 m would count (rare).
- The second label (blocking incidents) is my list of types; the log has no lane field.
- No variant tried after the freeze has a December number. The GPU round uses July 2024 (and May 2024 for a
  changed network) as its own sealed months, so December was opened exactly once.
- The XTraffic paper reports no detection result to compare with (its task: accident / hazard / normal from a
  2-hour window at the nearest sensor, best accuracy about 41%; read from the scout's copy of the paper).
- Licence of the data: CC BY-NC 4.0, research use only.

## Recent techniques: status (2026-12-30, evening)

- **CPU variants (plan addition 2) were stopped** when the owner offered a GPU: the onset-relabel, multiple-instance
  (max-instance and noisy-or) and corridor boosters were fitted on the train span (`work/next_info_*.json`), but
  they were never compared on November and never run on December; there is no number for them and none is
  claimed. Facts from fitting only: of 27,833 collision-sensor pairs in the train span, 8,637 (31%) show a
  "strong drop" (8 mph in 10 minutes, or crossing below 0.8 x usual) in the window; the other 69% have no onset
  to relabel.
- **GPU round (plan additions 5 and 6)**: `colab/xt_gpu.py` trains a corridor temporal-convolution network
  (9 stations x 90 minutes, multiple-instance bags, focal loss, hard-negative mining, mixed precision), an
  XGBoost booster on the same inputs as the bar, and a stack; it freezes on November and opens **July 2024**
  once. Its numbers are produced on the owner's Colab session and are not in this file unless a section
  "GPU round" follows below. Its `queue10` tier is void (pairing bug found by reading the code);
  `colab/xt_gpu2.py` repairs that tier only (second look at July, declared). A changed network is a new candidate
  with **May 2024** as its sealed month (`colab/xt_gpu3.py`).
- The code path of the GPU files was run locally on CPU in SMOKE mode (one district, three days per span) from
  download-skip to the zip; SMOKE numbers mean nothing and are not reported.
