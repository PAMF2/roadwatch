# Plan: search over detector programs (candidate "EVOLVE")

Written 2026-12-30 19:20-19:35 UTC, **before any detector, rule or model score of mine was computed on any span**.
Seen before writing: the base agent's `plan.md`, `DATA.md` and code (`c26.py`, `ev26.py`, `f26.py`, `m17.py`,
`04_cache.py`, `05_fit.py`), its counts of crashes per period, the scout's `techniques.md`, the other agent's
`plan.md`, the layout note of the live files. Not seen: any validation or test number of any detector.

## 1. Fixed by the base (read-only, used unchanged)

Folder `../2026-crash-reports`: arrays, station table and neighbours, crash-station pairs, unclear buffer,
usual profile. Periods: TRAIN 1-21 Nov, VALIDATION 22-30 Nov, SEALED TEST 1-14 Dec. Measures: its `ev26.Ev`
(window: alarm time from 5 min before to 30 min after the recorded time; alarm = first flagged step of a run;
detected = alarm on a near measuring station inside the window; false alarm = alarm with no crash within 3 km
and 90 min; rate per clear measuring station-day). Thresholds: `Ev.curve` (its grid, k = 1 or 2 consecutive
steps) and `Ev.choose` (most collisions found with the false-alarm rate <= 1 per station per day, week, month).
No-skill lines and bootstrap intervals: `Ev.evaluate(detail=True)` and `op_summary`.
**District 04 only, in every phase, the sealed score included** (the only complete district now; the search has
no time to repeat on others). No station identity and no coordinates are given to candidates.

## 2. The evaluator (`evaluate.py`, written first, never edited after the first score)

- A candidate is a file `cands/<name>.py` with `fit(view) -> state` and `score(view, state) -> scores`
  (one score per station-step, higher = more alarm, NaN = no alarm possible).
- **Search split** (inside TRAIN): fit on 1-14 Nov, scored on 15-21 Nov. **Validation phase**: fit on 1-21 Nov,
  scored on 22-30 Nov. **Test phase**: the saved state of the validation phase, scored on 1-14 Dec at the frozen
  thresholds; refuses to run without `frozen.json`, once per model (marker file).
- **Views.** The fit view holds the fit days with the base's labels (last 2 hours blanked so that no crash
  after the fit days shows through the buffer). The score view holds the scored days and the 14 days before
  them, **no labels**. Only steps where the station is measuring can alarm (the evaluator blanks the others).
- **Leak check.** After scoring, the evaluator scores a second view that ends 3 hours after a cut (200 steps
  into the scored span) and whose rows after the cut are replaced by random earlier rows. Scores up to the
  cut must be equal to the first run. Any difference = the candidate used data from after the scored step:
  objective 0. `cands/x_peek.py` (reads the next step) is the test that this works.
- **Budget.** Time of fit + score: 12 minutes in the search (1 thread per candidate; up to 3 candidates run
  side by side = 3 threads in total), 18 minutes in the validation phase (1.5 times the data), 24 minutes in the
  test phase. Over budget, error or leak: objective 0. The measures and the leak check are outside the budget.
  The time counted is **processor time of the candidate's process** (all its threads), not the wall clock:
  the machine is shared and was at 100% load with under 1 GB free when the evaluator was first tried (on a
  random-score test candidate, before any detector score), so the wall clock would measure the other users.
  The wall time is recorded beside it, and a candidate is killed after 4 times the budget plus 30 minutes.
- **Objective** = mean of the share of collisions detected at the three false-alarm levels (day, week, month),
  thresholds set on the scored days themselves by `Ev.curve` / `Ev.choose`. The full table (share, interval,
  false-alarm rate, threshold, k, delay) is saved with every run in `runs/<phase>/<name>.json`.
- Known imperfection, stated now: on 1-21 Nov the base's usual profile is built from the three *other* weeks of
  1-28 Nov (traffic values, never labels), so on the search split the profile is slightly better informed than
  it will be on validation and test (three earlier weeks). The neighbour table and "good" stations also come from
  the whole TRAIN span. Same for every candidate.

sha256 of `evaluate.py` at the first score: see the line at the end of this file.

## 3. The loop

Seeds: the classic rules R1, R2, CA (base plan, section 5, written again as candidates), a boosting candidate
with the baseline's inputs (`f26.build`, all groups, the base's settings), and three different ideas (a
label-free neighbour-signature rule; a compact onset-centred booster with cleaned labels; a per-station
calibrated score). Then at least 25 candidates in all: each round I read the journal, pick a parent (the best,
or a different kind to keep variety), write `cands/c_NNN.py` (a change or a recombination), run the evaluator,
and append to `journal.jsonl` (`journal.py add`): parent, the change in one sentence, objective, table, run
time, reflection. Parts that helped go to `skills.py` (append only: a function is never changed once a scored
candidate uses it). `lessons.md` is kept short and current. Every candidate run is journalled, failures too.

## 4. Guard against overfitting by search

The search split is used many times, so its objective is optimistic for the winner. Therefore:
1. only the **three best** candidates by search objective are refitted on all of TRAIN and scored once each on
   VALIDATION (plus the comparators: boosting seed, R1, R2, CA, which are not candidates);
2. **one** is frozen: the largest validation objective (ties within 0.3 points: the larger search objective),
   with its three thresholds from validation, written to `frozen.json` with file hashes;
3. the sealed days are scored **once** for that one (and for the comparators at their own validation thresholds,
   in the same opening). Reported whatever the outcome, beside the other agents' two candidates.

Reported on the sealed days: share detected at the three levels with intervals (bootstrap by day and by
station, the wider), false-alarm rate obtained, both no-skill lines, median delay, and the paired difference to
the boosting seed and to the best classic rule. Words used: "better than boosting at a level" only if the paired
interval is above 0 and the false-alarm rate obtained is at most 1.5 times the target; otherwise "not shown".

## 5. Limits known now

- One district; 7 scored days in the search (a few hundred collisions): a difference of 1-2 points between two
  candidates is inside the noise, so the search can pick lucky variants.
- Thresholds are set on the same days that are scored (search and validation): shares are optimistic there.
- Crash times are rounded and often late; about 20% of crashes are missing from the file, so false-alarm rates
  are upper bounds. The dispatch-notification time is not in the base's crash table and is not used.
- Validation holds Thanksgiving; December traffic is heavier: thresholds may give more false alarms on the test.
- No GPU, 3 threads, 12 minutes per candidate: only small models.


---
sha256 of `evaluate.py`, fixed 2026-12-30 19:30 UTC, before the first detector score (only the test candidates
`x_random`, `x_peek`, `x_peek2` had been run; the measures cut to the district columns were checked equal, bit for
bit, to the base's Ev on all columns with `x_random`): `3e841096096ed385595f489ad69a3a69b6253d70e727af6590f6b46e41c38407`

## Change of the evaluator (version 2), written 2026-12-30 19:58 UTC

The first evaluator (sha256 above, kept as `runs/v1/evaluate_v1.py`) had scored one detector, the seed rule R1
(`runs/v1/c_000.json`, objective 18.27), when two defects of reading forced a change:
1. it read the base's large arrays through memory maps on a busy disk: the R1 rule needed 1.4 s of processor
   time and 331 s of wall time;
2. it imported the base's `ev26.py` from the base's folder, and the base edited that file during my run
   (the import then broke).
Version 2 changes reading only: a compact local copy of the district's columns for 1-30 Nov (`cache/`, made by
`evaluate.py --build-cache nov`; the December copy is made only by the test phase), a snapshot of the station
table (`cache/stations.csv`, so neighbours cannot change between phases), the base's `c26.py`, `ev26.py`,
`f26.py` pinned in `base_snapshot/` (copied at 19:53 UTC; this `ev26.py` already holds the district's columns
only, so my own cut of the columns was removed), several candidates per process, labels and the Ev object kept
in memory between them. Labels, windows, thresholds, measures, leak check and budget are unchanged.
**Everything was scored again** with version 2: the random test candidate and the R1 seed give the same table
and the same objective to the last digit as with version 1 (checked by script, see the first lines of
`runs/seeds.out`). No other candidate had a score before the change.

sha256 of `evaluate.py` version 2: `fc2d87b9f931c0d737ae93f14cb9412cae03bde5dbe2488c579dfbab4fb72165`
sha256 of `base_snapshot/ev26.py`: `c21bf1182c49753ecc14594c1f8616ebe57f1baec34f9c2d2b3d0f68a63f5a80`

## Addition, written 2026-12-30 20:44 UTC, before validation and before the sealed score

Asked by the coordinating agent at 20:43 UTC, after 19 candidates were journalled:

1. **Memory.** The machine has 15 GB and ran out of commit memory several times (runs that died of a memory
   error were kept in `runs/search/failed/` and run again; they are not counted as results of the candidate).
   From now on 2 worker processes, not 3. The two-view average `c_029` was stopped by me while running to get
   down to 2 workers; it has no result and is not in the journal.
2. **Stop the search.** The best candidates are inside the noise of each other (boosters of equal objective
   disagree on 25-30 of the 405 collisions per level). No further near-copies are added: the runs in flight
   (`c_027`, `c_021`, `c_032`) are finished and journalled, the rest of the queue (`c_031`, `c_024`,
   `c_009`, `c_026`, `c_022`, `c_011`, `c_033`, `c_034`) is dropped unscored. The search therefore ends
   under the 25 candidates first planned. Validation of the three best follows now (section 4 unchanged).
3. **High-precision report for the frozen candidate** (script `precision.py`; nothing of it is used to choose
   the frozen candidate, and it changes no number of section 4).
   - *Alarm event*: alarms (starts of runs, as in the main measure) of stations that are neighbours (one is
     among the other's three next good stations up- or downstream) and at most 15 minutes apart are merged,
     chains included. Event time = its first alarm time; event place = all its stations.
   - *True event*: some recorded collision with coordinates (any road, the base's `crashes.csv`) lies within
     3 km of a station of the event and the event time is from 30 minutes before to 60 minutes after the
     recorded time of that collision. Precision = true events / events.
   - *Confirmation rules tried, on validation only*: none; the score over the threshold on 2 consecutive steps;
     the event holds at least 2 stations; both.
   - *Thresholds, on validation only (22-30 Nov)*: for each target precision 90 / 80 / 70 / 50%, over the
     base's threshold grid and the four rules, the setting with the most true events among those with
     validation precision >= target and at least 20 events. If no setting reaches a target, that is reported
     and the target has no sealed number. Written to `precision_frozen.json` before the sealed days are read.
   - *Reported on the sealed days (1-14 Dec), once*: precision with a bootstrap interval by day, events per
     day (district 04), share found = share of the in-range collisions of the main measure with a true-event
     match (an event within 3 km of the collision's place whose time is from 30 min before to 60 min after
     its recorded time), and for reference the precision of chance (events moved to random measuring
     station-steps: the share of those with a collision within 3 km in the same time window).
   - Known weakness: validation precision is optimistic (thresholds chosen on it) and holds Thanksgiving; with
     about 20% of collisions missing from the file, true precision against real collisions is higher than
     the number reported, and an alarm that matches a collision 3 km away may be a coincidence in dense traffic
     (the chance line shows how often).

## Freeze, written 2026-12-30 21:13 UTC, before the sealed days are read

Search ended with 22 journalled candidates. Three best by search objective: `c_017` 26.75, `c_013` 26.58,
`c_008` 26.50. Validation objective (once each): `c_008` 22.13, `c_013` 21.86, `c_017` 21.32; comparators:
boosting seed `c_003` 21.19, R1 14.98, R2 14.98, California 11.61. By the rule of section 4 the largest is
`c_008`, `c_013` is within 0.3 point of it, and the tie goes to the larger search objective: **`c_013` is
frozen** (`frozen.json`, written 21:13 UTC; compact booster with 100 inputs, cleaned labels). All three are
within 1 point of the boosting seed on validation; I expect no clear difference on the sealed days.
Order of the sealed run: local copy of the December columns (`evaluate.py --build-cache dec`, traffic only),
`evaluate.py ... --phase dry` (the saved state must give the validation table again), `precision.py --freeze`
(validation only), then `--phase test` for `c_013` and the four comparators, then `precision.py --test`.
One exception stated now: if a sealed run dies of the machine's memory before it writes a result (this happened
five times in the search), its marker file is removed and the run is started again; that will be said in
`results.md`. A run that wrote a result is never repeated.
