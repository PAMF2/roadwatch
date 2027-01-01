# Roadwatch: live freeway collisions and alarms for California (research prototype)

![The live page on 30 December 2026, with the previous default model: notice with that model's test numbers, map of logged collisions and alarms, side list](docs/screenshot.png)

*The picture predates the present default model. It was taken on 30 December 2026: its numbers (33.6 / 26.3 /
17.5%) belong to the model that shipped until 31 December (`--model r2`), and its side text says "unseen test",
a word the page no longer uses (see "Corrections"). It also predates the sorting of the logged collisions by the
delay measured now: the list in the picture is in the earlier order and shows no rank and no delay.*

Roadwatch reads the open 5-minute loop-sensor feed of Caltrans (nine districts, about 10,000 mainline stations) and
the public incident log of the California Highway Patrol. On a live map it shows:

1. **Logged collisions with measured impact**: each collision in the police log on a stretch with sensors, with what
   the sensors measure there (speed against usual, queue, minutes of slow traffic), sorted by the delay measured
   now. The police log says "collision"; roadwatch only measures. Beside it, each with its source: whether the
   log entry is still open, whether the loops say the road is still slow or flowing again, a Caltrans message
   sign that shows the crash (strict match), and blocking reported in the first 5 minutes.
2. **Sensor alarms**: places where a model sees traffic change in a way that often follows a collision.
3. **An explanation for every sensor alarm**, from open sources: a logged incident nearby or downstream, road
   works, recurring congestion, a message sign, or "unexplained". Unexplained means that nothing was logged
   nearby when the alarm came out; it does not mean that the sensors found something nobody has reported (see
   "When nothing is logged nearby").

This repository holds the product (root) and every study behind it (`research/`), including the ones that failed.
All of it was made on three days, 30 December 2026 to 1 January 2027.

An AI coding agent (Claude, anthropic/claude-fable-5-2) wrote this. No person has reviewed the code yet.

## Quick start

```
git clone https://github.com/PAMF2/roadwatch.git && cd roadwatch
pip install -r requirements.txt
python run.py
```

Then open <http://localhost:8787>. Python 3.11. Run so far on Windows only. The first scores come about half an
hour after a cold start. Details, options and how the page works: [`docs/PRODUCT.md`](docs/PRODUCT.md).

## Which model runs, and how to switch

Words used below. A **booster** is a model made of many small decision trees (gradient boosting); all models
here are boosters. A **manifest** is the small file in `model/` that names a model file, its thresholds and its
test records.

| command | model | fitted on | notes |
|---|---|---|---|
| `python run.py` | `model_r3_noD_big_030405060708101112` (**default since 2026-12-31**) | PeMS sensor data and state crash reports, 1-30 November 2026, nine districts | 600 trees of up to 63 leaves |
| `python run.py --model r2` | `model_r2_noD_030405060708101112` (default until then) | the same sources, 1-21 November 2026 | 200 trees of up to 31 leaves; the only model here with an audited sealed test |
| `python run.py --model round1` | `model_noD_040712` | the same sources, districts 4, 7, 12 | the first model |
| `python run.py --model xt203` | research booster | XTraffic 2024 (another dataset, **CC BY-NC 4.0**) | **not in this repository**, see below |

`--model NAME` reads `model/manifest_NAME.json`. When the model changes, the old model's alarms are set aside
(added to `data/alarms_<old model>.jsonl`, so switching back and forth loses none) and the last day is scored
again.

**Why the default changed.** A rule written before the measurement said: a new model becomes the default only if,
on 1 to 14 December 2026, it finds more collisions than the default at the default's own false-alarm rates, on the
mean of the three levels, with a 95% interval above zero and no level entirely below zero. The refit met it: +1.08
points on nine districts (interval +0.53 to +1.72; 1,980 collisions) and +2.15 on the six districts of the earlier
test (+1.31 to +3.04; 839 collisions). That is one to two collisions more in a hundred: a small gain.
(`research/model-integration/measure.md`, `plan.md`.)

**What that measurement is not.** It is not a sealed test. The same 14 days had been the sealed test of the
previous default, so several models had been scored on them before. The new thresholds were placed on the scores
of those days (without crash labels). One fit, one random seed. The refit is also nine days closer in time to the
test days, so "more days" and "more recent days" cannot be told apart. A clean test needs crash reports for days
after 14 December; none was scored. (`research/model-integration/compat.md`, section 4.)

**The research booster (`--model xt203`) is opt-in and its file is not here.** It was fitted on XTraffic 2024,
which is published under CC BY-NC 4.0: credit required, non-commercial use only. The code of this repository is
under the Apache License 2.0, which allows commercial use, so the booster file
(`model/xt203_e51_days203_big.json`, 14 MB) is listed in `.gitignore` and is not published with it. What is here:
its manifest, the code that builds its 127 inputs (`roadwatch/features_xt.py`) and the tests. No output of the
booster is here either: the two test files that hold its scores are left out, and the tests that need them are
skipped. Without the booster file, or without the `xgboost` package, `--model xt203` stops with a message that
says which one is missing. `xgboost` is not in `requirements.txt`; it is in `requirements-xt203.txt` (3.2.0, the
version the product was tested with; the booster was trained with 3.4.1). If you obtain
the file: use it, and alarms made with it, for research and other non-commercial purposes only. Whether a licence
on data binds a model fitted on it is not settled law; this repository takes the careful reading. On 2026 data it
is also **not better** than the models above (see "What did not help").

## Results

One row per test. "Sealed" = the model and thresholds were frozen in a file, then the period was scored once.
"Found" = share of collisions in range with an alarm at a station within 800 m, at thresholds that were set to allow
one false alarm per station per day / week / month. The false-alarm rate actually obtained is in brackets (allowed:
1.000 / 0.143 / 0.033 per station per day). Intervals and full tables: [`RESULTS.md`](RESULTS.md).

| study | data | sealed period | collisions in range | found, day / week / month level (false alarms obtained) | best baseline | no skill | who checked it |
|---|---|---|---|---|---|---|---|
| First version | 325 Bay Area sensors, speed only; crash reports | June 2017 | 334 | 41.3 / 23.4 / 15.3% (0.81 / 0.142 / 0.031) | rule "speed under usual": 30.5 / 12.0 / 6.9% | 15.9 / 3.4 / 1.3% | own scripts only |
| Crash reports 2026, round one | PeMS archive, districts 4, 7, 12; crash reports | 1-14 Dec 2026 | 1,142 | 40.0 / 28.6 / 17.3% (1.368 / 0.238 / 0.049) | 2017 model, thresholds set again: 34.3 / 18.5 / 11.7% | 15.8 / 3.3 / 1.0% | re-scored by the CPU-network study, same row; no audit |
| Crash reports 2026, round two (the default until 2026-12-31; `--model r2`) | PeMS archive, districts 3, 5, 6, 8, 10, 11; crash reports | 1-14 Dec 2026 | 839 | 33.6 / 26.3 / 17.5% (0.721 / 0.126 / 0.030) | 2017 model, thresholds set again: 33.7 / 19.9 / 12.0% | 12.7 / 3.3 / 0.8% (harder: 15.9 / 6.0 / 1.4%) | independent audit: confirmed, no leak found |
| **The default model** (refit: 30 days, larger) | the same six districts; crash reports | 1-14 Dec 2026, **not sealed** (the days had been opened before; thresholds placed on their scores) | 839 | 35.9 / 28.5 / 19.4% (0.726 / 0.118 / 0.029) | previous default: 33.6 / 26.3 / 17.5% | 10.0 / 2.7 / 0.8% | own scripts only |
| Dispatch log 2024 | XTraffic, 8 districts; highway patrol log | Dec 2024 | 9,774 | 31.4 / 22.5 / 14.9% (0.622 / 0.112 / 0.029) | rule "speed under usual": 24.9 / 12.0 / 5.7% | 12.7 / 3.2 / 0.9% | own scripts only |
| Dispatch log 2024, GPU round: stack of booster and corridor network | same | July 2024 | 8,863 | 34.8 / 26.4 / 16.8% (0.600 / 0.145 / 0.034) | booster alone: 33.1 / 24.6 / 15.6% | 14.1 / 4.6 / 1.3% | the study's notes and run log; no audit |
| Dispatch log 2024, GPU round, larger corridor network: stack | same | May 2024 | 9,875 | 42.9 / 27.4 / 18.3% (**1.003** / 0.141 / 0.033) | booster alone: 35.5 / 26.2 / 16.9% (**0.722** / 0.147 / 0.032) | 21.0 / 4.0 / 1.2% | stored result file only; no report, no audit |
| Autoresearch loop: larger booster on 203 days | same | Feb 2024 | 10,161 | 33.4 / 23.4 / 14.5% (0.586 / 0.123 / 0.027) | booster on 40 days: 31.4 / 21.7 / 13.3% (0.506 / 0.129 / 0.028) | 11.5 / 3.3 / 1.0% | own scripts only |
| Autoresearch loop: stack of booster and corridor network | same | Feb 2024 | 10,161 | 34.1 / 18.9 / 11.9% (0.902 / 0.140 / 0.036) | booster on 40 days, as above | 15.3 / 2.9 / 0.9% | own scripts only |
| Program search, frozen candidate | PeMS archive, district 4; crash reports | 1-14 Dec 2026 | 705 | 36.9 / 25.4 / 15.6% (1.292 / 0.208 / 0.038) | plain booster: 33.3 / 27.8 / 18.2% | 15.8 / 4.6 / 0.7% | own scripts only |
| CPU corridor network + booster, rolling thresholds | PeMS archive, districts 4, 7, 12; crash reports | 1-14 Dec 2026 | 1,142 | 36.5 / 28.3 / 18.8% (1.208 / 0.241 / 0.057) | booster, same threshold method: 39.1 / 28.2 / 18.3% | 14.3 / 3.4 / 0.8% | own scripts only |

How to read it:

- The rows are not like for like. The time window is 5 minutes before to 30 after the recorded time for crash
  reports, and 15 minutes before to 30 after the logged minute for the dispatch log. False alarms are counted
  against collisions only (crash reports) or against any logged incident (dispatch log).
- "In range" means a station within 800 m was measuring. In round one that is 1,142 of 2,478 collisions near a
  station; in round two 839 of 1,275.
- Round two is not a test on new places. The six districts' November was in the fit and in the thresholds; only
  their December had not been scored. The same fourteen days had been opened once for districts 4, 7, 12, and two
  choices (which days set the thresholds, no lane inputs) were made after that result. There is one opening mark
  and no version history.
- Round two beats the baselines at the weekly and monthly levels only. At the daily level it does not (33.6%
  against 33.7% for the 2017 model).
- The pooled false-alarm rate of round two hides two districts: 8 and 11 run at 2.2 to 2.5 times the allowed rate
  at the weekly and monthly levels.
- On all nine districts the default model runs over the allowance at the weekly and monthly levels: 36.7 / 30.2 /
  20.8% found at 1.053 / 0.180 / 0.043 false alarms per station per day (1,980 collisions), as the previous
  default did (1.038 / 0.189 / 0.045).
- A model can find more collisions simply by raising more alarms. In the May 2024 row and in the February 2024
  stack row the daily false-alarm rate is well above the baseline's, so the daily shares of those rows cannot be
  compared with their baselines (see "Corrections").
- Most alarms match no recorded collision: with the default model 1.2% / 5.3% / 12.7% of alarms found one (round
  two: 1.1% / 4.6% / 11.2%).
- The median alarm comes 9 / 10 / 13 minutes after the recorded time (default model; round two: 8 / 10 / 11),
  counting a value as known 5 minutes after its stamp. The delay of the public feed (about 8 minutes, observed)
  is not included.
- Every test is one period: one fortnight or one month.

## Corrections

Statements made earlier in this work, here or in its notes, that the later studies do not support as they stood:

1. **The May 2024 number for the corridor network was not a like-for-like comparison.** A corridor network is a
   small neural network that looks at a row of neighbouring stations over the last two hours. On sealed May 2024
   it found 44.9% of collisions at the daily level against 35.5% for the booster, but it raised 0.959 false alarms
   per sensor per day against the booster's 0.722. At the weekly and monthly levels, where the rates were equal,
   it was ahead by 1.0 point each (intervals -0.0 to +2.0 and +0.1 to +1.9). The only comparison made under an
   equal-rate rule is the autoresearch loop's: the same design, trained for 200 seconds, found 39.3 / 25.8 / 15.3%
   against 34.8 / 25.0 / 15.3% at the booster's own rates on 1-15 November 2024, which is +1.77 points on the mean
   of the three levels, all of it at the daily level (+4.5 / +0.7 / 0.0). Those fifteen days are the loop's search
   slice: the thresholds were chosen on them, so these shares are optimistic, for both models alike, and this is
   not a sealed number. **The stack built on that network then
   failed on sealed February 2024**: 0.52 points below the booster on the mean (interval -0.87 to -0.18), with 0.90
   false alarms per sensor per day against 0.51. No corridor network is in the product.
   (`research/2024-dispatch-log/gpu-round/may-2024/results.md`, `research/autoresearch-loop/results.md`.)
2. **90% precision is not established anywhere.** Precision = the share of alarm events that have a logged
   incident nearby. The strictest setting of the second-stage verifier measured 90.3% on one month (August 2024,
   interval 84.4 to 95.6%), after 84.7% on the month it was set on (November 2024), where its 90% target was not
   reached. One month, an interval that reaches the mid-80s, and a lenient yardstick: see the next section.
   (`research/precision-verifier/results.md`.)
3. **The camera does not confirm collisions.** A model trained on roadside stills tells congested traffic from
   free traffic on cameras it has seen; its "collision confirmer" does no better than that congestion score
   alone, and against congestion without an incident it is at chance (0.41, where 0.5 is a coin). With the camera
   added, the strictest thresholds reached 45% on 20 alarm events and 60% on 5, against 30% for the alarm alone on
   61; all intervals overlap. One day of stills, daylight only. (`research/camera-model/results.md`.)
4. **"Unseen test" said too much.** The audit of round two found that word too strong (the test districts'
   November was in the fit, and the days had been opened once for other districts). The page said "unseen test" in
   its side text, as the picture above still shows; the text here says "sealed test" for round two and "hold-out,
   not sealed" for the default model, and the page now says "hold-out test". The picture's old caption also
   promised a scoreboard, which the picture does not show.
   (`research/2026-crash-reports/audit/audit.md`, section 4.)
5. **The "unexplained, strong" alarms were not early detections.** The page, the product text and the replay of
   30 December called the strong alarms that nothing explained "the candidates for something nobody has logged
   yet", counted how many "got an incident logged later" with a "median lead", and called that count "the honest
   measure of early detection"; the replay concluded that one such alarm in three "was ahead of the log". The
   count used a wide rule (3 km on the route or up to 10 km down the road, 90 minutes) and no chance level. On
   the 2024 archive 2.9% of such alarms were followed by a log entry at the place within the hour, against 1.6%
   at the same place and clock on other weeks; on the product's own first 33 hours none of 33 was, while stations
   with no alarm reached 11% under the 3 km rule. The page now says "nothing logged nearby when the alarm came
   out", shows the count at the place and what chance gives beside the wide one, and calls the minutes the time
   to the next entry. (`research/sensors-first/results.md`; section "When nothing is logged nearby" below.)

## High precision: 90% is not established anywhere

Asked: can a strict tier be right nine times in ten?

Against the **dispatch log** (the lenient yardstick: any logged incident within 3 km on the same route, from 30
minutes before to 60 after the event):

| what | month it was set on | sealed month | events per day, 8 districts | share of collisions it covers |
|---|---|---|---|---|
| booster, strictest setting | Nov 2024: 81.0%, target 90% not reached | Dec 2024: 85.9% (77.1 to 93.3) | 3.0 | 0.84% of logged collisions |
| stack with the first corridor network | Nov 2024: 84.2%, not reached | July 2024: 83.8% (78 to 90) | 4.8 | 1.28% of logged collisions |
| stack with the larger corridor network | Nov 2024: 83.7%, not reached | May 2024: 82.4% (77.7 to 87.2) | 7.7 | 1.98% of logged collisions |
| second-stage verifier, strictest setting | Nov 2024: 84.7%, not reached | Aug 2024: 90.3% (84.4 to 95.6) | 4.6 | 1.90% of the collisions near a measuring sensor |

- The verifier is a second model that looks only at steps the first model already scores high. At an equal share
  of collisions found (5%) it raised precision by 12.2 points on August (interval +7.8 to +16.2). It does not find
  more collisions.
- Its 80% setting came out at 79.5% on August (75.8 to 82.7), at 18.3 events per day covering 5.62%.
- Chance alone gives 23.8% at the strictest setting (the same events against the log of other weeks): where the
  log is dense, a match is often luck.
- At the strictest setting 94.6% of the events that counted as true already had an incident in the log when they
  fired. At high precision the events mostly confirm what dispatch already holds.
- With a collision (not any incident) as truth, the strictest collision setting measured 84.5% on August (77.4 to
  90.5) at 2.7 events per day.
- The verifier is not in the product: it was built and tested on 2024 data with another first-stage model, and its
  training data is CC BY-NC.

Against **crash reports** (the strict yardstick: a recorded collision within 800 m):

- Round two's "confirmed" tier, aimed at 50%: **27%** on its sealed test (14 of 51 events, interval 16 to 42%; 45%
  with a 3 km match). Targets of 70, 80 and 90% were not reached on validation.
- The default model's "confirmed" tier: 42% (24 of 57 events, interval 28 to 56%) on the hold-out that is not
  sealed; 40% on nine districts (61 of 153, 32 to 48%).
- The study of where the detector works found no place or condition that does better: the most it reaches on
  1-14 December 2026 is 45% (38 to 53) for the 6 strongest events a day, which cover 2% of the collisions.
- The research booster on 2026 data, strictest threshold: 35 of 61 alarms (57%, interval 45 to 69%) against 28 of
  61 for the previous default at a threshold with as many alarms. The intervals overlap: a hint, not a result.
- Program search, district 4: 77.0% (67.7 to 87.5) at 4.4 events per day, with a wider match (any recorded crash
  within 3 km). 90% and 80% were not reached on validation.
- Camera added to the alarm: see "Corrections", point 3.

So: against the dispatch log a very strict tier measured between 82% and 90% in four different months, each time at
3 to 8 events a day over eight districts and for about 1 to 2% of the collisions. Against crash reports no tier
came close.

## Which logged collisions hold the delay

Asked: 10 minutes after a collision is logged, can the ones that will hold the delay of the next three hours be
told apart? Measured on the 2024 dispatch log with the XTraffic sensor arrays (CC BY-NC 4.0), sealed November and
December 2024, 13,297 logged collisions that have working sensors (`research/impact-triage`; tables in
`RESULTS.md`, section 17). Share of all the delay of the following 170 minutes that the first 5% of each order
holds, and how many collisions a day an operator must look at to cover half of it (218 a day in all):

| order | first 5% holds | collisions a day for half of the delay |
|---|---|---|
| the log entry alone | 16.8% (13.5 to 20.5) | 46 (39 to 53) |
| the log entry, the place and the clock | 21.8% (18.9 to 25.9) | 38 (32 to 45) |
| **the delay the sensors measure now, no model** (what the page sorts by) | 37.0% (31.9 to 43.7) | 18 (13 to 24) |
| a fitted model on top (not in the product: fitted on CC BY-NC data) | 42.1% (35.7 to 50.6) | 14 (10 to 18) |
| hindsight, the ceiling | 76.8% (66.8 to 92.3) | 5.4 (3.9 to 7.0) |

- The page sorts its logged collisions by that measured delay (`roadwatch/triage.py`). The model adds 5.1 points
  (2.4 to 8.4) and is not shipped.
- **Beside the delay, the row says what the road and two other sources show** (`RESULTS.md`, section 19;
  `docs/PRODUCT.md`, "Beside the impact"). "Still slow / flowing again" comes from the loops, not from the log:
  in 2024 the log entry closed within 10 minutes of the loops' return to usual for 18% of the queued
  collisions, and about half of the queues at collisions were background traffic. A Caltrans sign matched by a
  strict rule marked 25 collisions in 45 hours, 17 of them where no sensor works. Blocking reported in the
  first 5 minutes is a second sort key among the collisions without a sensor only. The last two rest on two
  to three holiday days: small samples, not tests.
- **Travel times on message signs are stored and shown, not used** (`RESULTS.md`, section 20; `docs/PRODUCT.md`,
  "Sign travel time"). The product fetched the sign feed every cycle and dropped the messages that show minutes
  to places ahead. On 1 January 2027, a holiday, 68 signs showed 170 such series, and 72 to 107 of the 681
  collisions with no working sensor lay on the stretch of one (district 4, where no loop has measured since
  30 December: 31 to 54 of 111). The minutes are now kept per change, and a collision with no working sensor
  shows "sign travel time, not tested: N min to X", with the lowest minutes of 14 days once the sign has been
  read on 5. It gives no rank and no class: of 33 collisions with minutes
  before and after, 12% showed a rise against 10.8% of moments with no collision, on a holiday. The test is
  planned and not run (`research/sign-times/plan.md`); it needs 10 ordinary weekdays. Where a sign's stretch
  ends is not in the feed: an independent review found 38 of 231 matches on the wrong road (15 of 134 among
  the collisions with no working sensor), all where the end had been placed from the minutes, so the page shows
  those only with the sign at most 5 miles before the collision (about a third of the rows are kept; all are
  stored; none wrong among 72 shown in the re-review).
- **A feed outage now shows as an outage.** The top line of the page gives, per district, the share of
  stations measuring; districts 4 and 8 stood at 0% on 1 January 2027 while their files kept coming.
- **The delay was measured on the wrong side of the collision on three routes.** Postmiles were taken to grow
  north and east; in the station table they grow westward on I-580 and I-780 and southward on SR-71. Read from
  the table since 1 January 2027. On 30 December, with district 4 still measuring, four collisions on I-580
  changed place in the list (30, 8, 1, 6 to 2, 10, 9, 4); no value changed on any other route (`RESULTS.md`,
  section 20).
- **Only half can be ranked**: 53% of the logged freeway collisions of 2024 had the sensors for it (district 7: 37%).
- **The order reads the state of the road more than the collision.** Of the collisions that turned heavy, 38% had
  no visible queue at 10 minutes, and no order found them (the first 5% of the model's order holds 7% of those).
  About a third of the "heavy" class is congestion that was there whatever was logged.
- No threshold says "this collision will be heavy" with 90% or 80% precision: the 80% threshold held 66% (52 to
  79) on the test, for one collision every two days.
- **Not confirmed on 2026.** The product's own log overlapped 29 hours of its sensor data (267 collisions, three
  heavy ones): no order could be told apart from another. The product differs from the study in ways that are
  untested: it ranks every log entry (the study merged the entries of one collision) and works out the position
  from coordinates (the 2024 log gave a postmile). It now stores what a 2026 test needs.
- Nothing shows that an operator with the sorted list does anything different.

## When nothing is logged nearby: the sensors are rarely first

Asked: when a strong alarm fires and the log has nothing nearby, how often is an incident logged at that place
afterwards, and how far above chance is that? Measured on the 2024 dispatch log with the XTraffic sensor arrays
(CC BY-NC 4.0), the model and levels of the 2024 study, every choice made on November 2024 and December 2024
reported (`research/sensors-first`; tables in `RESULTS.md`, section 18). "Silent" = no log entry of any type
within 3 km on any road from 90 minutes before the alarm to 5 minutes after. "Followed" = an entry within 800 m
on the same route and direction in the next 60 minutes. December 2024, 8 districts:

| level | silent alarms a day (share of the level) | followed within 60 minutes | same place and clock on other weeks | equally slow moments, not flagged |
|---|---|---|---|---|
| monthly (where the product's "strong" starts) | 100 (48%) | 2.9% (2.3 to 3.4) | 1.6% | 2.0% |
| a stricter level (24 alarms a day in all) | 6.8 (28%) | 5.7% (2.4 to 9.0) | 0.8% | 1.3% |
| the three strictest (3 to 6 alarms a day) | 0.2 to 1.1 | 0 of 34, 0 of 27, 0 of 7 | 2.0 to 2.9% | 0 to 1.1% |

- **The log is almost always first.** At the strict levels 72% to 92% of alarms already have an entry within
  3 km when they fire.
- **The excess over chance is real and about one point** at the monthly level (+1.3 points over other weeks,
  0.7 to 1.9; +0.9 over equally slow moments, 0.3 to 1.4). For collisions alone it is not separable from equally
  slow traffic (1.4% against 1.3%).
- **No level comes near one half.** The best of 142 settings on November (11.8%, 8 of 68) gave 0 of 43 in
  December.
- **Half of the alarms never followed have a log entry, just not there**: for 27% an incident had been logged
  farther down the same road before the alarm (the station is in its queue). 18% are the tail of usual
  congestion. 4% (about 4 a day) are a sustained slowdown starting at the station with nothing logged anywhere
  near; whether those are events the log never got cannot be told from these data.
- Read one by one, 6 of 30 followed alarms looked like an event the sensors saw first; 13 were coincidences.
- The time from the alarm to the entry is 25 minutes at the median in the archive. It is not a lead over the
  first call: the logged minute is the call, and the live feed adds its own delay.
- **The product's own count said more than it knew.** Its "unexplained, strong" tier showed 16 of 32 with "an
  incident logged later, median lead 35.5 minutes". Under the rule above none of the 33 stored events was followed
  at the place within the hour (33 hours, two days of storm; description, not a test). The page now shows both
  counts and what the same counts give without an alarm.
- Not measured: whether a never-followed alarm was real; stalled vehicles and debris (not types of the 2024
  file); roadwork from lane closures; weather; anything on 2026 beyond those 33 hours.

## What helped

- **More training days together with a larger model, twice, and by little.** In the 2024 study the booster on 203
  days with more and larger trees found 33.4 / 23.4 / 14.5% on sealed February 2024 against 31.4 / 21.7 / 13.3% for
  the booster on 40 days: +1.63 points on the mean (interval +1.16 to +2.15) at about the same false-alarm rates.
  In the product's own data, 30 days and three times the size gave +1.08 points (+0.53 to +1.72) on a hold-out
  that is not sealed.
- More days alone or more size alone showed nothing in the product's data: 0.00 points (-0.69 to +0.72) and +0.07
  (-0.92 to +0.97). In the 2024 study, 488 days gave the same as 203 (25.65 against 25.66 on the search days).

## What did not help

- **Corridor network on CPU** (7 stations x 95 minutes): alone 22.7% at the weekly level against 28.2% for the
  booster; stacked with the booster +0.1 point at the weekly level and -2.5 at the daily level (interval -4.3 to
  -0.9). 1,142 collisions.
- **First corridor network on GPU** (9 stations x 90 minutes, dispatch log): alone 23.2% against 24.6% at the weekly
  level on sealed July (-1.4 points, interval -2.2 to -0.5). Stacked with the booster: +1.7 / +1.8 / +1.2 points
  (intervals 0.9 to 2.5, 1.3 to 2.4, 0.8 to 1.6) at about the same false-alarm rates.
- **Larger corridor network** (13 stations x 120 minutes): see "Corrections", point 1. A gain at the daily level
  for a user who accepts about one false alarm per sensor per day, lower precision of the strict events (67.6%
  against 71.0% at 5% of collisions found), and a stack that failed on its sealed month.
- **The research booster on the 2026 feed**: at the previous default's false-alarm rates it found 4.4 points fewer
  collisions at the daily level (interval -6.0 to -2.7), with no clear difference at the weekly (-0.2, -1.3 to
  +0.9) and monthly level (-0.4, -2.3 to +1.4); -1.65 on the mean (-2.58 to -0.72). 1,980 collisions. A model
  trained on 2024 data from another source is behind a model trained on the feed itself.
- **30-second per-lane data.** PeMS also publishes raw 30-second values for each lane. Does that show collisions
  that 5-minute data hides? District 12, 297 collisions: 48.1% visible against 48.8% with 5-minute data (-0.7
  points, interval -4.4 to +4.0), at a threshold that 16% of collision-free windows also pass. At a stricter
  threshold (5%) it gave +5.7 points (+1.7 to +10.1), from the finer time step and not from the lanes; district 8
  did not repeat it (+3.3, -3.3 to +9.8; 245 collisions). The rule fixed in advance asked for 8 points.
- **The rest of the automatic search** (49 experiments, each scored by one fixed function; differences on the
  mean of the three levels, where 0.30 is the noise): sensors on carpool lanes and ramps -0.23; other labels
  (impact-based -1.07, other incident types -0.23, queue upstream -3.57); self-training -0.93; synthetic
  incidents -1.76 and -0.20; four ways of learning "normal traffic" first +0.01 to -0.25; a learned
  fire / wait / dismiss rule -3.1; thresholds per traffic state +0.21; longer history +0.28; a graph network
  17.92 against 20.41 for the plain corridor network.
- **Tricks around the verifier**: adding the hardest false cases to its training -30.5 points of precision (those
  cases are mostly real incidents matched too strictly); synthetic incidents -0.1; a learned stopping rule -0.7
  against the best simple rule.
- **Gates and exclusions** (do not alarm in a recurring bottleneck hour, when already congested, on the worst
  stations, without a neighbour also alarming, thresholds per district): each lowers false alarms but loses more
  collisions than the unchanged detector loses when its one threshold is raised to the same false-alarm rate
  (-1.5 to -10.7 points on 1-14 December 2026). The one neutral rule: the worst 5% of stations on the monthly
  threshold.
- **Camera model**: see "Corrections", point 3.
- **Program search** (22 candidate programs): the frozen candidate was not shown to be better at the daily and
  weekly levels (+3.5, interval 0.0 to +6.9; -2.4, -5.2 to +0.4) and was worse at the monthly level (-2.6, -4.6
  to -0.5). 705 collisions.
- **Inputs from recent papers** (fundamental diagram, change point, shock wave, recurrent part removed): at the
  weekly level +0.2 / +0.2 / -1.3 / -2.3 points; no interval lies above zero. Validation only, 522 collisions.
- **Thresholds that follow the last 7 days**: in the research test the false-alarm rate ended at 1.21 / 1.69 / 1.73
  times the target in December, against 1.37 / 1.66 / 1.48 for fixed thresholds. Replayed in the product on 30
  December 2026 it moved the rates further from the target (1.60 / 0.343 / 0.133 against 1.36 / 0.285 / 0.107), so
  it is off in every manifest.
- **Lane inputs**: -0.1 point at the weekly level on the sealed test (interval -1.6 to +1.3).
- **Blind camera check**: alarms kept when the camera showed an incident or congestion were right 18% of the time
  (6 of 33, interval 9 to 34%) against 14% for the alarm alone (27 of 187, 10 to 20%). No gain shown. One rainy
  morning, one judge.
- **Reinforcement-learned alarm policy** (2017 data): 18.6% against 23.4% for a plain threshold at the weekly level
  (-4.8 points, interval -8.1 to -1.5).

## Where it works and where it does not

From `research/where-it-works`: 22 hypotheses written before the numbers, read on 1-14 December 2026 (round-two
model, 1,980 collisions) and December 2024. Those periods had been opened before, so this is confirmation, not a
blind test. Shares found are at the weekly level unless said.

- **Stronger**: wide road (4 or more lanes), traffic flowing at 50 mph or more, two sensors in range: 49% found
  at the daily level (interval 43 to 55; 0.95 false alarms per station per day there), against 32% elsewhere (at
  0.72). At the weekly level: collisions with an injury 41%, with a tow 44%, with both 49%; without injury 23%.
  Rear-end collisions 36%.
- **Weaker**: light traffic on roads of 3 lanes or fewer: 11% found, and 16% of all collisions happen there. No
  alarm there does not mean no crash. Collisions 600 to 800 m from the nearest measuring station: 20%, against
  31% within 400 m.
- **Why it misses**: 57% (2024) to 67% (2026) of the missed collisions show no visible change at the sensor at
  all. A collision that does change traffic is found 39 to 50% of the time.
- **Where false alarms come from**: hours when a place is slow every week are 5% of station time and give 26%
  (2026) to 40% (2024) of the false alarms. The worst 5% of stations of one period give 18 to 27% of the next
  period's.
- **Precision does not rise in the strong places**: there too 5 to 6% of weekly-level alarm events match a
  recorded collision.
- **What an alarm is still good for** (2024, complete dispatch log): in the 30 to 60 minutes after a weekly-level
  alarm, collisions upstream are 1.58 times as frequent as at the same place and clock in other weeks (interval
  1.34 to 1.82). On the 2026 crash reports the same ratio is 1.22 (0.86 to 2.0): not established on 14 days.

## What limits it

- **Most collisions leave no clear mark at the nearest sensor.** In the dispatch-log study 35.4% of collisions in
  range slowed a near sensor by 20% or more (interval 32.5 to 38.2%), and the same places did so on 16.4% of other
  weeks. In the 2017 study it was 41% against 22%. Of the visibly slowed ones the 2024 model found 57 / 48 / 33%.
- **About half of the mainline stations are estimates, not measurements.** Observed: on the first live afternoon
  5,183 of 10,073 mainline stations were measuring; in the sealed tests about 1,910 of 5,281 (round one) and 2,943
  of 4,800 (round two) measured per day. A collision next to an estimated station cannot be found.
- **Crash reports are about 75 to 80% complete** when a study runs (the owner's figure; assumed, not measured
  here). 15% of the crash rows of the test days have no usable coordinates (measured by the audit). Some "false
  alarms" are therefore real crashes, and precision against crash reports cannot be shown above about 75 to 80%.
- **Thresholds drift.** Thresholds set in a holiday week gave 1.4 to 2.2 times the allowed rate in December (round
  one). On the first live afternoon the product ran at 1.39 / 0.325 / 0.131 false alarms per station per day, two to
  four times its test rates (a holiday week, 404 station-days, previous default).
- **The default model has no clean test** (see "Which model runs").
- **It is late.** Add about 8 minutes of feed delay to a median of 9 to 13 minutes. Dispatch usually knows sooner.
  Where the log has nothing yet, an alarm is seldom the first sign of something: 3 in 100 such strong alarms got
  a log entry at the place within the hour in December 2024, against 2 in 100 by chance.
- **Every 2024 result rests on XTraffic**, one dataset of one year, and on the dispatch log as truth; every 2026
  result rests on at most 14 days of crash reports.

## What was started and not finished

- A fifth batch of the automatic search is written and was not run: the sealed month had been opened, so whatever
  it found would be untested (`research/autoresearch-loop/results.md`, "Stop").
- Training the camera model end to end on a GPU, and on video: a notebook is written
  (`research/camera-model/colab/train.ipynb`) and has no result here. The stills it needs are private.
- A re-test of the default model on days after 14 December 2026.
- A 2026 test of the delay order of the logged collisions: the product stores the rows and arrays for it from the
  day it is restarted with this version; nothing is measured yet.
- The repaired `queue10` tier of the first GPU round (`xt_gpu2.py`) has no published result.
- A 2026 test of the alarms with nothing logged nearby: it needs about 1,500 such alarms and three weeks of
  stored log before them (mid-February 2027 at the earliest). The product counts them from the day it is
  restarted with this version; what it would have to store beyond that is listed in
  `research/sensors-first/handover.md`, section 3, and is not stored yet.

## What it is not

- It is not validated for dispatch. Nothing is sent to any agency, and it must not be wired to one as it is.
- A sensor alarm means "unusual slowdown here", never "collision here".
- The "confirmed" tier is the strictest sensor tier, not a verified one.
- It does not look at camera pictures. The page links the nearest Caltrans camera so that a person can look. The
  camera model, the verifier and the corridor networks of the studies are not part of the product.
- It does not cover city streets, ramps, or districts 1, 2 and 9.

## Sources and licences

| what | where | terms |
|---|---|---|
| 5-minute station data, live and archive; 30-second raw data; station table | [Caltrans PeMS feeds](https://pems.dot.ca.gov/) | open without login; Caltrans [conditions of use](https://dot.ca.gov/conditions-of-use) |
| incident log (live) | California Highway Patrol via [Caltrans QuickMap](https://quickmap.dot.ca.gov/) | same conditions; not redistributed here |
| crash reports 2017 and 2026 | California Crash Reporting System (CCRS), dataset `ccrs` on [data.ca.gov](https://data.ca.gov) | "Other (Public Domain)" as stated there; not redistributed here, only counts appear |
| PEMS-BAY speeds (2017 study) | [Zenodo record 5146275](https://zenodo.org/records/5146275) | CC BY 4.0; not redistributed here |
| XTraffic 2024: sensors and dispatch log (2024 studies, autoresearch loop, verifier, the opt-in research booster, the delay-ranking study whose percentages the page quotes under its list of logged collisions, and the study of alarms with nothing logged nearby whose percentages the page quotes in its scoreboard) | Gou et al., TraffiDent / XTraffic, [Kaggle `gpxlcj/xtraffic`](https://www.kaggle.com/datasets/gpxlcj/xtraffic), [GitHub](https://github.com/XAITraffic/XTraffic) | **CC BY-NC 4.0**: credit required, non-commercial use only. Cited and linked. Not here: any file of the dataset, any model fitted on it, any score such a model gave. Here, and under that licence: result numbers and tables of the 2024 studies, among them per-sensor counts in `research/where-it-works` (see `research/README.md`) |
| travel times shown on message signs (kept by the product since 2027-01-01) | Caltrans CWWP2 [changeable message signs](https://cwwp2.dot.ca.gov/changeable-message-signs.html) | as read by the source hunt of 2027-01-01: "These files are available for integration into your application ... There is no charge for the use for this data."; Caltrans [conditions of use](https://dot.ca.gov/conditions-of-use): "information presented on this website, unless otherwise indicated, is considered in the public domain."; not redistributed here beyond 18 sign messages in `tests/fixtures/` |
| camera lists and stills; lane closures; message signs | [Caltrans CWWP2](https://cwwp2.dot.ca.gov/documentation/cctv/cctv.htm) | the page loads stills in the browser and never stores them; the stills collected for the camera study are private and not here; no still is in this repository |
| image models used by the camera study | DINOv2 ViT-S/14 (`facebook/dinov2-small`, Apache-2.0), ResNet18 (torchvision, BSD-3-Clause) | downloaded by the scripts; no weights here |
| rain (study of where it works) | [Open-Meteo](https://open-meteo.com/) historical weather API | CC BY 4.0; not redistributed here |
| map tiles | © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL | attribution on the map |
| map library | [Leaflet](https://leafletjs.com/) 1.9.4 in `web/vendor/leaflet/` | BSD 2-Clause |
| this code and text | | Apache License 2.0 (`LICENSE`) |

This repository holds no raw data beyond small feed samples used by the tests (`tests/fixtures/`). It does hold
small pieces of Caltrans data: the station tables `model/stations.csv` and `model/stations_xt.csv`, the feed
samples and saved test cases in `tests/fixtures/`, a list of 270 station numbers in
`research/where-it-works/worst_stations_2026.csv`, and the three model files in `model/`, which were fitted on
PeMS data and CCRS crash reports only. The test cases under `tests/fixtures/xt/` hold 2026 Caltrans values and the
inputs computed from them; `tests/fixtures/equality/expected*.npz` hold scores of the three model files above.
The terms are a reading of the published pages on 2026-12-30 and 2026-12-31, not legal advice.

## Repeat a study

Each folder under `research/` has its plan (written before the numbers), its results, its figure and its scripts.
The data is not included; [`research/README.md`](research/README.md) says what to download, where to put it and
which commands to run for each study.

| folder | what |
|---|---|
| `research/2017-first-version` | June 2017, 325 sensors; also the reinforcement-learned alarm policy |
| `research/2026-crash-reports` | both rounds, the transfer check, and the audit in `audit/` |
| `research/2024-dispatch-log` | December 2024; the GPU rounds in `gpu-round/` (July 2024) and `gpu-round/may-2024/` |
| `research/program-search` | 22 candidate programs under one evaluator |
| `research/cpu-network-and-thresholds` | corridor network on CPU, rolling thresholds |
| `research/arxiv-inputs` | papers read and four input groups tried |
| `research/camera-blind-check` | blind check of camera stills (text and numbers only) |
| `research/techniques-survey` | notes on methods and open data |
| `research/autoresearch-loop` | 49 automatic experiments, sealed February 2024; the 30-second per-lane check |
| `research/precision-verifier` | second-stage verifier, sealed August 2024 |
| `research/where-it-works` | 22 hypotheses on where the detector is strong and weak |
| `research/camera-model` | camera model trained on roadside stills (code, text and numbers only) |
| `research/model-integration` | the measurement behind the present default model and the opt-in research booster |
| `research/impact-triage` | which logged collisions hold the delay: rankings at 10 minutes after the log, sealed November-December 2024 (no models, no working tables) |
| `research/sensors-first` | alarms with nothing logged nearby: what follows them, against two chance levels; levels fixed on November, reported on December 2024 (no working tables) |
| `research/sign-times` | the plan of a test that has not been run: do the travel times on message signs rank the delay of a logged collision (plan only; no script, no result) |

Tests of the product: `python -m unittest discover -s tests`, or `python -m pytest tests -q` (name the folder:
plain `pytest` would also collect the research scripts). 95 tests; on 2027-01-01, Windows, Python 3.11, in a clone
of this repository without `xgboost`: 91 pass, 4 are skipped (2 need the research booster file, its two score files
and `xgboost`, none of which is here; 2 need research data). The 17 added last (2027-01-01, sign travel times)
cover the reading of 13 real sign messages (travel times in the four layouts seen, road numbers written against
the minutes, and signs that show something else, on one page or two), one stored row per change with the lowest
minutes, five real signs that share one index, the routes whose postmiles grow west or south, the match of a
collision to a sign's stretch (direction, upstream, inside and outside, the junction rule, what the page may
show, the order of several matches), the row stored at log + 10 with and without loops, and the share of
stations measuring per district with the three steps an outage needs. Of the 11 added on 2027-01-01 with the unexplained tier and the memory bounds, 2 cover the count of
incidents logged at the place (narrower than the wide rule in distance, direction and time) and the chance
reference (other measuring stations at the same minutes, the same station on other stored days); 2 cover the
matching of alarms to the incident log (window edges, radius, a log that is not in time order); and 7 cover what
one cycle may hold in memory now that the logs are kept longer than the period the scoreboard is about: the
resampling in blocks gives the numbers of one draw and stays small, the readers of the incident log and of the
alarms keep the rows of their period and count the whole file, alarms are read back as far as the events of the
period need and no further, the scoreboard is handed no row from before its period, the rows of the last hours
are held without the older ones, and the detector remembers the alarms of the last 23 days only. The 15 added with the delay order cover the delay
measurement on a made-up road (all four directions, stations that do not measure or have no usual speed), the
order of the list with the unranked last, the page's 3-hour request holding every rank, the inferred direction,
the row stored once at 10 minutes after the log, the two retentions, the log lines kept as codes without their
text, the class going down again, and the alerts keeping their own order under the rate limit. The 12 added with
the road state (2027-01-01) cover the strict sign match (direction, a road named in the text, upstream only,
the time edges), the codes read from the dispatcher's lines per incident (blocking that is denied or doubted is not
blocking), the close time (stored once when the
entry leaves the feed, not when a fetch fails or comes back cut), the still slow / flowing again states, and
the blocking marker as a sort key among the collisions without a sensor only.
