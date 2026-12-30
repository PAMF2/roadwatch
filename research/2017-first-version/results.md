# Collision detection from 5-minute loop-sensor speeds — results

Test span: June 2017, 325 PEMS-BAY sensors (San José area). Opened **once** (2026-12-30 17:07 UTC), for the
supervised detectors and the reinforcement-learning stage together, with every threshold fixed on May
(`frozen.json`, `frozen_rl.json`; hashes in `test_opened.json`). Definitions are in `plan.md`.
Collisions: California Crash Reporting System 2017 (police-reported, time to the minute, coordinates).

## The short answer

**A real signal, not a usable collision alarm.**

- At **1 false alarm per sensor per week** the model detects **23% of collisions** (78 of 334; interval 19-28%).
  No skill gives 3%. By the rule fixed in the plan (at least half of the collisions that visibly slow traffic)
  it **fails**: 43% of those (interval 34-51%). Verdict of the plan: *signal, but not a usable detector*.
- At **1 false alarm per sensor per day** it detects 41% (interval 36-46%) and 66% of the visibly slowed ones.
  The plan's rule calls this "works, if one false alarm per sensor per day is tolerable". It is hard to see how
  it could be: over the network that is 318 alarms a day for about 11 recorded collisions a day, and 98% of the
  alarms match no recorded collision.
- **Ceiling**: only **41%** of the collisions (interval 36-46%) are followed by a visible slowdown (speed 20%
  under usual within 30 minutes at the nearest sensor), and the same places and times show such a slowdown on
  22% of other weeks. A slowdown that *starts* in the window: 23% against 11%. Most recorded collisions leave no
  mark that a speed sensor every 5 minutes can see.

## Table (June 2017, D = 800 m, 334 collisions in range; 251 at 400 m, 362 at 1600 m)

| | 1 false alarm per sensor per **day** | per **week** | per **month** |
|---|---|---|---|
| **Model (gradient boosting, GB)**: share detected (95% interval) | **41.3%** (36.2-46.4) | **23.4%** (19.2-27.8) | **15.3%** (11.7-19.5) |
| – false alarms per sensor per day actually obtained in June | 0.81 | 0.142 | 0.031 |
| – median delay after the recorded time, minutes (interval) | 10 (5-10) | 10 (10-15) | 13 (10-18) |
| – share of the visibly slowed collisions detected | 66.2% (58.0-73.7) | 42.6% (34.3-50.8) | 28.7% (21.2-36.3) |
| – alarms in June that matched a recorded collision | 206 of 9,541 (2.2%) | 107 of 1,827 (5.9%) | 61 of 479 (12.7%) |
| **No skill (a2)**: the model's alarms against the same places and times on other weeks | 15.9% | 3.4% | 1.3% |
| **No skill (a1)**: same number of alarms at random times | 6.9% | 1.4% | 0.4% |
| **Classic rule R1** (speed under a fixed fraction of usual) | 30.5% (26.0-35.6) | 12.0% (8.7-15.9) | 6.9% (4.2-9.9) |
| **Classic rule R2** (fall over 10 min, downstream not falling) | 31.1% (26.6-36.2) | 12.3% (9.0-15.9) | 5.1% (3.0-7.8) |
| Model minus R1, paired (interval) | +10.8 (5.7-15.9) | +11.4 (6.9-15.9) | +8.4 (4.2-12.6) |
| Model, rush hour / other hours (no skill a2) | 47% / 35% (24% / 8%) | 21% / 26% (4% / 3%) | 14% / 17% (2% / 1%) |
| Model, day / night (no skill a2) | 45% / 25% (20% / 1%) | 25% / 18% (4% / 0%) | 15% / 16% (2% / 0%) |
| **Learned alarm policy (RL)** at its own obtained rate | 45.5% (40.1-50.9) at 0.90 | 18.6% (14.7-22.8) at 0.125 | 9.6% (6.6-12.9) at 0.024 |

Other models: GB without neighbours 35.6% / 18.6% / 7.8%; 1-D convolutional network 30.8% / 17.7% / 10.2%.
The model with neighbours (GB) was chosen on May and stayed the best in June.

## What works

- The model is clearly above both no-skill baselines at every rate (difference to "other weeks" at the weekly
  rate: +19.9 points, interval 15.4-24.8) and above both classic rules (paired intervals exclude 0).
- The neighbours up and down the road matter: without them the model loses about 5 points at the weekly rate.
- May and June agree (weekly rate: 20.3% on May, 23.4% on June; the May threshold gave 0.142 false alarms per
  sensor per day against 0.143 allowed), so the thresholds hold from one month to the next.
- When it fires for a collision it is quick for 5-minute data: median 10 minutes after the recorded time.

## What does not work

- Most collisions are missed at any false-alarm rate one could live with; the ceiling above explains most of it.
- Most alarms are not recorded collisions (87% even at one false alarm per sensor per month).
- Rush hour: much of what is "detected" at the daily rate is chance (47% detected, 24% with no skill).
- Night: only 24% of night collisions visibly slow traffic (45% by day); the model finds 18% at the weekly rate.
- The reinforcement-learning policy does not beat a plain threshold (next section).

## Reinforcement-learning stage (when to raise the alarm)

Fitted Q-iteration with gradient-boosted trees on January-April, one sensor per 6-hour episode, actions
silent / alarm with 30 minutes of forced silence, reward +1 falling to +0.2 over the 30 minutes after the
collision, −c for an alarm in a clear zone, six values of c. State includes the GB score (cross-fitted on the
train months), the neighbours' scores and the time since the sensor's last alarm. Settings chosen on May.
Compared with the same GB score used with a plain threshold and with a tuned "k of the last n steps" rule
(May chose k = n = 1, the plain threshold, at the daily and weekly rates, and 2 of 4 at the monthly rate).

| allowed false alarms per sensor | policy | tuned threshold / persistence | difference, paired (95% interval) | verdict by the rule of plan section 11 |
|---|---|---|---|---|
| 1 per day | 45.5% at 0.90 per day | 41.3% at 0.81 per day | +4.2 (−0.3 to +8.4) | **no difference shown** (and the policy used 11% more false alarms) |
| 1 per week | 18.6% at 0.125 | 23.4% at 0.142 | −4.8 (−8.1 to −1.5) | **policy loses** |
| 1 per month | 9.6% at 0.024 | 12.6% at 0.030 (persistence); 15.3% at 0.031 (plain) | −3.0 (−6.0 to 0.0); −5.7 (−9.0 to −2.7) | **no difference shown** against persistence; **loses** against the plain threshold |

Median delay: the same (10 / 10 / 15 minutes against 10 / 10 / 13-15).
**The learned policy does not beat the tuned threshold. It loses at the weekly rate and is nowhere shown to be
better.** In the figure its points lie on or under the model's curve up to one false alarm per sensor per day.
Beyond that the policy's curve keeps rising (73% at 5 false alarms per sensor per day) only because it may
alarm again every 35 minutes; no skill gives 53% there. Likely reason for no gain (**not tested**): the traffic
does not react to alarms, so the only thing left to learn beyond the score is when *not* to repeat an alarm,
and the "start of a run" rule already does that.

## Observed, and assumed

Observed in the data: time stamps are local Pacific time (weekday dips at 07-09 h and 16-18 h; the hour
02:00-03:00 on 12 March is missing); recorded collision minutes pile up on multiples of 5; 97% of the freeway
records of the county have coordinates; on the train months the mean speed at the nearest sensor drifts down
over the hour before the recorded time (from 98% to 95% of usual) and takes its largest step down in the
5-minute interval that contains it (to 93-94%).
Observed today on the PeMS page: a time stamp marks the *start* of its interval (this was an assumption in the
plan).
Assumed, not checked: postmiles grow northbound and eastbound (used to order neighbours); the route and
direction read from the road-name text are right (2,738 of 2,791 freeway records gave a direction); a police
record is a complete list of collisions — it is not (no minor crashes, stalls, debris, road works), so an
unknown part of the "false alarms" are real incidents and the false-alarm rates are upper bounds; June 2017 in
one county says something about other places and years.

## Differences from the plan, and things that went wrong

1. "No skill, uniform" is the exact expected value, not the mean of 200 random draws.
2. The first May run crashed *after* writing `frozen.json` (a bug in writing the rehearsal file). A later run
   read thresholds back from a CSV with 15-digit rounding; the exact first file was put back before June was
   opened. After June, `03_validate.py` and `06_rl_validate.py` were run again from the scripts and reproduced
   both frozen files bit for bit. No threshold changed after June was opened.
3. The "ceiling" is not a strict upper limit in the figure: a collision counts as detected if *any* near sensor
   raises an alarm, and some alarms fall in the window by chance.
4. The reinforcement-learning stage was added to the plan (with the time) after the supervised models were
   fitted and before June was opened.
5. The orange "GB score + tuned persistence" curve in the figure lies exactly on the red one, because May chose
   "1 of 1 steps" at the weekly rate.
6. Seen before the plan was written: the count of June collisions near sensors (about 350) and the hourly mean
   speed over the whole span. No score.
7. After June was opened, `bash run_all.sh` was run once more. It reused the saved models and June scores and
   gave the same `results.json` and `figure.png` (this is "report build 2" in `test_opened.json`). A repeat
   from zero, refitting every model, was not run.

The full tables follow.

---

# Results on the test span (01 Jun to 30 Jun 2017)

Sensors: 325. Collisions in range (same route and direction, within 800 m of a sensor): **334** (400 m: 251; 1600 m: 362). Rush hour: 169, other hours: 165; day: 267, night: 67. Share of sensor-time that is 'clear' (no collision within 3 km and 90 min): 86.7%.

All intervals are 2.5-97.5 percentiles of 2000 bootstrap resamples of the collisions (false-alarm rates: resamples of the days). 'No skill, other weeks' = same alarms scored against the same places and times of week on other weeks. 'No skill, uniform' = same number of alarms per sensor at random times. Speeds are in mph.

## Ceiling: collisions that visibly slow traffic

Speed at the nearest sensor at least 20% under the usual at some step from 5 min before to 30 min after the recorded time.

| group | collisions | visibly slow | interval | same place and time, other weeks | slowdown started in the window | other weeks |
|---|---|---|---|---|---|---|
| all | 334 | 41% | 36% to 46% | 22% | 23% | 11% |
| rush hour | 169 | 47% | 40% to 54% | 33% | 22% | 16% |
| other hours | 165 | 35% | 28% to 42% | 12% | 23% | 5% |
| day | 267 | 45% | 39% to 51% | 28% | 24% | 13% |
| night | 67 | 24% | 14% to 35% | 1% | 16% | 1% |

## Main table: share of collisions detected at each allowed false-alarm rate

Thresholds were fixed on May. 'Rate obtained' is what the same threshold gave on this span.

| detector | allowed false alarms per sensor | rate obtained, per sensor per day (interval) | detected / in range | share detected (interval) | no skill, other weeks | no skill, uniform | detected minus other weeks (interval) | share of the visibly slowed detected (interval) | median delay, min (interval) |
|---|---|---|---|---|---|---|---|---|---|
| GB **(the model)** | 1 per day | 0.806 (0.666 to 0.931) | 138 / 334 | **41.3%** (36.2% to 46.4%) | 15.9% | 6.9% | 25.4% (19.9% to 30.8%) | 66.2% (58.0% to 73.7%) | 10 (5 to 10) |
| GB **(the model)** | 1 per week | 0.142 (0.122 to 0.163) | 78 / 334 | **23.4%** (19.2% to 27.8%) | 3.4% | 1.4% | 19.9% (15.4% to 24.8%) | 42.6% (34.3% to 50.8%) | 10 (10 to 15) |
| GB **(the model)** | 1 per month | 0.031 (0.026 to 0.036) | 51 / 334 | **15.3%** (11.7% to 19.5%) | 1.3% | 0.4% | 13.9% (10.2% to 18.0%) | 28.7% (21.2% to 36.3%) | 13 (10 to 18) |
| GB-own | 1 per day | 1.037 (0.908 to 1.152) | 119 / 334 | **35.6%** (30.5% to 41.0%) | 19.4% | 8.2% | 16.2% (11.2% to 21.7%) | 55.1% (46.6% to 63.6%) | 5 (5 to 10) |
| GB-own | 1 per week | 0.141 (0.121 to 0.161) | 62 / 334 | **18.6%** (14.7% to 22.8%) | 3.1% | 1.3% | 15.4% (11.5% to 19.7%) | 38.2% (30.2% to 46.4%) | 15 (14 to 18) |
| GB-own | 1 per month | 0.034 (0.028 to 0.039) | 26 / 334 | **7.8%** (5.1% to 10.8%) | 1.0% | 0.4% | 6.8% (4.0% to 9.8%) | 16.2% (10.3% to 22.8%) | 20 (15 to 20) |
| CNN | 1 per day | 0.889 (0.700 to 1.058) | 103 / 334 | **30.8%** (26.3% to 35.6%) | 16.1% | 6.5% | 14.8% (9.8% to 19.8%) | 55.9% (47.4% to 64.0%) | 10 (10 to 15) |
| CNN | 1 per week | 0.129 (0.105 to 0.152) | 59 / 334 | **17.7%** (13.8% to 21.9%) | 3.3% | 1.1% | 14.4% (10.3% to 18.9%) | 35.3% (27.6% to 44.0%) | 15 (12 to 15) |
| CNN | 1 per month | 0.025 (0.020 to 0.030) | 34 / 334 | **10.2%** (7.2% to 13.8%) | 1.0% | 0.2% | 9.2% (6.1% to 12.8%) | 19.9% (13.4% to 27.1%) | 20 (15 to 25) |
| R1 | 1 per day | 0.944 (0.779 to 1.088) | 102 / 334 | **30.5%** (26.0% to 35.6%) | 12.7% | 6.5% | 17.8% (13.4% to 22.9%) | 56.6% (48.8% to 65.0%) | 5 (5 to 9) |
| R1 | 1 per week | 0.120 (0.092 to 0.146) | 40 / 334 | **12.0%** (8.7% to 15.9%) | 4.4% | 1.1% | 7.6% (4.5% to 11.2%) | 27.9% (20.6% to 36.4%) | 10 (9 to 15) |
| R1 | 1 per month | 0.023 (0.017 to 0.029) | 23 / 334 | **6.9%** (4.2% to 9.9%) | 0.6% | 0.3% | 6.2% (3.7% to 9.2%) | 16.9% (10.9% to 23.8%) | 15 (10 to 20) |
| R2 | 1 per day | 0.981 (0.863 to 1.083) | 104 / 334 | **31.1%** (26.6% to 36.2%) | 13.9% | 6.4% | 17.2% (12.5% to 21.9%) | 54.4% (46.1% to 62.6%) | 10 (5 to 10) |
| R2 | 1 per week | 0.132 (0.110 to 0.151) | 41 / 334 | **12.3%** (9.0% to 15.9%) | 2.0% | 0.9% | 10.3% (7.1% to 13.9%) | 24.3% (17.3% to 32.1%) | 10 (6 to 10) |
| R2 | 1 per month | 0.025 (0.020 to 0.031) | 17 / 334 | **5.1%** (3.0% to 7.8%) | 0.5% | 0.2% | 4.6% (2.4% to 7.2%) | 11.8% (6.7% to 17.6%) | 15 (5 to 15) |

Delay = time the first alarm could be issued (end of its 5-minute interval) minus the recorded time, among detected collisions; by construction it lies between -5 and +30 minutes.

## What the alarms were

| detector | allowed | alarms (runs) in the span | detecting a collision | false (clear zone) | unclear (collision within 3 km / 90 min, not a detection) | strict rate: every non-detecting alarm, per sensor per day | share of steps flagged |
|---|---|---|---|---|---|---|---|
| GB | 1 per day | 9541 | 206 | 6811 | 2524 | 0.957 | 1.59% |
| GB | 1 per week | 1827 | 107 | 1204 | 516 | 0.176 | 0.16% |
| GB | 1 per month | 479 | 61 | 261 | 157 | 0.043 | 0.03% |
| GB-own | 1 per day | 11884 | 162 | 8763 | 2959 | 1.202 | 2.84% |
| GB-own | 1 per week | 1788 | 76 | 1189 | 523 | 0.176 | 0.19% |
| GB-own | 1 per month | 486 | 28 | 285 | 173 | 0.047 | 0.04% |
| CNN | 1 per day | 10336 | 156 | 7518 | 2662 | 1.044 | 2.93% |
| CNN | 1 per week | 1627 | 77 | 1090 | 460 | 0.159 | 0.15% |
| CNN | 1 per month | 359 | 36 | 213 | 110 | 0.033 | 0.03% |
| R1 | 1 per day | 10594 | 140 | 7978 | 2476 | 1.072 | 3.47% |
| R1 | 1 per week | 1518 | 52 | 1013 | 453 | 0.150 | 0.39% |
| R1 | 1 per month | 336 | 24 | 195 | 117 | 0.032 | 0.08% |
| R2 | 1 per day | 10460 | 123 | 8289 | 2048 | 1.060 | 0.63% |
| R2 | 1 per week | 1505 | 40 | 1113 | 352 | 0.150 | 0.07% |
| R2 | 1 per month | 326 | 18 | 214 | 94 | 0.032 | 0.01% |

## Model against the classic rule (paired over collisions)

| allowed | model | R1 | model minus R1 (interval) |
|---|---|---|---|
| 1 per day | 41.3% | 30.5% | 10.8% (5.7% to 15.9%) |
| 1 per week | 23.4% | 12.0% | 11.4% (6.9% to 15.9%) |
| 1 per month | 15.3% | 6.9% | 8.4% (4.2% to 12.6%) |

## Split by rush hour and by daylight

| detector | allowed | group | collisions | share detected (interval) | no skill, other weeks | median delay, min |
|---|---|---|---|---|---|---|
| GB | 1 per day | rush hour | 169 | 47.3% (39.9% to 54.7%) | 24.2% | 10 |
| GB | 1 per day | other hours | 165 | 35.2% (28.0% to 42.5%) | 7.5% | 10 |
| GB | 1 per day | day | 267 | 45.3% (39.6% to 51.0%) | 19.7% | 10 |
| GB | 1 per day | night | 67 | 25.4% (15.0% to 36.2%) | 1.0% | 15 |
| GB | 1 per week | rush hour | 169 | 20.7% (15.1% to 27.2%) | 4.1% | 10 |
| GB | 1 per week | other hours | 165 | 26.1% (19.9% to 32.7%) | 2.7% | 10 |
| GB | 1 per week | day | 267 | 24.7% (19.7% to 30.0%) | 4.3% | 12 |
| GB | 1 per week | night | 67 | 17.9% (9.5% to 27.7%) | 0.0% | 6 |
| GB | 1 per month | rush hour | 169 | 13.6% (8.8% to 19.2%) | 1.7% | 10 |
| GB | 1 per month | other hours | 165 | 17.0% (11.7% to 22.7%) | 1.0% | 15 |
| GB | 1 per month | day | 267 | 15.0% (10.7% to 19.5%) | 1.7% | 12 |
| GB | 1 per month | night | 67 | 16.4% (8.3% to 25.4%) | 0.0% | 15 |
| R1 | 1 per day | rush hour | 169 | 31.4% (24.7% to 38.5%) | 18.5% | 5 |
| R1 | 1 per day | other hours | 165 | 29.7% (23.1% to 36.9%) | 6.8% | 5 |
| R1 | 1 per day | day | 267 | 32.2% (26.8% to 37.9%) | 15.0% | 5 |
| R1 | 1 per day | night | 67 | 23.9% (14.3% to 34.9%) | 3.5% | 11 |
| R1 | 1 per week | rush hour | 169 | 13.0% (8.3% to 18.5%) | 5.9% | 10 |
| R1 | 1 per week | other hours | 165 | 10.9% (6.5% to 16.0%) | 2.8% | 12 |
| R1 | 1 per week | day | 267 | 12.7% (8.9% to 16.9%) | 5.5% | 12 |
| R1 | 1 per week | night | 67 | 9.0% (2.8% to 16.4%) | 0.0% | 10 |
| R1 | 1 per month | rush hour | 169 | 7.7% (3.8% to 12.0%) | 1.3% | 20 |
| R1 | 1 per month | other hours | 165 | 6.1% (2.6% to 10.1%) | 0.0% | 12 |
| R1 | 1 per month | day | 267 | 6.4% (3.5% to 9.5%) | 0.8% | 20 |
| R1 | 1 per month | night | 67 | 9.0% (2.9% to 16.7%) | 0.0% | 14 |

## Sensitivity: distance D, and the lenient measure

| detector | allowed | D = 400 m: detected / in range, share (other weeks) | D = 800 m | D = 1600 m | lenient, D = 800 m: any flagged step in the window (other weeks) |
|---|---|---|---|---|---|
| GB | 1 per day | 87 / 251, 34.7% (13.9%) | 138 / 334, 41.3% (15.9%) | 176 / 362, 48.6% (23.9%) | 50.9% (24.5%) |
| GB | 1 per week | 55 / 251, 21.9% (3.5%) | 78 / 334, 23.4% (3.4%) | 86 / 362, 23.8% (5.3%) | 25.7% (4.7%) |
| GB | 1 per month | 39 / 251, 15.5% (0.9%) | 51 / 334, 15.3% (1.3%) | 63 / 362, 17.4% (1.9%) | 15.6% (1.5%) |
| R1 | 1 per day | 68 / 251, 27.1% (10.5%) | 102 / 334, 30.5% (12.7%) | 138 / 362, 38.1% (19.0%) | 51.2% (29.1%) |
| R1 | 1 per week | 29 / 251, 11.6% (4.2%) | 40 / 334, 12.0% (4.4%) | 60 / 362, 16.6% (5.4%) | 17.1% (6.2%) |
| R1 | 1 per month | 18 / 251, 7.2% (0.6%) | 23 / 334, 6.9% (0.6%) | 28 / 362, 7.7% (1.2%) | 8.1% (1.0%) |

## Verdict by the rule fixed in plan.md (section 7)

| detector | allowed | W1: at least 50% of the visibly slowed detected | W2: rate obtained at most 1.5 x allowed | W3: at least 2 x no skill (other weeks) and interval of the difference above 0 | verdict |
|---|---|---|---|---|---|
| GB | 1 per week | no (42.6%) | yes (0.142 vs 0.143) | yes (23.4% vs 3.4%) | **signal, but not a usable detector** |
| GB | 1 per day | yes (66.2%) | yes (0.806 vs 1.000) | yes (41.3% vs 15.9%) | **works** |
| R1 | 1 per week | no (27.9%) | yes (0.120 vs 0.143) | yes (12.0% vs 4.4%) | **signal, but not a usable detector** |
| R1 | 1 per day | yes (56.6%) | yes (0.944 vs 1.000) | yes (30.5% vs 12.7%) | **works** |
| R2 | 1 per week | no (24.3%) | yes (0.132 vs 0.143) | yes (12.3% vs 2.0%) | **signal, but not a usable detector** |
| R2 | 1 per day | yes (54.4%) | yes (0.981 vs 1.000) | yes (31.1% vs 13.9%) | **works** |

## Reinforcement-learning stage: when to raise the alarm

The policy decides, per sensor and every 5 minutes, to stay silent or raise an alarm (then 30 minutes of forced silence). It is compared with the same GB score used with a plain threshold and with a tuned persistence rule. All settings were fixed on May.

| detector | allowed false alarms per sensor | rate obtained, per sensor per day (interval) | detected / in range | share detected (interval) | no skill, other weeks | no skill, uniform | detected minus other weeks (interval) | share of the visibly slowed detected (interval) | median delay, min (interval) |
|---|---|---|---|---|---|---|---|---|---|
| Learned policy (fitted Q-iteration) [c = 0.012, margin = 0.5 x c] | 1 per day | 0.895 (0.774 to 1.012) | 152 / 334 | **45.5%** (40.1% to 50.9%) | 18.2% | 8.0% | 27.3% (22.0% to 32.9%) | 74.3% (66.9% to 81.5%) | 10 (5 to 10) |
| Learned policy (fitted Q-iteration) [c = 0.025, margin = 1.0 x c] | 1 per week | 0.125 (0.105 to 0.144) | 62 / 334 | **18.6%** (14.7% to 22.8%) | 2.6% | 1.2% | 16.0% (12.0% to 20.1%) | 30.1% (22.7% to 38.0%) | 10 (10 to 15) |
| Learned policy (fitted Q-iteration) [c = 0.1, margin = 0.5 x c] | 1 per month | 0.024 (0.019 to 0.030) | 32 / 334 | **9.6%** (6.6% to 12.9%) | 0.6% | 0.3% | 9.0% (6.1% to 12.4%) | 15.4% (9.8% to 21.8%) | 15 (10 to 20) |
| GB score, threshold + persistence (k of n) [1 of the last 1 steps] | 1 per day | 0.806 (0.666 to 0.931) | 138 / 334 | **41.3%** (36.2% to 46.4%) | 15.9% | 6.9% | 25.4% (19.9% to 30.8%) | 66.2% (58.0% to 73.7%) | 10 (5 to 10) |
| GB score, threshold + persistence (k of n) [1 of the last 1 steps] | 1 per week | 0.142 (0.122 to 0.163) | 78 / 334 | **23.4%** (19.2% to 27.8%) | 3.4% | 1.4% | 19.9% (15.4% to 24.8%) | 42.6% (34.3% to 50.8%) | 10 (10 to 15) |
| GB score, threshold + persistence (k of n) [2 of the last 4 steps] | 1 per month | 0.030 (0.025 to 0.036) | 42 / 334 | **12.6%** (9.3% to 16.2%) | 1.4% | 0.4% | 11.2% (7.7% to 14.9%) | 24.3% (17.7% to 31.7%) | 15 (15 to 20) |
| GB score, plain threshold [1 step] | 1 per day | 0.806 (0.666 to 0.931) | 138 / 334 | **41.3%** (36.2% to 46.4%) | 15.9% | 6.9% | 25.4% (19.9% to 30.8%) | 66.2% (58.0% to 73.7%) | 10 (5 to 10) |
| GB score, plain threshold [1 step] | 1 per week | 0.142 (0.122 to 0.163) | 78 / 334 | **23.4%** (19.2% to 27.8%) | 3.4% | 1.4% | 19.9% (15.4% to 24.8%) | 42.6% (34.3% to 50.8%) | 10 (10 to 15) |
| GB score, plain threshold [1 step] | 1 per month | 0.031 (0.026 to 0.036) | 51 / 334 | **15.3%** (11.7% to 19.5%) | 1.3% | 0.4% | 13.9% (10.2% to 18.0%) | 28.7% (21.2% to 36.3%) | 13 (10 to 18) |

Strict false-alarm rate (every alarm that does not detect a collision, per sensor per day): POLICY at 1 per day: 1.106; POLICY at 1 per week: 0.161; POLICY at 1 per month: 0.035; GBpers at 1 per day: 0.957; GBpers at 1 per week: 0.176; GBpers at 1 per month: 0.042.

### Does the policy beat the tuned rules? (paired over collisions)

Rule fixed in plan.md section 11: 'beats' only if the interval of the difference is entirely above 0 and the policy's false-alarm rate is not more than 10% above the comparator's.

| allowed | compared with | policy share | comparator share | difference (interval) | policy rate / comparator rate | median delay policy / comparator, min | verdict |
|---|---|---|---|---|---|---|---|
| 1 per day | GB score, threshold + persistence (k of n) | 45.5% | 41.3% | 4.2% (-0.3% to 8.4%) | 0.895 / 0.806 | 10 / 10 | **no difference shown** |
| 1 per day | GB score, plain threshold | 45.5% | 41.3% | 4.2% (-0.3% to 8.4%) | 0.895 / 0.806 | 10 / 10 | **no difference shown** |
| 1 per week | GB score, threshold + persistence (k of n) | 18.6% | 23.4% | -4.8% (-8.1% to -1.5%) | 0.125 / 0.142 | 10 / 10 | **policy loses** |
| 1 per week | GB score, plain threshold | 18.6% | 23.4% | -4.8% (-8.1% to -1.5%) | 0.125 / 0.142 | 10 / 10 | **policy loses** |
| 1 per month | GB score, threshold + persistence (k of n) | 9.6% | 12.6% | -3.0% (-6.0% to 0.0%) | 0.024 / 0.030 | 15 / 15 | **no difference shown** |
| 1 per month | GB score, plain threshold | 9.6% | 15.3% | -5.7% (-9.0% to -2.7%) | 0.024 / 0.031 | 15 / 13 | **policy loses** |

The learned policy as trained (margin 0), one line per false-alarm cost c:

| c | false alarms per sensor per day | strict rate | share detected | no skill, other weeks | median delay, min |
|---|---|---|---|---|---|
| 0.003 | 4.961 | 5.667 | 73.1% | 53.2% | 5 |
| 0.006 | 3.329 | 3.925 | 68.3% | 43.6% | 5 |
| 0.012 | 1.906 | 2.302 | 59.6% | 34.1% | 10 |
| 0.025 | 0.741 | 0.934 | 38.9% | 14.8% | 9 |
| 0.05 | 0.272 | 0.347 | 28.1% | 5.6% | 10 |
| 0.1 | 0.099 | 0.136 | 18.3% | 2.1% | 13 |
