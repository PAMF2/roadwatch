# Plan: recent techniques against the boosting baseline (candidate "NEXT")

Written 2026-12-30 18:55-19:05 UTC (clock read with `date -u`), **before any detector, model or score of mine was computed on any span**.
Seen before writing: the base agent's `plan.md`, `DATA.md`, its code (`c26.py`, `ev26.py`, `f26.py`, `04_cache.py`,
`05_fit.py`), its counts of crashes per period (`work/build_info.json`), the scout's `techniques.md`, the layout
of one live file. Not seen: any validation number of any detector (the base's `validation.json` did not exist).
The machine is shared and short of memory (1.1 GB free of 16 GB when this was written), so every model is small.

## 1. What is fixed by the base (used unchanged, read-only)

Folder `../2026-crash-reports`. Arrays, station table, neighbours, crash-station pairs, unclear buffer, usual
profile: its files. Spans: train 1-21 Nov, validation 22-30 Nov, sealed test 1-14 Dec. Label, alarm, detected,
false alarm, rates, no-skill lines, bootstrap: its `ev26.Ev` (window: alarm time from 5 min before to 30 min
after the recorded time; an alarm = first flagged step of a run; false alarm = alarm with no crash within 3 km
and 90 min; rate per clear measuring station-day). Thresholds: `Ev.curve` (its grid, k = 1 or 2) and `Ev.choose`
(most validation collisions found with the validation false-alarm rate <= 1 per station per day, week, month).
Scored steps: station measuring now and on at least 9 of the 12 steps before (its rule); other steps never alarm.
No station identity and no coordinates go into any model.

**Districts**: district 04 for every validation comparison (the only complete one now), always with
`Ev("val", [4])` so the numbers do not move when other districts arrive. The base's booster is re-scored by the
same call on the same collisions from its saved validation scores (`work/scv_<name>.npy`); that number is the bar.

## 2. Techniques, in the order tried (cheapest first)

Common input of the network ("corridor window"): 7 stations along the route (the station, its 3 next measuring
stations upstream and 3 downstream from the base's table; a missing one is blank) by the last 19 steps (95 min).
Channels per station-step: speed / usual - 1; occupancy - usual; flow / usual - 1; speed / 70; occupancy;
measuring flag; profile-available flag. Values of non-measuring steps are hidden (0 with flag 0). Side inputs:
time of day (sin, cos), weekend flag, lanes, distance to each of the 6 neighbours.

- **T2 corridor network** (the control for T1, T3): small causal convolutional network (4 layers, 3x3 kernels in
  space x time with time dilation, about 50,000 weights), plain label (every scored step of a near station in the
  base's window is positive; unclear steps left out; negatives sampled from clear steps).
  (a) class-balanced sampling with cross-entropy, (b) focal loss (gamma 2) on a less balanced sample,
  (c) the better of the two plus **hard-negative mining**: the highest-scored clear train steps (mostly daily
  congestion) form half of the negatives in a second phase. If time allows: (d) a patch transformer on the same
  window (patches = station x 6 steps).
- **T1 weak labels** (same network, same batches, only the loss changes):
  MIL-W: bag = the base's window (-5..+30 min) at all near stations, loss = -log(1 - prod(1 - p)) (the model must
  fire at least once in the bag); MIL-60: the same with the bag -30..+30 min; ONSET: positive = from the first
  strong drop in the bag -30..+30 (speed at the station falls by at least 8 mph within 10 min, or speed / usual
  crosses below 0.8) to +30 min, bags with no drop keep the plain label (ONSET-A) or are left out (ONSET-B).
  Known bias, stated now: the measure counts only alarms that *start* inside -5..+30 min. A model that learns to
  fire earlier than 5 minutes before the recorded time is counted as a miss, so MIL-60 and ONSET can be right in
  the world and lose here. The measure is not changed.
- **T3 self-supervised**: the same trunk trained on the unlabelled train series to forecast the next step
  (speed, occupancy, flow deviations of the middle station). Then (a) fine-tuned on the labels, against the
  same network from random weights with the same label steps; (b) forecast error alone as an anomaly score
  (how much slower than forecast over the last 2 steps); (c) forecast errors as extra inputs to the base's
  booster recipe (same inputs, same settings, plus 6 error columns) against that recipe refitted without them.
  Masked reconstruction is not tried (one pretext task only, for time).
- **T5 positive-unlabelled and calibration**: (a) on the booster recipe: Elkan-Noto weights with label frequency
  0.8 (each negative counted partly as positive according to its out-of-fold probability, folds = weeks);
  "drop": the top 1% out-of-fold negatives left out; (b) in the network: the very top of the hard negatives
  (top 0.05% of clear train steps) left out of the hard pool; (c) per-station calibration, label-free and causal:
  a score is replaced by its rank among the same station's scores of the 14 days before (conformal p-value),
  blended with the global score (weights 0, 0.5, 1), so every station gets about the same alarm budget.
- **T4 foundation forecaster**: Chronos-Bolt tiny (if it installs and runs on this CPU; otherwise reported as not
  run). Second stage only: for the top 2% of scored steps by the cheap score, forecast the last 6 steps (30 min)
  of speed and of occupancy from the 24 hours before them; inputs = standardised surprise (actual minus median
  forecast over the 10-90% forecast width): last, lowest, mean. A small booster on [cheap score, surprise
  inputs] is fitted on train candidates and re-ranks validation candidates. Throughput reported.
- **T6 stacking**: mean of standardised scores of the best network and the base's best booster, weight on the
  network in {0.25, 0.5, 0.75} chosen on validation; plus whatever of T3-T5 was kept.

## 3. How a technique is judged (validation only, 22-30 Nov, district 04)

Number that decides: share of collisions detected at 1 false alarm per station per **week**; ties within 0.3
points go to the larger mean over the three levels, then to the simpler variant (the base's rule). A technique
is **kept** only if it raises that number against its own control; the paired bootstrap interval of the
difference (base's `Ev.boot`, by day and by station, wider one) is printed, and "kept" without an interval above
0 is called "kept, not settled". Everything dropped is listed in `results.md` with its numbers.
Validation has few collisions (a few hundred in district 04) and holds Thanksgiving; thresholds and choices
share its nine days, so validation numbers are optimistic. Only the sealed test counts.

## 4. Freeze and sealed test

`80_freeze.py` writes `frozen.json`: the one frozen model (files and SHA-256), its three thresholds and k, the
district list, and the comparators with their own validation thresholds. Final fit: train span only; if more
districts are complete for 1 Nov-14 Dec with profiles when the final fit starts **and** the base agent freezes on
the same list, they are added (weights refitted on train, thresholds set again on validation of that list, no
other choice revisited); otherwise district 04.
`90_test.py` refuses to run without `frozen.json`, writes `test_opened.json` first, scores 1-14 Dec once; a second
run only rebuilds tables from the saved scores. Reported on the test with the base's `op_summary`: collisions in
range; share detected at the three levels with intervals (by day and by station, wider); false-alarm rate
obtained; both no-skill lines; median delay; paired difference to each comparator.
Comparators scored in the same run, each at its own frozen validation threshold: the base's booster (its saved
model file, read-only, scored with its `f26.build`), the base's R1 rule (1 - speed / usual), and the frozen
model's own components. They are not candidates. The base agent reports its own sealed number separately; if
the two runs differ in districts or model version, both are shown and the difference is named.

## 5. Verdict rule (fixed now)

On the sealed test, at a level: NEXT is "better than boosting" if the paired interval (NEXT - base booster, same
collisions, both at validation thresholds) is above 0, its false-alarm rate obtained is at most 1.5 x the target,
and its share is at least twice no-skill (other weeks). "**Clearly better**" = this holds at the week level and
at no level is the interval below 0. If the interval contains 0: "not shown to be better". If below: "worse".

## 6. Throughput

For each kept model: scored station-steps per second on this CPU with 4 threads, input building included,
measured by `70_throughput.py`. Need for live use: about 10,000 stations every 5 minutes = 33 station-steps per
second.

## 7. Live

`score_live.py`: frozen model and thresholds on the 5-minute files of `local/pems_live/data`, usual profile
from the three most recent same-weekday days of the archive, alarms appended once to `alarms.jsonl`
("unusual slowdown", never "collision"). Not evaluated (no settled labels for these days).

## 8. Limits known now

- One district, 9 validation days, 14 test days: small differences cannot be settled.
- Crash times are late or rounded and about 20% of crashes are missing from the file: false-alarm rates are upper
  bounds; some "false" alarms are real.
- The network sees train steps it was fitted on when mining hard negatives and when its train-span scores serve
  as calibration history for validation (negatives are a small sample of train, so the bias is small; stated).
- Many variants on nine days: the test is opened once.

## 9. Addendum, 2026-12-30 19:05 UTC (still before any score of mine)

Notes received from the scout (version 3), not checked by me: (i) per-station conformal thresholds need about
8,640 history steps per station for the 1-per-month level. My history is 14 days = 4,032 steps, so the pure
per-station rank cannot resolve that level; this is why T5(c) blends with the global score, and the month level
of the pure variant is expected to fail. (ii) The crash file has a dispatch-notification time in about 55% of
rows (median 4 min after the recorded time). Not used: the base's crash table does not carry it and the bags of
T1 already span 30 minutes each way.

## 10. Addendum, 2026-12-30 19:48 UTC (after the first three validation numbers on district 04, before any number on other districts)

Seen: district 04 validation has only 247 collisions in range (26-30 Nov only about 23% of its stations measure),
so intervals are about +-6 points and my variants cannot be told apart there. The base now has districts 07 and 12
complete for 1 Nov-14 Dec and fits its booster on 04+07+12 (522 validation collisions).
Change: the screening of section 2 goes on with district 04 as planned (every number reported). Then **stage B**:
the control network and the variants kept in the screening are refitted on train of 04+07+12 and compared, with
the stack, on validation of 04+07+12 by the same rule (section 3). The model is frozen on 04+07+12 and the sealed
test is scored on 04+07+12 (the base's test covers these districts and gives a per-district table).
Nothing else changes. Results of other district sets carry the suffix `@040712`.

## 11. Addendum, 2026-12-30 20:12 UTC (after reading the base's sealed result; before any December number of mine)

What I now know, stated plainly because it is information from the sealed days: the base's booster, with thresholds
fixed on 22-30 Nov, gave 1.37 / 0.24 / 0.049 false alarms per station-day on 1-14 Dec against 1 / 0.143 / 0.033
allowed (districts 04+07+12). The parent asked me to put first a threshold method that holds its false-alarm rate
in a new period. So the choice to work on this was made **after** seeing a December outcome of the base. The method
and all its settings are still chosen inside November only (below), and my sealed run remains a single run; but it
is not a blind test of the idea "calibrated thresholds", only of the one frozen procedure.

**T5c extended: thresholds that follow the period (label-free, causal).**
- RM-H ("rate-matched"): each day the threshold of a level is the value at which the detector's own alarms
  (starts of runs, all of them, no labels) over the H days before would have come at a fixed rate r per measuring
  station-day. One number r per level replaces the fixed threshold; r and k are chosen on validation by the base's
  rule (most collisions found with validation false-alarm rate <= target). An online conformal-style quantile on
  the alarm-rate scale.
- SN: the score minus the same station's 99th percentile over the H days before (plus the all-station one), then RM.
- Study inside November (`47_transfer.py`), detectors not fitted on 2026 (R1 and the two 2017 models, the base's
  saved scores, districts 04+07+12): thresholds (or r) set on one of the periods 8-14 Nov, 15-21 Nov, 22-30 Nov and
  applied to another (6 ordered pairs, 3 levels). Measure: false-alarm rate obtained / target. A method "holds"
  when the ratio is within 1/1.5 .. 1.5. The method with the smallest mean |log ratio| is used for the frozen
  model; ties (within 0.05) go to the simpler one (fixed < RM-7 < RM-3 < SN). Shares detected are reported too.

**Order of the rest** (parent's instruction, CPU is short): after thresholds, the weak-label variants on the booster
(already running), stage B on 04+07+12 (network fitted on district 04 applied to the three districts, refitted on
the three only if time allows), the stack. Network variants not yet run (MIL / onset / hard negatives in the
network, self-supervised, Chronos second stage, patch transformer) come last and are reported as "not run" if
there is no time; they can then not enter the frozen model.

**Sealed test, comparators (replaces the list of section 4)**: on districts 04+07+12, in my single run:
(a) the base's frozen booster with its own frozen thresholds, from the scores it saved in its sealed run
(`work/sc_NEW.dat`, its `frozen.json`): reproduces its published number; (b) the same booster scores under the
threshold method of NEXT (r chosen on validation the same way); (c) R1 with fixed validation thresholds; (d) the
components of NEXT. **Verdict rule, amended**: because (a) and NEXT may obtain different false-alarm rates, the
paired comparison "NEXT - booster" of section 5 is made against (b) (same threshold method, so about the same
false-alarm rate), and separately "thresholds hold" = NEXT's false-alarm rate obtained is within 1.5 x the target
at each level, compared with (a)'s. Both are reported whatever the outcome.

## 12. Addendum, 2026-12-30 20:56 UTC (all jobs stopped a second time at 20:42, machine out of memory; before any stage B or December number)

State: the threshold study (section 11) finished for one detector only (R1): mean |ln ratio| fixed 0.426, RM-7
0.369, RM-3 0.330 (18 cases each). By the rule of section 11 (smallest mean; within 0.05 the simpler wins) this
gives **RM-7**. If time allows after "go", the second detector and SN-7 are run and reported, but the frozen model
uses RM-7 unless they are finished before the freeze and change the outcome of that rule.
Stage B candidates are cut to what can run in little memory: the base's booster score, the district-04 network
(`net_bal`, the control; `net_focal` was 0.8 points higher on 247 collisions, not settled, and is not preferred),
and their stack with weight 0.5 (0.75 if time). The frozen model is the candidate with the largest validation
share at the week level under RM-7 on 04+07+12 (ties within 0.3 points: larger mean of the three levels, then
the simpler: booster alone < stack). If the booster score alone wins, NEXT = the base's booster with RM-7
thresholds, and its paired difference to comparator (b) is zero by construction; this would be said plainly.
The sealed scoring may be started again only if a start dies before its score series are saved (no number
exists then); `test_opened.json` counts the starts.
