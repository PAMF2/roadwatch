# Plan: autoresearch loop for the freeway collision detector

Written 2026-12-30, 18:10 machine time, **before any score, share or ceiling of this folder was computed**.
Seen so far: the files of the earlier rounds (their plans, results and code), the header and first rows of one
30-second raw file (format only), the column names of the 2026 crash file, counts of crashes per day and
district in the prepared 2026 base (to choose the district and days of the 30-second check).
Later additions are dated and appended; nothing above them is changed once the first number exists.

Loop (after Karpathy's autoresearch): propose one change, run it under a fixed wall-time budget, keep it only if
a fixed metric improves, write down what was learned, repeat. The metric, the budget, the split and the
evaluation code are fixed here and are not changed by any experiment.

## 1. Base of the loop: XTraffic 2024 (same data rules as `../2024-dispatch-log/plan.md`)

Mainline sensors with coordinates; speed 0 = missing; a step whose speed equals the speed one week earlier at
this step and the step before is a PeMS estimate and is set to missing; usual value = median of the same step of
the week over the previous 6 weeks (at least 3), 3-step mean; neighbours = next measuring sensors on the same
route and direction, 3 miles per hop; alarm time a = stamp + 5 min. Collision = log type containing "collision"
or "hit and run". Near = same route and direction (either when the log gives none), at most 800 m. In range = a
near sensor measuring in at least 6 of the 10 steps of the window. Alarm = flagged step with no flag on that
sensor in the 30 minutes before. Found = a near sensor starts an alarm from 15 minutes before to 30 minutes
after the logged minute. False alarm = alarm with no incident of any type within 3 km and 90 minutes; rate per
clear sensor-day. Alarm event = alarms on the same route and direction at most 3 km and 15 minutes apart,
merged; an event is true ("any") when an incident of any type was logged on the same route number within 3 km,
from 30 minutes before to 60 minutes after it; ("collision") the same with a collision.

## 2. Split

| span | dates (2024) | who may see it |
|---|---|---|
| warm-up | 1-21 Sep | earlier weeks for the usual value only |
| **train** | 22 Sep - 31 Oct | every experiment: fitting, inner tuning (an experiment that needs to tune something uses **fit 22 Sep - 20 Oct, tune 21-31 Oct**), labels |
| extra train months | 22 Mar - 31 Aug 2024 (March from the 22nd: the profile needs 3 earlier weeks) | learning-curve experiments; incident counts of 1 Mar - 21 Sep for location priors |
| **search-validation** | **1-15 Nov** | the fixed metric; the loop keeps or drops on this number |
| **confirmation** | **16-30 Nov** | once per batch: the bar and the best two experiments of the batch (rule below), thresholds frozen on the search slice |
| **sealed test** | **February 2024** (January 2024 only as earlier weeks for its profile) | once, at the very end, for the bar and the final winner; no agent has scored this month |

Not used at all by this loop: July, August, May, December 2024 as test months (other rounds opened them);
June to August and March to May are used here only as extra *training* months. January and February 2024 are
never trained on. The incident rows of February are not read before the freeze file of the final run exists.

An experiment may not use the incident log of the scored span as an input (a detector that fires when the log
says "collision" is not a detector). Incident logs dated before the scored step by more than 24 hours may be used
as history (location priors).

## 3. The fixed metric (function `evaluate()` in `ar_runner.py`; its source hash is printed by every batch)

An experiment returns a score per sensor and 5-minute step of the search slice (NaN = no alarm possible).

- **M = mean of the share of in-range collisions found at the three false-alarm levels** (1 per sensor per day,
  per week = 1/7, per month = 1/30.4; main false-alarm definition). At each level the threshold (and persistence
  k = 1 or 2) is the one with the most collisions found among a fixed grid with false-alarm rate <= the level,
  chosen on the search slice itself (this is how the earlier "validation" numbers 32.7 / 23.9 / 14.8 were made;
  it is optimistic by construction, equally for every experiment; the confirmation slice uses the thresholds
  frozen here).
- **P5, P20 = precision ("any" definition) of the alarm events at 5 and at 20 events per day** over the 8
  districts (the highest threshold-ordered set of flagged steps whose merged events number at most 5 or 20 per
  day of the slice; k = 1). The collision precision and the chance precision (log moved by whole weeks) are
  printed beside.
- Printed beside, as guards: the no-skill share a2 (same alarms against collisions moved by whole weeks, mean of
  the three levels) and **skill = M - a2**; the false-alarm rates obtained; the paired difference to the bar of
  the same batch with a day-bootstrap interval.

**Keep rule.** An experiment is a *gain* when (i) it ran inside the budget, (ii) M is above the bar's M of the
same batch by more than the noise floor, and (iii) its skill (M - a2) is not below the bar's skill. The noise
floor = twice the absolute difference between the two bar runs of batch 1 (different seed and negative sample),
at least 0.3 points. For the precision target an experiment is a *precision gain* when P5 and P20 are both above
the bar and the sum of the two differences exceeds 8 points (75 and 300 events: one standard error is about 5
and 2.5 points). Gains are confirmed on 16-30 Nov before anything is claimed.

**Confirmation rule (mechanical, inside the runner).** After the batch table is printed, the two experiments
with the highest M among those that satisfy (i)-(iii) are scored on 16-30 Nov with their search thresholds, with
the bar beside. If no experiment satisfies the rule, the confirmation slice is not touched in that batch.
In batch 1 the noise floor is not known before the batch ends, so the runner uses the measured difference of
its two bar runs.

## 4. Budget

**6 minutes (360 s) of wall time per experiment on the Colab T4**, from the call of `exp_NN(ctx)` to the return
of the search-slice scores: feature building, every fit (pretraining included), scoring. Over budget = recorded as
failed, whatever its metric (the number is printed but is not eligible). Not inside the budget, timed and printed
apart: the shared data services of the runner that are computed once and cached on disk (downloads, cleaning,
profiles, extra sensor types, the collision index) and the evaluation itself. Something computed once and shared
by several experiments of a batch (for example a pretrained encoder) is charged in full to each of them.
SMOKE runs (one district, three days per span, CPU) test the code path only; their numbers mean nothing.

## 5. The loop

- `ideas.md`: ranked ideas with expected gain and cost, updated after every batch.
- Batches of 8-12 experiments. `journal.md`: one entry per experiment, written before the run (reason, what
  would count as success) and completed after (number, what it taught), failures included.
- The searcher from batch 2 on is a **bandit over idea families** (Thompson sampling, Gaussian posterior per
  family, reward = M minus the bar's M of the same batch in points, known noise = the measured floor): it
  decides how many slots each family gets in the next batch; the concrete mutation inside a family is written by
  hand from the journal (combine winners, change one thing). Arm statistics are logged in the journal. At least
  two slots per batch are kept for families never tried (forced exploration), and one for the bar.
- At least 3 batches; stop early only if two batches in a row give nothing above the noise floor.
- End: the final winner (highest confirmed M; if nothing was confirmed, the bar) is frozen with its search
  thresholds, February 2024 is scored once (winner and bar), `results.md` is written.

## 6. Decisive check before the loop: 30-second per-lane data against 5-minute data (2026, local, small)

Question: do the Caltrans 30-second per-lane raw files show collisions that the 5-minute station data hides?

- Data: district 12 (Orange County), midweek days of November 2026 downloaded one at a time from
  `https://pems.dot.ca.gov/feeds/clhouse/d12/2026/11/text/station_raw/` (list in `raw_sources.txt`); the
  5-minute files of the same days and stations already parsed in `../2026-crash-reports/work/day/`; crash
  reports and crash-station pairs (800 m, same route, same direction when known) from that base
  (`work/crashes.csv`, `work/pairs.npz`; recorded crash time).
- Unit: crash-station pair with data in the window; a collision counts once (best of its stations). Window = 15
  minutes before to 30 minutes after the recorded time (the window of the detector).
- **Placebo** = the same station and the same clock window on each of the other downloaded days of the same
  kind (Monday-Friday, no holiday). "Usual" for any statistic = median over the other days (leave the scored
  day out; for a placebo day, leave that day out too).
- Statistics, fixed before looking:
  - 5-minute station data: (A) the old ceiling rule, speed at most 0.8 x usual at some step of the window;
    (A2) largest fall of speed against usual; (B) largest rise of occupancy against usual; (C) largest shortfall
    of flow against usual, in Poisson units.
  - 5-minute per-lane data (already in the 2026 base): (D) largest lane-to-lane speed spread minus usual; (E)
    lowest lane flow share against usual.
  - 30-second per-lane data: (F) **blocked lane**: longest run of consecutive 30-second samples with zero flow
    in one lane while the other lanes together carry flow, in units of the vehicles that lane usually carries in
    that time (expected count missed; a Poisson surprise); (G) **stopped vehicle on a detector**: longest run of
    one lane's occupancy >= 0.5 while another lane is below 0.15; (H) lane speed spread at 30 s (where speeds
    exist); (I) sharpest 1-minute change of total flow and of mean occupancy against the 5 minutes before
    (onset sharper than a 5-minute mean can show); (J) lane-share shift: chi-square of the lane flow counts in
    a 2-minute window against the usual lane shares, largest in the window.
- **Measures**: for each statistic, the share of collisions "visible" when the threshold is set so that 16%,
  5% and 1% of placebo windows are visible (16% is the placebo level of the old ceiling rule on XTraffic), with
  a bootstrap interval over collisions; the area under the curve; and the same for the best combination of the
  5-minute statistics, of the 30-second statistics and of both, combined by a logistic regression scored
  out-of-fold (folds by collision). The decisive numbers: **visible share at 5% placebo, 5-minute (A-E
  combined) against 5-minute plus 30-second (A-J combined)**, and how many collisions invisible to every
  5-minute statistic at 5% placebo are visible to a 30-second one.
- **Decision rule, fixed now**: if the combined visible share at 5% placebo rises by at least 8 points with the
  bootstrap interval of the difference above 0, the 30-second data moves the ceiling and the loop gets a
  30-second track (a prepared 2026 base on Colab) from batch 2. If the rise is under 3 points or the interval
  contains 0, the loop stays on the 5-minute base and the 30-second idea is closed with the number. In between:
  reported as "small", one cheap follow-up (more days) before deciding.

## 7. What could make the numbers too good, and what is done

- Thresholds chosen on the slice that is scored (search metric): same for all, and the confirmation slice and
  the sealed month use frozen thresholds.
- Many experiments on one slice: the best of N is biased upward. The confirmation slice is touched once per
  batch for at most two experiments; the sealed month once.
- Location priors and anything that alarms where incidents are frequent gain from the lenient false-alarm
  definition and from chance matches: the a2 guard (skill must not fall) and the strict rate printed beside.
- Rush hour: a2 keeps place and clock.
- The loop cannot change `evaluate()`: the runner prints the SHA-256 of the fixed section; the journal records
  it for each batch.

## Addition 1 (2026-12-30 19:44, before any result of batch 1 or 2 had reached this folder)

Asked by the owner after another round reported a corridor network that beats the booster at the daily level
while using more of the daily alarm budget (0.96 against 0.72 false alarms per sensor per day): comparisons must
also be made **at equal false-alarm rate**.

- From batch 3 on the runner prints, beside M, **Meq = the mean share found when the experiment may not exceed
  the false-alarm rate the bar itself obtained at each of the three levels** (threshold from an 80-point grid, so
  Meq is slightly conservative for the experiment; for the bar Meq = M). Code outside `evaluate()`, built from the
  same fixed functions; `evaluate()` and its hash do not change.
- Keep rule from batch 3 on: (i) inside the budget, (ii) M above the bar by more than the noise floor, (iii) skill
  not below the bar's, and **(iv) Meq above the bar's M**. Gains of batches 1 and 2 are re-run in batch 3 to get
  their Meq before anything is claimed.
- Seed family added to the list (idea 32): the 13-station x 120-minute corridor network with top-3 bag loss and a
  plain-label term (`../2024-dispatch-log/colab/xt_gpu3.py`), here under the 6-minute budget, one seed, no
  mining rounds, trained on 40 days and on 203 days (22 Mar - 31 Aug + the train span), alone and stacked with the
  booster. That round trained on 22 Jan - 30 Apr; this loop does not train on January or February (February is
  the sealed month here and stays unscored by anyone).

## Addition 2 (2026-12-30 19:47, before any result of batch 1 or 2 had reached this folder)

Asked by the owner: the second-stage verifier of `../precision-verifier` (confirmed there on sealed
August 2024) becomes a seed family of batch 3, with a second metric beside M.

- **PF2, PF5 = precision ("any" definition of section 1) of the alarm events at the threshold where the events
  find 2% and 5% of the coverable collisions** (a collision is found when an event on its route number lies within
  3 km and the collision was logged from 30 minutes before to 60 minutes after the event; coverable = a mainline
  station of the route within 3 km), with the collision precision and the events per day beside. Printed from
  batch 3 on for every experiment and variant. Code outside `evaluate()`.
- A verifier experiment is a *precision gain* when PF5 exceeds the bar's PF5 by more than 5 points on the search
  slice (about 1,000 events: one standard error is about 1.5 points); the M rule is unchanged. Confirmation of a
  precision gain = the same comparison on 16-30 Nov, done by the final run's sealed month if it is the winner.
- In this loop the verifier is fitted on the candidate steps (top 1.5% of first-stage scores) of the tune slice
  (21-31 Oct) with a first stage that has not seen the tune slice; inputs ported from `05_features.py` without the
  free-speed and lane inputs (178 numbers); two heads (any incident on the route within 3 km; collision found by
  the main measure). Candidates are ranked by the verifier above all other steps, so M is defined for it too.
- Lessons of that round taken as priors: hard-negative mining hurt, synthetic incidents gave nothing, a stopping
  policy lost to a simple rule (so e25, e26, e31, e36 are expected to fail; they stay in the batches as asked).

## Addition 3 (2026-12-30 21:50, after batches 1-3, before any result of batch 4 and before the sealed month)

The GPU session was lost after batch 3 and came back on an empty machine; batch 4 (the six experiments of batch 3
that never started) and the final run are queued without anyone reading in between. So the choice of what the
sealed month sees is fixed now, mechanically:

- The final run freezes, before February 2024 is read: the bar; **`e51_days203_big`** (best confirmed model of
  batches 1-3: +1.08 on the search slice, Meq 26.07 against 25.01, +1.28 [+0.66, +1.94] on 16-30 Nov); and, if
  batch 4 produces one, **the batch-4 gain with the highest confirmed M whose confirmed interval against the bar
  lies above 0** (the runner reads it from batch 4's own file: `AR_WINNER=e51_days203_big,auto4`). A batch-4
  experiment is a gain only under the rule of addition 1 (M, skill and Meq above the bar).
- All frozen models are scored in the same single opening of February 2024. The loop's winner is the frozen model
  with the highest confirmed M on 16-30 Nov; the other is reported beside it, marked as such.
- The noise floor is 0.30 points (batch 1). Batch 5 (`ar_runner_b5.py`), if it is run at all, comes after the
  final and cannot change what was sealed; anything it finds is reported as "after the sealed test, not tested".
