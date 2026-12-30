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
