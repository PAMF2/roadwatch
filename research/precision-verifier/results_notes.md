## Limits

- **One sealed month, one validation month.** Thresholds were set on November (rain, Thanksgiving) and applied to
  August (summer, no holiday), a month before the train span. Intervals are bootstrap over days inside the month;
  they do not cover month-to-month drift, which the gap between the November and the August columns shows.
- **90% is not established.** No setting reached 90% under (a) or (b) on November; the strictest setting of head
  (a) then measured 90% on August, with an interval from the mid-80s to the mid-90s. A threshold is the lowest one
  whose November precision met the target, which is a favourable pick; on August the 80% settings came out just
  under 80%.
- **Rule (a) is lenient where the log is dense.** The chance columns give the share of the same events that match
  the log of other weeks. The verifier with clock and place inputs raises chance precision a little: part of its
  gain is "fires where incidents are dense". The skill columns and the variant without those inputs show how much.
- **Most "false" events are real incidents matched too strictly**: the alarm is at the tail of the queue, 3-10 km
  upstream of the logged place or more than 30 minutes after the log. Rule (d) counts them; its own chance level is
  high (a 10 km by 3 hour window), so read the skill beside it.
- **The found shares are small at high precision.** The candidate steps themselves (first-stage score >= 1.0)
  cover under half of the coverable collisions; many logged collisions move no sensor. "Coverable" already
  leaves out collisions with no measuring sensor of the route within 3 km.
- **Truth is the dispatch log**: the logged minute is when the call was written, places are postmile estimates,
  and an unlogged slowdown counts as false.
- **Synthetic incidents are not realistic enough**: a classifier tells them from real collision steps almost
  perfectly even after the one fix (their falls are faster and their surroundings quieter); the plan allowed one fix.
- **Hard-negative mining** in the asked form (add the highest-scored non-incident steps) hurt: those steps are
  mostly real incidents outside the window, so the round teaches the model to reject what incidents look like.
  With all negatives in training there is nothing left to mine.
- **No per-lane data** in XTraffic: the lane-spread input could not be built.
- **First stage on the train span is cross-fitted** (two half-span boosters mapped to the frozen scale by
  quantiles); on July, August and November it is DetectorXT's frozen booster.
- The variant with log inputs is a join with the log, not a detector, and is not in the frozen pipeline.
- Live use differs: other year, other station set, live estimates flagged by PeMS, feed delay. Thresholds must be
  re-set on live candidates (`handover.md`).

## Files

`plan.md` (dated plan and additions), `sources.md`, `stage1.md` (step 1), `false_stage1.md` (step 2), `verifier.md`
(step 3), `synth.md` (step 4), `policy.md` (step 5), `frozen.json` / `frozen.md` (step 6), `chance_val.md`,
`chance_aug.md`, `false_verifier.md`, `false_verifier_aug.md`, `figure.png`, `verify.py`, `handover.md`, `model/`.
Scripts `00_sources.py` ... `12_handover.py`; shared code `pc.py`, `pe.py`, `pv.py`; `xtc.py` = DetectorXT's `common.py`.

Order of a rerun: `01_prepare.py` (tables, month 6 7 8, clean, profile, profile jul, alive) -> `02_stage1_scores.py` (fold, score
train, map, score aug, score jul) -> `05_features.py` (val, train, aug, jul) -> `03_stage1.py` -> `04_false.py stage1` ->
`06_verifier.py` -> `06b_learning_curve.py` -> `06d_nocontext.py` -> `06f_july.py fit` -> `06c_chance.py val` ->
`06e_choose.py` -> `06f_july.py oof` -> `07_synth.py` (gen 2, score; `05_features.py syn`; label, realism) ->
`07b_synth_eval.py` -> `08_policy.py` -> `09_freeze.py` -> `04_false.py verifier` -> `10_test.py open` (once) ->
`06c_chance.py aug` -> `11_report.py` -> `12_handover.py`.
