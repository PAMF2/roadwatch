# Journal of the autoresearch loop

One entry per experiment: written before the run (reason, what counts as success), completed after (number, what
it taught). Numbers come from the `AR_RESULT` lines of the runner (`inbox/batch_K.txt`). M = mean share of
in-range collisions found at 1 false alarm per sensor per day / week / month on 1-15 Nov 2024 (plan section 3).
SMOKE runs are path tests on one district and three days: their numbers mean nothing and are not listed.

## 2026-12-30 18:10 Plan fixed (`plan.md`), ideas ranked (`ideas.md`)

## Batch 1 (written before the run, 2026-12-30 about 18:45)

Purpose of the batch: measure the noise floor, the learning curve, and the cheapest new information on the
5-minute base, plus the three ideas the assignment names (impact labels, other incident types, per-state
thresholds). Runner: `ar_runner.py`, evaluate section SHA printed as `AR_EVAL_SHA`.

| exp | family | reason | success would be |
|---|---|---|---|
| e01_bar | control | The bar under the loop's split (train 22 Sep-31 Oct, scored 1-15 Nov), same inputs as the frozen booster (checked equal to `common.features` on 5,000 rows, `test_feats.py`), XGBoost on the GPU. | M near the mean of the November numbers of the base (32.7 / 23.9 / 14.8 -> 23.8); a different slice, so not equal. |
| e02_bar_seed2 | control | Same recipe, another negative sample and seed: the noise floor of the loop (keep rule: 2 x the difference, at least 0.3 points). | - |
| e03_days10, e04_days20 | data size | Learning curve downward: if 10 or 20 days already give the bar, estimation is not the limit and "more months" cannot help. | A clear rise from 10 to 20 to 40 days would say the curve is alive. |
| e05_impact_labels | labels | Positives only where the row shows an impact (speed 20% under usual, 8 mph lost in 10 min, occupancy 1.5 x usual + 0.02, or flow 30% under usual); invisible positive rows left out, not negatives. Evolve found +1.2 inside its noise with 405 collisions; here the noise is smaller. | M above the bar by more than the floor. |
| e06_any_incident_pos | labels | Hazards, stalls, fires leave the same marks; 2.4 times more positives. The measure stays collisions only. | M up; watch P5 / P20 collision precision (may fall). |
| e07_state_thresholds | decision | Asked by the assignment. Offsets per state (night / usually free / usually slow) chosen on the tune slice (21-31 Oct) with the model fitted on 22 Sep-20 Oct. Expectation: about 0, a calibrated booster already ranks by likelihood ratio. Compared with the same model without offsets (printed as a variant), not only with the bar (which has 11 more days). | Offsets that gain on tune and keep the gain on the search slice. |
| e08_location_prior | prior | New information: collisions per sensor and time band in 1 Mar-21 Sep as inputs. The lenient false-alarm definition and chance matches favour hotspots, so the a2 guard decides whether the gain is detection or allocation. | M up with skill (M - a2) not lower. |
| e09_conservation | new framing | Vehicles stored between consecutive stations (in minus out, 15-60 min, against the usual imbalance): an integral of flow the lag inputs cannot form. | M up, most at the day level (slow build-up of a queue between loops). |
| e10_history | inputs | Longer context: same clock on the previous 6 weeks (worst week, spread, how often slow), previous day, last 2-6 hours. Separates a recurring queue from a new one. | M up at week / month (fewer recurring-congestion alarms); P5 / P20 up. |
| e11_days111, e12_days203 | data size | Learning curve upward: + 22 Jun-31 Aug, then + 22 Mar-21 Jun (downloaded inside the batch). The cheapest known lever. | M rising with days; if flat from 40 to 203 days, close the lever. |

## 2026-12-30 18:54 The 30-second check (`ls30_ceiling_d12.md`; definitions in plan section 6, fixed before the run)

District 12, 15 midweek days of November 2026 (2-6, 12-13, 16-20, 23-25 Nov; the raw feed has no files for
7-11 Nov; 6 and 12 Nov are partial days), 297 collisions with data both ways, 3,915 placebo windows.

- Visible at the 16% placebo level: 5-minute (station + lanes, logistic out of fold) 48.8%, with the 30-second
  per-lane statistics 48.1%: -0.7 points (interval -4.4 to +4.0). **The ceiling does not move.**
- At 5% placebo: 26.6% -> 32.3%, +5.7 points (interval +1.7 to +10.1). At 1%: 9.4% -> 11.4%, +2.0 (-1.3 to +7.7).
- Lane statistics are the weakest (blocked lane 7.7% at 5% placebo; stopped vehicle 11.1%). The gain is time
  resolution: 1-minute flow drop 21.9% at 5% and 10.4% at 1% placebo (best 5-minute single: 20.2% and 4.0%).
- Decision by the rule fixed in advance: "small" (between 3 and 8 points). The loop stays on the 5-minute base;
  one follow-up on district 8 (12 days) to see whether the +5.7 repeats.
- What it taught: collisions that are invisible at 5 minutes are invisible at 30 seconds; the idea "a blocked lane
  shows long before the average moves" is wrong for this feed. A sharp-onset input could help the low
  false-alarm end, not the ceiling.
- A mistake on the way: the first run of the script copied a 370 MB array at every call and was killed after 17
  minutes; fixed by indexing in one step (no definition changed, no number had been produced).

## Batch 2 (written before the run, 2026-12-30 about 19:10; batch 1 results not yet known)

The owner asked for these families explicitly; none was tried in batch 1, so the bandit's forced-exploration rule
gives each of them a slot (the Thompson allocation from batch-1 rewards starts with batch 3). Every experiment
keeps the 6-minute budget including any pretraining. A network or generator is always compared with the bar and
with its own control (printed as a variant or as a paired experiment).

| exp | family | reason | success would be |
|---|---|---|---|
| e01_bar | control | Reference of the batch (same recipe as batch 1). | Same M as batch 1 (deterministic seed). |
| e21_jepa_surprise | representation | JEPA on unlabelled corridor windows (5 stations x 75 min context, 8 channels as deviations from usual): a context encoder (masked: one neighbour hidden half of the time) and a predictor predict the EMA target encoder's latents 15 and 30 min later (and of the present); no values reconstructed; variance hinge against collapse. Surprise = distance between predicted and actual latents, as booster inputs (now, -5, -10 min, both neighbours). Variant: surprise alone. | Booster + surprise above the bar; surprise alone above the classic rules (week level about 10%). |
| e23_forecast_surprise | representation | The control of e21 and the "counterfactual forecast" idea: identical encoder and predictor sizes, same training time, but predicting the VALUES 15 and 30 min ahead; forecast error (corridor and centre station) as inputs. A forecast made before the onset is counterfactual for the first 15-30 minutes. | If e23 = e21 the latent part adds nothing; if both = bar, the booster's lags already hold it. |
| e22_jepa_embed | representation | JEPA (b): the frozen encoder's 64-number embedding of the corridor + surprise as booster inputs (the probe is the booster). | Above e21: the embedding holds more than the surprise. |
| e24_ganomaly | generative | GANomaly-like: encoder-decoder-encoder generator + discriminator on incident-free windows (5 stations x 65 min); score = latent reconstruction error + discriminator feature distance; as booster inputs; alone as variant. | Above the bar as input; alone above R1-like rules. |
| e27_gat_graph, e28_net_corridor | graph | Graph attention over the real road graph: route neighbours (2 each way) plus up to 6 stations within 600 m on other carriageways (opposite direction, crossing routes); temporal convolution per station; trained on the labels for the same wall time as the identical network with route neighbours only (e28). | e27 above e28 by more than the floor = the cross-route edges carry information. Both are expected below the booster (the earlier corridor network was). |
| e31_rl_fire_wait | decision | Offline RL decision layer on developing events: state = score, its rise, time since onset, neighbours' scores, slow stations in a row upstream and their growth; actions fire / wait / dismiss; reward +1 for an alarm that finds a collision, -c for a false alarm (c = 0.025, 0.07, 0.15), -0.002 per step waited; fitted Q iteration (4 sweeps) on the episodes of the tune slice from a model fitted on 22 Sep-20 Oct. Variants: no waiting (second stage only), the same model plain (= threshold + persistence, which the metric already scans). | "wait" policy above "no wait" above "plain", at equal false-alarm levels (the metric fixes them). |
| e32_rl_sampler | loss/sampling | Sampler policy for negatives instead of top-score mining: Thompson bandit over 12 strata (score rank x night / free / slow) + a "no new rows" arm; each pull adds 15,000 negatives of the stratum and 15 boosting rounds, reward = gain of the tune-slice metric, kept only if positive. Arm statistics are printed. Variant: the same model before the policy. | Tune gain that carries to the search slice. |
| e33_self_training | labels | Unlogged incidents among the negatives: negatives that a cross-fitted model (alternate weeks) puts in its top 0.5% leave the training set; variant: they become positives. | Above the bar, most at the month level and in P5 / P20. |
| e25_aug_physics | generative | Rare positives: +25% positives made by a capacity-drop injection into clean night / light-traffic windows (queue upstream when demand exceeds what is left, flow cap downstream, rubbernecking otherwise). Tested on real collisions only. | Above the bar; watch night collisions cannot be read from M alone (reported if M moves). |
| e26_aug_cgan | generative | The same number of synthetic positives in the same states from a conditional GAN of incident windows (conditioned on hour, usual speed / flow / occupancy, night flag, logged duration), trained on the real positive windows. | Above e25 and above the bar. Expectation: none, a generator trained on the same positives adds no information. |

## 2026-12-30 19:20 Follow-up of the 30-second check on district 8 (`ls30_ceiling_d08.md`)

Same script, district 8, 12 midweek days (2-5, 13, 16-20, 23-24 Nov). Two fixes to the loader, no definition
changed: the 5-minute day files of district 8 hold a different station list from day to day, so columns are now
matched by station id and a station absent on a day counts as not measuring.

- Visible at 16% placebo: 47.8% -> 52.2%, +4.5 points (interval -0.8 to +7.8). At 5%: 27.3% -> 30.6%, +3.3
  (-3.3 to +9.8). At 1%: 6.1% -> 9.8%, +3.7 (-2.0 to +9.4). No interval excludes 0.
- Again the 1-minute flow drop is the best 30-second statistic at the strict end (10.2% at 1% placebo against
  9.0% for the best 5-minute one); the lane statistics add nothing.
- Reading of both districts: the 30-second feed gives about +3 to +6 points of visible collisions at 5% placebo
  and nothing that reaches the 8 points fixed as "moves the ceiling". **Idea closed for the loop**; kept as a
  possible sharp-onset input for the live precision tier (30-second feed), to be tested by whoever builds that.

## Batch 1 results (run on the T4 2026-12-30 19:37-19:57, `inbox/batch_1.txt`; AR_EVAL_SHA 12820cfff4fb68bf)

4,716 in-range collisions on 1-15 Nov; 82,172 clear sensor-days. Every experiment ran in 27 to 71 seconds: the
6-minute budget is not binding for boosters (the whole batch took 20 minutes, 11 of them preparing the six extra
months). Noise floor: the two bar runs differ by 0.02 points, so the floor is the minimum fixed in the plan, 0.30.

| exp | M | day / week / month | M - bar (95% interval by day) | skill M - a2 | P5 / P20 (any) | verdict |
|---|---|---|---|---|---|---|
| e01_bar | 25.01 | 34.75 / 25.02 / 15.25 | - | 17.84 | 81.3 / 71.7 | reference |
| e02_bar_seed2 | 25.03 | 34.50 / 25.51 / 15.08 | +0.02 (-0.57 to +0.56) | 17.52 | 80.0 / 71.3 | noise floor 0.30 |
| e03_days10 | 24.48 | 34.08 / 24.89 / 14.46 | -0.53 (-1.19 to +0.04) | 16.28 | 74.7 / 72.3 | curve point |
| e04_days20 | 24.56 | 34.20 / 24.92 / 14.57 | -0.45 (-1.20 to +0.29) | 16.84 | 73.3 / 72.0 | curve point |
| e05_impact_labels | 23.94 | 35.18 / 22.33 / 14.31 | -1.07 (-2.29 to +0.11) | 16.55 | 77.3 / 71.7 | dropped |
| e06_any_incident_pos | 24.78 | 35.18 / 24.55 / 14.61 | -0.23 (-0.83 to +0.39) | 16.62 | 85.3 / 66.7 | dropped |
| e07_state_thresholds | 25.22 | 36.17 / 24.28 / 15.20 | +0.21 (-0.31 to +0.75) | 17.24 | 76.0 / 69.7 | inside noise; skill below bar |
| e08_location_prior | 25.03 | 33.12 / 25.98 / 15.99 | +0.02 (-0.62 to +0.65) | 17.13 | 80.0 / 72.0 | no gain on M |
| e09_conservation | 24.30 | 33.29 / 24.28 / 15.33 | -0.71 (-1.10 to -0.32) | 17.11 | 76.0 / 71.0 | dropped (worse) |
| e10_history | 25.28 | 35.43 / 25.34 / 15.08 | +0.28 (-0.28 to +0.84) | 17.78 | 78.7 / 72.7 | inside noise |
| e11_days111 | 25.22 | 34.54 / 25.74 / 15.37 | +0.21 (-0.20 to +0.65) | 18.00 | 81.3 / 75.7 | curve point |
| **e12_days203** | **25.66** | 35.43 / 25.98 / 15.56 | **+0.65 (+0.01 to +1.25)** | 18.28 | 78.7 / 73.0 | **gain (the only one)** |

Confirmation (16-30 Nov, 4,844 collisions, thresholds frozen on the search slice; used once for the bar and e12):
bar M 21.46 (29.89 / 21.49 / 12.99), **e12 M 22.38 (31.73 / 22.19 / 13.21), +0.92 points (interval +0.32 to
+1.54)**; skill 16.77 -> 17.01; P5 82.0% -> 87.7%, P20 76.3% -> 77.8%. The gain holds.

What each taught:
- **Learning curve of the booster (days of training -> M): 10 -> 24.48, 20 -> 24.56, 40 -> 25.01, 111 -> 25.22,
  203 -> 25.66.** About +0.3 points per doubling, still rising at 203 days. Estimation is a small part of the
  ceiling for the booster, but it is the only lever of this batch that moved, and it was confirmed. Next: the
  curve further (2023 months), and the same question for the corridor network, which another round found far
  hungrier for data.
- Impact-based labels (only 25.6% of positive rows are "visible" by the rule): -1.07, mostly at the week level.
  Removing the invisible positives removes information; the evolve result (+1.2 inside its noise) does not repeat
  on 4,716 collisions. Closed.
- All incident types as positives (2.46 times more positives): -0.23 on M; P5 up 4 points, P20 down 5. The
  other types dilute the collision signal. Closed as a label; kept only as the verifier's "any incident" head.
- Per-state offsets chosen on the tune slice: +0.44 over the same model without offsets on the tune slice and
  +0.45 on the search slice (25.22 against 24.77), offsets [+0.3 night, +0.6 usually free, +0.3 usually slow]; but
  the model had 11 fewer days, so against the bar it is +0.21, inside the noise, and its skill is lower (more
  alarms in free flow match by chance). The assignment's "separate thresholds per state" is worth at most
  half a point. Not pursued alone.
- Location prior: M unchanged (+0.02): day -1.6, week +1.0, month +0.7; a2 up 0.7. It moves alarms to hotspots,
  which helps the strict levels a little and is partly chance. Not a gain under the rule.
- Vehicle conservation inputs: -0.71, interval excludes 0. Adding 20 noisy inputs hurt; a possible cause in my
  code: a missing neighbour makes the accumulated imbalance 0 instead of missing for some columns. The idea is
  not disproved, the implementation is. Not repeated (the bandit gives the family no slot).
- Longer history (6 weeks, previous day, last 2-6 hours): +0.28, inside the noise. Kept as a part for combos.
- No experiment improved P5 and P20 together by the 8 points of the precision rule.

### Bandit state after batch 1 (`bandit_after_b1.md`; curve points below the bar's size are not arms)

| family | runs | mean reward | best | posterior mean | posterior sd | free slots drawn for batch 3 |
|---|---|---|---|---|---|---|
| data size | 2 | +0.43 | +0.65 | +0.42 | 0.21 | 4 |
| inputs | 1 | +0.28 | +0.28 | +0.28 | 0.29 | 1 |
| decision | 1 | +0.21 | +0.21 | +0.22 | 0.29 | 0 |
| prior | 1 | +0.02 | +0.02 | +0.04 | 0.29 | 0 |
| labels | 2 | -0.65 | -0.23 | -0.61 | 0.21 | 0 |
| new framing | 1 | -0.71 | -0.71 | -0.63 | 0.29 | 0 |

(Thompson sampling, 5 free slots, seed 101. Batch 2 was fixed by the owner's list before these numbers; batch 3
has, besides these 5 slots, the two seed families of other rounds and the candidates written before the results.)

## Batch 3 (written before the run, 2026-12-30 about 20:15; batch 1 known, batch 2 still running)

Built from: the bandit's 5 free slots (4 data size, 1 inputs), the two seed families other rounds reported
(corridor network with more months; verifier), and the candidates written before batch 1 came back (HOV and ramp
detectors, duration target, tail weights, footprint labels, JEPA fine-tune). 18 experiments because a booster
experiment takes about one minute on the T4, not six. From this batch on every line also carries Meq (share at
the bar's own false-alarm rates), PF2 and PF5 (event precision at 2% and 5% of collisions found); the keep rule
adds "Meq above the bar's Meq" (plan additions 1 and 2; one detail corrected before any batch-3 number: the
equal-rate grid contains the grid of `evaluate()`, so the bar's Meq can be a hair above its M and the comparison
is against the bar's Meq, not its M).

| exp | family | reason (mutation of) | success would be |
|---|---|---|---|
| e01_bar | control | reference; gives the bar's Meq, PF2, PF5 | M 25.01 again |
| e12_days203 | data size | the confirmed gain of batch 1 run again to get its Meq and PF5 | Meq above the bar's |
| e54_days203_history | data size | e12 + the history inputs of e10 (+0.28 alone) | above e12 (25.66) |
| e51_days203_big | data size | e12 with a larger booster (900 rounds at step 0.04, 127 leaves): more data may need more capacity, and the budget is 80% unused | above e12 |
| e56_days203_recent | data size | e12 with the extra months at half weight: is the gain from more rows, or do far months dilute? | above e12 = recency matters |
| e53_days488 | data size | the curve further: + 22 Mar - 31 Dec 2023 (2023 files fetched and removed month by month; inputs kept as float16 batches). Curve predicts about +0.4 over e12 | M about 26.0; a flat result closes the lever for the booster |
| e57_history_prior | inputs | history (helped day) + location prior (helped week and month) on the train span | above e10 (25.28) with skill not lower |
| e41_cnn13_40d, e42_cnn13_203d | seed network | the 13-station x 120-minute network of `xt_gpu3.py` under this loop's budget (200 s of training, one seed, no mining), on 40 and on 203 days: the learning curve of the network family | e42 far above e41; e42's Meq above the bar's (the other round's gain was at a higher daily false-alarm rate) |
| e43_stack_203d | seed network | mean of standardized scores, network (130 s) + bar booster; each alone as variant | above both parts |
| e46_cnn13_shape_203d | verifier | the verifier's queue / recurrence / health summary (29 numbers) at the network's head | above e42 |
| e44_verifier_booster | verifier | the verifier on the booster's candidates inside this loop's split (fit on tune-slice candidates only: 11 days against that round's two months) | PF5 above the first stage's by 5 points |
| e45_verifier_net203 | verifier | the verifier on the 203-day network's candidates (asked: nobody has done it) | PF5 above e44's and above the network alone |
| e35_hov_ramps | new measurement | HOV-lane and ramp detectors as inputs (about 55% carry measured data) | above the bar; most at stations with an HOV detector |
| e34_duration | labels | positives weighted by logged duration; variant: collisions open 30+ min only | M or PF5 up |
| e38_jepa_finetune | representation | JEPA (c): pretrained encoder fine-tuned on labels against the same encoder from scratch, equal time | fine-tuned above scratch |
| e36_tail_weights | loss/sampling | 4 x negatives; variant: cross-fitted hard negatives weighted 5 (prior from the precision round: mining hurts) | month level and PF2 up |
| e37_footprint | new framing | queue upstream of a collision (5 km, 45 min, visibly slow) labelled positive too | under the fixed metric at most a small gain |

## Batch 2 results (run on the T4 2026-12-30 19:57-20:22, `inbox/batch_2.txt`; AR_EVAL_SHA 12820cfff4fb68bf)

Bar reproduced exactly (M 25.01). **No experiment of this batch is above the noise floor; five are significantly
below the bar.** Every experiment ran inside the budget (29 to 205 s).

| exp | M | day / week / month | M - bar (95% interval) | skill | P5 / P20 | what the variant said |
|---|---|---|---|---|---|---|
| e01_bar | 25.01 | 34.75 / 25.02 / 15.25 | - | 17.84 | 81.3 / 71.7 | |
| e21_jepa_surprise | 25.01 | 34.18 / 25.76 / 15.10 | +0.01 (-0.43 to +0.38) | 17.96 | 81.3 / 71.7 | latent surprise alone: M 4.35 (11.1 / 1.6 / 0.3) |
| e23_forecast_surprise | 24.87 | 34.56 / 24.96 / 15.08 | -0.14 (-0.65 to +0.36) | 17.16 | 81.3 / 71.3 | value-forecast error alone: M 16.45 (29.7 / 13.1 / 6.6) |
| e22_jepa_embed | 24.78 | 34.27 / 25.30 / 14.78 | -0.23 (-0.60 to +0.12) | 17.50 | 80.0 / 70.7 | |
| e24_ganomaly | 24.75 | 33.82 / 25.30 / 15.14 | -0.25 (-0.70 to +0.21) | 17.37 | 81.3 / 72.3 | anomaly score alone: M 9.66 (20.6 / 7.0 / 1.4) |
| e27_gat_graph | 17.92 | 27.65 / 17.07 / 9.03 | -7.09 (-7.95 to -6.21) | 12.98 | 70.7 / 57.3 | 748 steps, 3.1 passes over the train span |
| e28_net_corridor | 20.41 | 28.65 / 20.89 / 11.70 | -4.59 (-5.29 to -3.82) | 15.80 | 69.3 / 64.0 | 1,741 steps, 7.3 passes |
| e31_rl_fire_wait | 21.65 | 26.99 / 23.41 / 14.55 | -3.36 (-3.94 to -2.83) | 17.47 | 82.7 / 69.7 | same model plain: 24.77 (35.07 / 23.96 / 15.27), P5 76.0; no waiting: 21.83; c = 0.025: 22.10; c = 0.15: 21.59 |
| e32_rl_sampler | 24.63 | 34.86 / 23.73 / 15.31 | -0.37 (-0.89 to +0.13) | 16.83 | 78.7 / 73.7 | same model before the policy: 24.49; tune slice 23.46 -> 24.09 |
| e33_self_training | 24.08 | 34.73 / 23.92 / 13.59 | -0.93 (-1.38 to -0.41) | 16.86 | 78.7 / 72.0 | suspects as positives: 23.76 |
| e25_aug_physics | 23.25 | 35.26 / 21.97 / 12.51 | -1.76 (-2.12 to -1.35) | 16.06 | 78.7 / 69.0 | |
| e26_aug_cgan | 24.80 | 34.86 / 24.09 / 15.46 | -0.20 (-0.61 to +0.25) | 17.27 | 82.7 / 70.0 | generated windows half as spread as real ones (0.226 against 0.466) |

What each taught:
- **JEPA (a), surprise**: 12,722 steps of pretraining on 61 unlabelled days. As a booster input: nothing (+0.01).
  Alone it is the weakest score of the whole loop (M 4.35). The control that predicts values with the same
  network is four times better alone (M 16.45, close to the classic rules) and also adds nothing to the booster
  (-0.14). So the JEPA part is isolated and it is negative here: a latent trained to be predictable throws away
  exactly the unpredictable part, and the EMA target smooths what little remains. **(b), frozen embedding** as 64
  inputs: -0.23. The booster's 60 minutes of lags at three stations already hold what a 75-minute corridor encoder
  extracts without labels. (c) fine-tuning is in batch 3.
- **Counterfactual forecast** (e23): error of a 15-30 minute forecast accumulated at the station and its
  neighbours is a decent detector alone and redundant with the booster.
- **GANomaly-like score**: nothing as an input (-0.25), weak alone (9.66). "Unusual" is already measured by the
  deviation-from-usual inputs.
- **Graph attention over the road graph**: worse than the same network on the 1-D corridor at equal wall time
  (17.92 against 20.41): attention over 11 neighbours costs 2.3 times more per step (748 against 1,741 steps), and
  the 13,094 cross-carriageway edges did not pay for it. Both small networks are 4.6-7 points under the booster
  after 200 s on 40 days. The question "does the other carriageway carry information" is not settled by this
  (the network was undertrained); it is settled for this budget.
- **RL decision layer** (fire / wait / dismiss, fitted Q iteration on 2.16 million episode steps): lost to plain
  threshold + persistence of the same model at every level (21.65 against 24.77; day 27.0 against 35.1 because
  only the top 10% of steps can fire; week 23.4 against 24.0; month 14.6 against 15.3). Waiting was judged
  better than firing on 5-11% of steps and changed nothing against the no-wait second stage (21.83). Its one
  positive: P5 82.7-84.0% against 76.0% for the same model plain, a small precision gain at the 5-events level.
  Same verdict as the 2017 attempt and as the precision round ("a stopping policy lost to a simple rule").
- **RL sampler for negatives** (40 pulls): every one of the 11 arms has a negative mean reward on the tune slice
  (-0.05 to -0.73 points per pull); the greedy acceptance still climbed +0.63 on the tune slice, of which +0.14
  carried to the search slice (24.63 against 24.49 for the same model before the policy; noise). No stratum of
  negatives is worth oversampling; random negatives are the right sample. Arm statistics (pulls, mean reward):
  rank<90 night 4, -0.28; free 2, -0.31; slow 5, -0.32; 90-99 night 6, -0.05; free 2, -0.73; slow 3, -0.47;
  99-99.9 night 6, -0.30; slow 2, -0.69; top 0.1% free 3, -0.67; slow 2, -0.49; no new rows 3, -0.29.
- **Self-training**: removing the 3,466 negatives a cross-fitted model scores highest costs 0.93 points (month
  level 13.6 against 15.3); calling them positives costs 1.25. They are not unlogged incidents to be forgiven,
  they are the hard negatives that set the threshold.
- **Physics injection of rare positives**: -1.76, the worst label change of the loop: 42,078 synthetic
  night / light-traffic positives teach the booster a pattern real collisions do not have. **Conditional GAN**:
  -0.20 (no information added, and its samples are under-dispersed). Same lesson as the precision round.

### Bandit state after batch 2 (`bandit_after_b2.md`; Thompson draw of 6 free slots for batch 4, seed 102)

| family | runs | mean reward | best | posterior mean | posterior sd | slots next batch |
|---|---|---|---|---|---|---|
| data size | 2 | +0.43 | +0.65 | +0.42 | 0.21 | 3 |
| inputs | 1 | +0.28 | +0.28 | +0.28 | 0.29 | 2 |
| prior | 1 | +0.02 | +0.02 | +0.04 | 0.29 | 1 |
| representation | 3 | -0.12 | +0.01 | -0.11 | 0.17 | 0 |
| loss/sampling | 1 | -0.37 | -0.37 | -0.31 | 0.29 | 0 |
| new framing | 1 | -0.71 | -0.71 | -0.63 | 0.29 | 0 |
| generative | 3 | -0.74 | -0.20 | -0.71 | 0.17 | 0 |
| labels | 3 | -0.74 | -0.23 | -0.71 | 0.17 | 0 |
| decision | 2 | -1.57 | +0.21 | -1.49 | 0.21 | 0 |
| graph | 1 | -7.09 | -7.09 | -6.48 | 0.29 | 0 |

Batch 3 was already running when batch 2 came back (its slots were drawn after batch 1); the draw above is the allocation for batch 4, to be redrawn with the batch-3 rewards.

## Batch 3 results (run on the T4 2026-12-30 20:22 to about 21:25, `inbox/batch_3.txt`; AR_EVAL_SHA 12820cfff4fb68bf)

12 experiments ran, 6 failed before starting (5 for device memory, 1 for a bug of mine). Bar and e12 reproduced
exactly (25.01, 25.66). New columns: Meq (share at the bar's own false-alarm rates; bar 25.01), PF2 / PF5 (event
precision at 2% / 5% of collisions found; bar 77.4 / 71.0 at 26 events per day).

| exp | M | day / week / month | M - bar (95% interval) | skill | Meq | PF2 / PF5 | verdict |
|---|---|---|---|---|---|---|---|
| e01_bar | 25.01 | 34.75 / 25.02 / 15.25 | - | 17.84 | 25.01 | 77.4 / 71.0 | reference |
| e12_days203 | 25.66 | 35.43 / 25.98 / 15.56 | +0.65 (+0.01 to +1.25) | 18.28 | 25.24 | 78.7 / 71.1 | gain, small at equal rate |
| e54_days203_history | 25.76 | 36.32 / 25.72 / 15.22 | +0.75 (-0.02 to +1.49) | 18.57 | 25.24 | 77.7 / 70.7 | gain; history adds +0.10 to e12 (noise) |
| **e51_days203_big** | **26.09** | 35.71 / 26.40 / 16.16 | **+1.08 (+0.39 to +1.74)** | 18.87 | **26.07** | **82.1 / 74.0** | **best: gain at every level and at equal rate** |
| e56_days203_recent | 25.52 | 35.14 / 26.21 / 15.20 | +0.51 (-0.08 to +1.09) | 17.97 | 25.68 | 78.4 / 70.3 | half weight for old months: no better than e12 |
| e57_history_prior | 25.33 | 33.40 / 26.42 / 16.18 | +0.33 (-0.45 to +0.98) | 17.51 | 25.45 | 76.0 / 70.2 | week / month up, day down; skill below bar |
| e34_duration | 24.47 | 34.27 / 24.22 / 14.93 | -0.54 (-0.91 to -0.22) | 16.77 | 24.39 | 76.2 / 71.9 | dropped (long collisions only: 25.45, Meq 25.08) |
| e36_tail_weights | 25.08 | 35.07 / 24.87 / 15.31 | +0.08 (-0.49 to +0.60) | 18.14 | 25.25 | 79.2 / 70.5 | 4 x negatives: nothing |
| e37_footprint | 21.44 | 33.18 / 19.57 / 11.56 | -3.57 (-4.48 to -2.53) | 14.92 | 20.98 | 71.6 / 63.9 | dropped (worst of the batch) |
| e44_verifier_booster | 24.98 | 35.07 / 25.04 / 14.82 | -0.03 (-0.56 to +0.54) | 17.60 | 24.89 | 78.5 / 70.2 | see below |
| e35_hov_ramps | 24.77 | 34.29 / 24.79 / 15.25 | -0.23 (-0.76 to +0.28) | 17.15 | 24.90 | 74.3 / 67.3 | dropped |
| e41_cnn13_40d | 26.58 | 42.73 / 23.71 / 13.32 | +1.58 (+0.64 to +2.37) | 16.98 | **24.63** | 69.8 / 60.0 | not a gain: below the bar at equal rate |
| e38, e42, e43, e46, e45 | - | - | - | - | - | - | failed: device memory |
| e53_days488 | - | - | - | - | - | - | failed: my bug |

Confirmation (16-30 Nov, thresholds frozen; third and last-but-one use of the slice): bar 21.46;
**e51_days203_big 22.74, +1.28 (+0.66 to +1.94)**, skill 16.77 -> 17.93, P5 82.0 -> 88.1, P20 76.3 -> 80.1;
e54_days203_history 22.25, +0.79 (+0.26 to +1.29).

What each taught:
- **More months need a bigger booster.** With 203 days, 900 rounds at step 0.04 and 127 leaves give +1.08 on the
  search slice and +1.28 on the confirmation slice, against +0.65 / +0.92 for the bar's 300 rounds on the same
  rows. It is the first result of the loop that improves all three levels, the equal-rate mean (26.07 against
  25.01) and the event precision (PF5 74.0 against 71.0, PF2 82.1 against 77.4) at once. It used 173 of 360 s.
- History inputs on top of 203 days: +0.10 over e12, noise. Half weight for the extra months: no better
  (25.52 against 25.66): distance in time does not hurt, the old months are worth their rows. History + prior on
  40 days: +0.33 with lower skill: closed.
- **The corridor network at 40 days and 200 s (3,037 steps, 9.3 million windows): M 26.58, the highest M of the
  loop, and not a gain.** Its day level is 42.7 against 34.8 because it spends more of the daily alarm budget
  (0.85 against 0.56 false alarms per sensor per day) and matches more by chance (a2 9.6 against 7.2); at the
  bar's own rates it finds 36.6 / 23.7 / 13.6 against 34.8 / 25.0 / 15.3: +1.9 at the day level, -1.3 and -1.7
  at week and month, Meq 24.63. Event precision is 11 points lower (PF5 60.0 against 71.0). This is exactly the
  pattern of the other round's November numbers (network 42.2 at 0.95 a day, booster 32.7 at 0.70; week equal).
  The equal-rate column was worth adding: without it the loop would have crowned a model for using its budget.
  Whether 203 days change this is the open question of batch 4.
- **Verifier on the booster's candidates** (fitted on 325,662 candidate steps of the 11 tune days; 27.7% have an
  incident on the route within 3 km): the "any incident" head leaves M and PF5 unchanged against the bar (24.98,
  70.2) but lifts P5 from 76.0 (its own first stage) to 86.7; the head trained on the main measure gives M 25.42
  (+0.65 over its first stage, 24.77), Meq 25.47, PF5 72.5 (+4.4 over its first stage, +1.5 over the bar). The
  direction of the precision round is reproduced, the size is not: +4.4 points of precision at 5% found here
  against +12.2 there, with 11 days of candidates instead of two months, a smaller input list (no free speed,
  lanes or log inputs) and a first stage 0.24 under the bar. Not a gain by the rule fixed in addition 2 (5
  points over the bar).
- Footprint labels (85,307 queue rows added to 168,314): -3.57. Under a measure that counts an alarm only within
  800 m of the collision, teaching the model that queues 5 km upstream are positives throws alarms away.
- Duration as weight: -0.54; long collisions only (54% of positives): +0.44, Meq 25.08, inside the noise.
- 4 x negatives: +0.08. The cross-fitted hard-negative weights (variant) give M 26.48 but Meq 25.66 and skill
  16.82: again a day-level gain bought with alarms.
- **HOV and ramp detectors** (15.5% of stations have a live HOV detector, 28-46% a live ramp): -0.23, PF5 -3.7.
  The one "new measurement" available in the 5-minute base adds nothing: at the stations that have them the
  mainline loops already tell the same story.

Failures of the batch (mine):
- Five experiments needing the 4.9 GB extra-month store (and the JEPA fine-tune) found 14 GB of the 14.6 GB device
  already taken. Cause: the notebook's `%run` keeps the namespace of each earlier runner file alive, and my runner
  kept the 2.4 GB HOV store after its experiment. Fixed in `ar_runner_b4.py`: earlier runs are released at start,
  the HOV and extra-month stores are released when not needed, device memory is printed before every experiment,
  and a size plan is asserted (peak 10.6 GB). A clean kernel was requested as well.
- e53 (2023 months) failed on `dict(MDAYS, **{2: 28})`, a line that only runs for a non-leap year, so the smoke
  test (which used a 2024 month as stand-in) never executed it. While fixing it I read the remote header of a
  2023 file: those files are float32 (1.8 GB a month), not float64; my size check would have rejected them too.

### Bandit state after batch 3 (`bandit_after_b3.md`; runs that never started are not counted; from batch 3 the reward is the smaller of M - bar and Meq - bar Meq)

| family | runs | mean reward | best | posterior mean | posterior sd | slots next batch |
|---|---|---|---|---|---|---|
| data size | 6 | +0.48 | +1.06 | +0.48 | 0.12 | 2 |
| inputs | 2 | +0.31 | +0.33 | +0.30 | 0.21 | 3 |
| prior | 1 | +0.02 | +0.02 | +0.04 | 0.29 | 0 |
| verifier | 1 | -0.12 | -0.12 | -0.09 | 0.29 | 0 |
| representation | 3 | -0.12 | +0.01 | -0.11 | 0.17 | 0 |
| loss/sampling | 2 | -0.14 | +0.08 | -0.13 | 0.21 | 0 |
| new measurement | 1 | -0.23 | -0.23 | -0.19 | 0.29 | 1 |
| labels | 4 | -0.71 | -0.23 | -0.69 | 0.15 | 0 |
| generative | 3 | -0.74 | -0.20 | -0.71 | 0.17 | 0 |
| decision | 2 | -1.57 | +0.21 | -1.49 | 0.21 | 0 |
| new framing | 2 | -2.37 | -0.71 | -2.26 | 0.21 | 0 |
| graph | 1 | -7.09 | -7.09 | -6.48 | 0.29 | 0 |

## Batch 4 results (fresh Colab T4, empty machine, 2026-12-30 about 22:10 to 23:55, `inbox/batch_4.txt`; AR_EVAL_SHA 12820cfff4fb68bf)

The six experiments that never started in batch 3, plus the bar (identical again: 25.01). All ran; device memory
never above 7.6 GB before an experiment. Read the equal-rate column first: Meq = mean share found when the
experiment may not exceed the bar's own false-alarm rates (0.56 / 0.142 / 0.030 per sensor per day).

| exp | **Meq** (bar 25.01) | at the bar's rates: day / week / month (bar 34.75 / 25.02 / 15.25) | M at its own best rates | M - bar (interval) | skill (bar 17.84) | PF2 / PF5 (bar 77.4 / 71.0) |
|---|---|---|---|---|---|---|
| e42_cnn13_203d | **26.78** | 39.29 / 25.76 / 15.29 | 28.49 (46.01 / 24.47 / 14.99) | +3.48 (+2.64 to +4.30) | 18.94 | 71.4 / 67.6 |
| e43_stack_203d | **26.26** | 37.66 / 25.61 / 15.50 | 28.30 (44.19 / 25.21 / 15.50) | +3.29 (+2.59 to +4.00) | 18.26 | 71.1 / 69.8 |
| e45_verifier_net203 (any-incident head) | 25.30 | 36.73 / 24.79 / 14.40 | 27.16 (43.51 / 23.56 / 14.40) | +2.15 (+1.20 to +3.09) | 18.81 | **80.3** / 71.4 |
| e46_cnn13_shape_203d | 25.76 | 37.34 / 24.83 / 15.12 | 27.69 (43.36 / 24.26 / 15.46) | +2.69 (+2.07 to +3.29) | 18.95 | 69.1 / 68.3 |
| e38_jepa_finetune | 21.32 | 32.76 / 21.14 / 10.07 | 22.71 | -2.30 (-3.16 to -1.46) | 14.61 | 31.8 / 36.6 |
| e53_days488 | 25.42 | 35.05 / 26.06 / 15.16 | 25.65 (35.79 / 25.53 / 15.63) | +0.64 (+0.01 to +1.24) | 18.14 | 77.7 / 69.6 |

For comparison, the best booster of batch 3 (`e51_days203_big`): Meq 26.07 (35.58 / 26.46 / 16.16), M 26.09,
PF2 / PF5 82.1 / 74.0.

Confirmation (16-30 Nov, thresholds frozen on the search slice; the false-alarm rates obtained are not equal):
bar M 21.46 (29.89 / 21.49 / 12.99) at 0.48 / 0.120 / 0.024 false alarms per sensor per day;
e42 M 24.24 (39.86 / 19.90 / 12.94), +2.78 (+2.26 to +3.23), at 0.85 / 0.113 / 0.022;
**e43 M 24.99 (39.62 / 21.86 / 13.48), +3.53 (+2.85 to +4.14)**, at 0.93 / 0.120 / 0.026, skill 18.38 against 16.77.

What each taught:
- **The corridor network needs months, and with them it passes the booster at equal rate.** Same network, same
  training time (2,826 against 3,037 steps): 40 days gave Meq 24.63 (below the bar), 203 days give 26.78
  (+1.77 over the bar, +2.15 over itself). The booster's own gain from the same months was +0.23 at equal rate
  (e12) and +1.06 with a larger booster (e51). The learning curve of the wide-context model is about seven
  times steeper than the booster's. This is the first family of the loop where training-set size is a strong
  lever, and it reproduces the other round's report under this loop's stricter comparison.
- **Where the gain is.** At the bar's own false-alarm rates the network finds 39.3% at the day level against
  34.8% (+4.5 points), 25.8% against 25.0% at the week level (+0.7) and the same at the month level (15.3).
  Most of the headline M (28.49) is the day level at a higher rate (46.0% at 0.96 a day against the bar's 0.56).
  At the strict end it is not better, and its event precision is lower (PF5 67.6 against 71.0; PF2 71.4 against
  77.4). So: more collisions for a user who accepts about one false alarm per sensor per day; nothing new for a
  user who wants few, sure alerts.
- **Stack** (network trained 130 s + bar booster): Meq 26.26 against 25.52 for its (shorter-trained) network
  alone and 25.01 for its booster alone: the two see partly different collisions. It keeps the booster's
  week / month levels (25.6 / 15.5 at equal rate) and most of the network's day level (37.7). On the confirmation
  slice it is the best model of the loop (+3.53), with the caveat above on its daily rate.
- **Verifier on the network's candidates**: the collision head gives M 28.46 against 28.27 for its first stage
  and Meq 26.43 against 26.63: nothing on the mean; but the month level rises from 14.7 to 16.2 at equal rate,
  and event precision rises: PF5 71.4 against 66.5 for the network alone (+4.9), PF2 80.3 against 72.0 (+8.3)
  with the any-incident head. The verifier repairs the network's weak point (precision), bringing it back to the
  booster's level (71.0 / 77.4) but not above the best booster (74.0 / 82.1). The precision round's gain
  (+12 points) is not reached with 11 days of candidates; the direction is confirmed on a second first stage.
- Verifier's queue / recurrence / health summary at the network's head: Meq 25.76 against 26.78 without it, with
  a third fewer training steps (the summary costs time). No sign that it helps; not separable from the shorter
  training at this budget.
- **JEPA (c), fine-tuning**: pretrained-then-fine-tuned encoder 22.71 (Meq 21.32) against the same encoder
  trained on the labels from scratch for the same time 22.60 (Meq 20.48): +0.1 on M, inside the noise; both far
  below the booster. With (a) and (b) of batch 2 this closes JEPA on this base: no gain as surprise, as embedding
  or as initialisation.
- **488 days for the booster** (2023 added, 10.6 million rows, 300 rounds): 25.65, Meq 25.42, against 25.66 and
  25.24 with 203 days. The booster's curve is flat beyond 203 days at this capacity; its gain needs the larger
  booster (e51), not more rows.

Keep rule (M, skill and Meq above the bar): e42, e43, e46, e45 and e53 pass; the confirmation step took the
top two by M (e42, e43). By plan addition 3 the final run froze `e51_days203_big` and, mechanically, the
batch-4 gain with the highest confirmed M: `e43_stack_203d` (printed as `AR_FINAL_AUTO auto4 -> e43_stack_203d`).

### Bandit state after batch 4 (`bandit_after_b4.md`)

| family | runs | mean reward | best | posterior mean | posterior sd | slots next batch |
|---|---|---|---|---|---|---|
| seed network | 2 | +1.51 | +1.77 | +1.46 | 0.21 | 6 |
| data size | 7 | +0.47 | +1.06 | +0.47 | 0.11 | 0 |
| verifier | 3 | +0.31 | +0.75 | +0.31 | 0.17 | 0 |
| inputs | 2 | +0.31 | +0.33 | +0.30 | 0.21 | 0 |
| prior | 1 | +0.02 | +0.02 | +0.04 | 0.29 | 0 |
| loss/sampling | 2 | -0.14 | +0.08 | -0.13 | 0.21 | 0 |
| new measurement | 1 | -0.23 | -0.23 | -0.19 | 0.29 | 0 |
| labels | 4 | -0.71 | -0.23 | -0.69 | 0.15 | 0 |
| generative | 3 | -0.74 | -0.20 | -0.71 | 0.17 | 0 |
| representation | 4 | -1.01 | +0.01 | -0.98 | 0.15 | 0 |
| decision | 2 | -1.57 | +0.21 | -1.49 | 0.21 | 0 |
| new framing | 2 | -2.37 | -0.71 | -2.26 | 0.21 | 0 |
| graph | 1 | -7.09 | -7.09 | -6.48 | 0.29 | 0 |

## Final run (sealed month), state at 2026-12-31 00:10 local

Started by the parent about 23:29 (`AR_BATCH=99`, `AR_WINNER=e51_days203_big,auto4`). From `inbox/final_partial.txt`:
metric hash 12820cfff4fb68bf (unchanged); 321 names of earlier runs released, device memory 14.2 GB free before the
first refit; the rule picked `e43_stack_203d` for the batch-4 slot; the three models were refitted and their
thresholds frozen on the search slice at 2026-12-31 03:32:50 UTC (`AR_FREEZE`), before January and February 2024
were downloaded. (Added by the parent, 2026-12-31 00:45 local: the sealed lines arrived later, `inbox/final.txt`:
February 2024, 10,161 collisions: bar 31.4 / 21.7 / 13.3; e51_days203_big 33.4 / 23.4 / 14.5, M +1.63 (+1.16 to
+2.15); e43_stack_203d 34.1 / 18.9 / 11.9, M -0.52 (-0.87 to -0.18). The rest of this entry is the state before.) At the time of writing no `AR_SEALED` line has reached this folder: **no sealed number exists
here yet, and none is reported**. `results.md` was built without it (0 sealed rows); when `inbox/final.txt`
arrives, `python make_results.py` adds the sealed table, and the numbers must be copied from its `AR_SEALED`
lines only.
