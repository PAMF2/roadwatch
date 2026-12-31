# Autoresearch loop for the freeway collision detector: results

Built by `make_results.py` from the runner output in `inbox/`. Definitions, split, metric and budget: `plan.md` (fixed before the first number; three dated additions). Reasons and lessons of every experiment: `journal.md`. M = mean share of in-range collisions found at 1 false alarm per sensor per day / week / month on the search slice (1-15 Nov 2024, 4,716 collisions), thresholds chosen on that slice; dM = M minus the bar of the same batch, 95% interval by day bootstrap; Meq = the same mean when the experiment may not exceed the bar's own false-alarm rates; P5 / P20 = precision of the alarm events at 5 / 20 events per day; PF5 = precision at the threshold where the events find 5% of the coverable collisions.

## The short answer

49 experiments in 4 batches, each under a 6-minute budget on a T4, all scored by one fixed function (hash
12820cfff4fb68bf in every run). Bar: the booster on 40 training days, M 25.01 (34.75 / 25.02 / 15.25% of
collisions found at 1 false alarm per sensor per day / week / month).

**The ceiling of visibility did not move. Two things use more of what is visible, and both need more months:**

1. **A wide-context network with five times more training days** (13 stations x 120 minutes, 203 days): at the
   bar's own false-alarm rates it finds 39.3 / 25.8 / 15.3% against 34.8 / 25.0 / 15.3% (Meq 26.78 against 25.01).
   The gain is at the daily level (+4.5 points at equal rate); nothing at the monthly level; event precision is
   lower (67.6% against 71.0% at 5% of collisions found). The same network on 40 days is below the bar at equal
   rate (24.63). Stacked with the booster: Meq 26.26, and the best model on the confirmation slice
   (16-30 Nov: M 24.99 against 21.46, +3.53, interval +2.85 to +4.14, at a higher daily false-alarm rate:
   0.93 against 0.48 per sensor per day).
2. **The same months with a larger booster** (203 days, 900 rounds, 127 leaves): Meq 26.07, better at all three
   levels (35.6 / 26.5 / 16.2 at equal rate) and in event precision (74.0% against 71.0%); confirmed +1.28
   (+0.66 to +1.94). More rows without more capacity give +0.23 at equal rate and nothing beyond 203 days
   (488 days: M 25.65 against 25.66).

A second-stage verifier does not find more collisions; placed behind the network it gives back the precision the
network loses (71.4% against 66.5% at 5% found, 80.3% against 72.0% at 2%).

## The sealed month (February 2024)

Frozen before February was read (2026-12-31 03:32:50 UTC, `inbox/final_partial.txt`): the bar,
`e51_days203_big` and, by the mechanical rule of plan addition 3, `e43_stack_203d`. February was then opened once
(`inbox/final.txt`, 10,161 collisions in range; table "Sealed month" below).

- **The larger booster on 203 days held:** 33.4 / 23.4 / 14.5% of collisions found at the day / week / month
  levels against the bar's 31.4 / 21.7 / 13.3, M +1.63 (+1.16 to +2.15), at false-alarm rates close to the bar's
  (0.59 / 0.123 / 0.027 against 0.51 / 0.129 / 0.028 per sensor per day). Event precision of the strictest tier
  (P5, about 4.4 events per day): logged collision 73.4% against 63.6%, any incident 77.4% against 76.5%.
- **The stack did not hold:** M -0.52 (-0.87 to -0.18). It finds more at the daily level only (34.1 against 31.4)
  while spending 0.90 false alarms per sensor per day against 0.51, and loses at the weekly and monthly levels
  (18.9 and 11.9 against 21.7 and 13.3) and in P5 precision (60.9% against 63.6%). The rule fixed in advance named
  the stack the loop's winner by confirmed M; on the sealed month that choice was wrong, and the gain seen on
  search and confirmation was partly extra alarms.
- The model to carry into the product is the larger booster on 203 days.

## The decisive check before the loop: 30-second per-lane data (2026, local)

District 12, 15 midweek days, 297 collisions (`ls30_ceiling_d12.md`): share of collisions with a visible change
at the old 16% placebo level, 5-minute data 48.8%, with 30-second per-lane statistics 48.1% (difference -0.7,
interval -4.4 to +4.0). At 5% placebo 26.6% -> 32.3% (+5.7, interval +1.7 to +10.1), from time resolution
(1-minute flow drop), not from lanes (blocked-lane statistic 7.7%, chance 5%). District 8, 245 collisions
(`ls30_ceiling_d08.md`): +3.3 at 5% placebo (interval -3.3 to +9.8). Under the rule fixed in advance (8 points)
the 30-second feed does not move the ceiling; the loop stayed on the 5-minute base.

## What did not move anything (M against the bar, noise floor 0.30; details in `journal.md`)

- New measurements in the 5-minute base: HOV-lane and ramp detectors -0.23.
- Labels: impact-based -1.07; other incident types as positives -0.23; duration weights -0.54; footprint
  (queue upstream) -3.57; self-training -0.93; synthetic positives by physics injection -1.76, by conditional
  GAN -0.20.
- Representation: JEPA latent surprise +0.01 (alone M 4.35; the value-forecast control alone 16.45), frozen
  embedding -0.23, fine-tuning +0.1 over training from scratch; counterfactual forecast error -0.14;
  GANomaly-like score -0.25.
- Decision layers: fire / wait / dismiss by fitted Q iteration -3.1 against the same model with a threshold;
  per-state thresholds +0.21; verifier on the booster's candidates 0.0 on M.
- Sampling and loss: bandit sampler of negatives -0.37 (all 11 strata have negative reward); 4 x negatives +0.08.
- Inputs: longer history +0.28; location prior +0.02; vehicle conservation -0.71 (implementation suspect).
- Graph attention with cross-carriageway edges: 17.92 against 20.41 for the same network on the corridor.

## How to read the numbers

- M is optimistic by construction (thresholds chosen on the scored slice), equally for all; the confirmation
  slice uses frozen thresholds. A model can raise M by spending more of the daily alarm budget: that is why Meq
  (the bar's own rates) was added before batch 3, and why the 40-day network (M 26.58, Meq 24.63) is not a gain.
- The network is trained for a fixed wall time, so a refit differs a little from the scored run (the stack's
  network part: Meq 25.52 after 130 s, 26.78 after 200 s). One seed everywhere.
- The confirmation slice was used once per batch (three times in all: after batches 1, 3 and 4).
- The searcher was a Thompson bandit over idea families (`bandit.py`, tables in `journal.md`); batches 2 and 4
  were fixed by the owner's list and by the six experiments that failed in batch 3 for device memory.

## Stop

Four batches were run (the plan asked for three). Batch 2 gave nothing above the noise; batches 1, 3 and 4 gave
confirmed gains, so the early-stop rule never applied. A fifth batch is written and smoke-tested
(`ar_runner_b5.py`, `AR_BATCH=5`: stack with the larger booster, three seeds, verifier on the stack, 488-day
larger booster, opposite carriageway, verifier inputs in the first stage) and was not run: the sealed month was
opened first, so whatever it finds would be untested.

## Files

`plan.md`, `ideas.md`, `journal.md`, `inbox/` (raw output of every run), `ar_runner.py` (batches 1-3),
`ar_runner_b4.py`, `ar_runner_b5.py` (final and batch 5), `bandit.py`, `make_results.py`, `ls30_*.py` and
`ls30_ceiling_d12.md`, `ls30_ceiling_d08.md`, `product/handover.md` and `product/ar_live.py` (how to use the
frozen models; the models themselves are in `/content/ar/final.zip` of the GPU session).

## Search curve (best M so far against experiment number, controls and over-budget runs not counted as best)

| # | batch | experiment | status | seconds | M | best so far | by |
|---|---|---|---|---|---|---|---|
| 1 | 1 | e01_bar | ok | 30 | 25.01 | 25.01 | e01_bar |
| 2 | 1 | e02_bar_seed2 | ok | 30 | 25.03 | 25.01 | e01_bar |
| 3 | 1 | e03_days10 | ok | 27 | 24.48 | 25.01 | e01_bar |
| 4 | 1 | e04_days20 | ok | 26 | 24.56 | 25.01 | e01_bar |
| 5 | 1 | e05_impact_labels | ok | 30 | 23.94 | 25.01 | e01_bar |
| 6 | 1 | e06_any_incident_pos | ok | 32 | 24.78 | 25.01 | e01_bar |
| 7 | 1 | e07_state_thresholds | ok | 54 | 25.22 | 25.22 | e07_state_thresholds |
| 8 | 1 | e08_location_prior | ok | 39 | 25.03 | 25.22 | e07_state_thresholds |
| 9 | 1 | e09_conservation | ok | 36 | 24.30 | 25.22 | e07_state_thresholds |
| 10 | 1 | e10_history | ok | 33 | 25.28 | 25.28 | e10_history |
| 11 | 1 | e11_days111 | ok | 47 | 25.22 | 25.28 | e10_history |
| 12 | 1 | e12_days203 | ok | 71 | 25.66 | 25.66 | e12_days203 |
| 13 | 2 | e01_bar | ok | 29 | 25.01 | 25.66 | e12_days203 |
| 14 | 2 | e21_jepa_surprise | ok | 155 | 25.01 | 25.66 | e12_days203 |
| 15 | 2 | e23_forecast_surprise | ok | 150 | 24.87 | 25.66 | e12_days203 |
| 16 | 2 | e22_jepa_embed | ok | 141 | 24.78 | 25.66 | e12_days203 |
| 17 | 2 | e24_ganomaly | ok | 171 | 24.75 | 25.66 | e12_days203 |
| 18 | 2 | e27_gat_graph | ok | 205 | 17.92 | 25.66 | e12_days203 |
| 19 | 2 | e28_net_corridor | ok | 203 | 20.41 | 25.66 | e12_days203 |
| 20 | 2 | e31_rl_fire_wait | ok | 56 | 21.65 | 25.66 | e12_days203 |
| 21 | 2 | e32_rl_sampler | ok | 106 | 24.63 | 25.66 | e12_days203 |
| 22 | 2 | e33_self_training | ok | 66 | 24.08 | 25.66 | e12_days203 |
| 23 | 2 | e25_aug_physics | ok | 32 | 23.25 | 25.66 | e12_days203 |
| 24 | 2 | e26_aug_cgan | ok | 142 | 24.80 | 25.66 | e12_days203 |
| 25 | 3 | e01_bar | ok | 29 | 25.01 | 25.66 | e12_days203 |
| 26 | 3 | e12_days203 | ok | 81 | 25.66 | 25.66 | e12_days203 |
| 27 | 3 | e54_days203_history | ok | 112 | 25.76 | 25.76 | e54_days203_history |
| 28 | 3 | e51_days203_big | ok | 173 | 26.09 | 26.09 | e51_days203_big |
| 29 | 3 | e56_days203_recent | ok | 75 | 25.52 | 26.09 | e51_days203_big |
| 30 | 3 | e57_history_prior | ok | 36 | 25.33 | 26.09 | e51_days203_big |
| 31 | 3 | e34_duration | ok | 58 | 24.47 | 26.09 | e51_days203_big |
| 32 | 3 | e36_tail_weights | ok | 90 | 25.08 | 26.09 | e51_days203_big |
| 33 | 3 | e37_footprint | ok | 31 | 21.44 | 26.09 | e51_days203_big |
| 34 | 3 | e44_verifier_booster | ok | 53 | 24.98 | 26.09 | e51_days203_big |
| 35 | 3 | e35_hov_ramps | ok | 35 | 24.77 | 26.09 | e51_days203_big |
| 36 | 3 | e38_jepa_finetune | error | 0 | - | 26.09 | e51_days203_big |
| 37 | 3 | e41_cnn13_40d | ok | 241 | 26.58 | 26.58 | e41_cnn13_40d |
| 38 | 3 | e42_cnn13_203d | error | 0 | - | 26.58 | e41_cnn13_40d |
| 39 | 3 | e43_stack_203d | error | 0 | - | 26.58 | e41_cnn13_40d |
| 40 | 3 | e46_cnn13_shape_203d | error | 0 | - | 26.58 | e41_cnn13_40d |
| 41 | 3 | e45_verifier_net203 | error | 0 | - | 26.58 | e41_cnn13_40d |
| 42 | 3 | e53_days488 | error | 0 | - | 26.58 | e41_cnn13_40d |
| 43 | 4 | e01_bar | ok | 30 | 25.01 | 26.58 | e41_cnn13_40d |
| 44 | 4 | e42_cnn13_203d | ok | 251 | 28.49 | 28.49 | e42_cnn13_203d |
| 45 | 4 | e43_stack_203d | ok | 202 | 28.30 | 28.49 | e42_cnn13_203d |
| 46 | 4 | e45_verifier_net203 | ok | 225 | 27.16 | 28.49 | e42_cnn13_203d |
| 47 | 4 | e46_cnn13_shape_203d | ok | 224 | 27.69 | 28.49 | e42_cnn13_203d |
| 48 | 4 | e38_jepa_finetune | ok | 228 | 22.71 | 28.49 | e42_cnn13_203d |
| 49 | 4 | e53_days488 | ok | 166 | 25.65 | 28.49 | e42_cnn13_203d |

Figure: `search_curve.png` (points below the axis are networks or rules far under the bar).

## Batch 1

| experiment | family | status | s | M | day / week / month | dM (interval) | a2 | skill | P5 / P20 any | P5 / P20 collision |
|---|---|---|---|---|---|---|---|---|---|---|
| e01_bar | control | ok | 30 | 25.01 | 34.75 / 25.02 / 15.25 | - | 7.17 | 17.84 | 81.3 / 71.7 | 73.3 / 57.3 |
| e02_bar_seed2 | control | ok | 30 | 25.03 | 34.50 / 25.51 / 15.08 | +0.02 (-0.57 to +0.56) | 7.51 | 17.52 | 80.0 / 71.3 | 70.7 / 59.0 |
| e03_days10 | data size | ok | 27 | 24.48 | 34.08 / 24.89 / 14.46 | -0.53 (-1.19 to +0.04) | 8.20 | 16.28 | 74.7 / 72.3 | 65.3 / 59.3 |
| e04_days20 | data size | ok | 26 | 24.56 | 34.20 / 24.92 / 14.57 | -0.45 (-1.20 to +0.29) | 7.72 | 16.84 | 73.3 / 72.0 | 68.0 / 60.7 |
| e05_impact_labels | labels | ok | 30 | 23.94 | 35.18 / 22.33 / 14.31 | -1.07 (-2.29 to +0.11) | 7.39 | 16.55 | 77.3 / 71.7 | 68.0 / 59.0 |
| e06_any_incident_pos | labels | ok | 32 | 24.78 | 35.18 / 24.55 / 14.61 | -0.23 (-0.83 to +0.39) | 8.17 | 16.62 | 85.3 / 66.7 | 72.0 / 53.7 |
| e07_state_thresholds | decision | ok | 54 | 25.22 | 36.17 / 24.28 / 15.20 | +0.21 (-0.31 to +0.75) | 7.98 | 17.24 | 76.0 / 69.7 | 65.3 / 57.0 |
| e08_location_prior | prior | ok | 39 | 25.03 | 33.12 / 25.98 / 15.99 | +0.02 (-0.62 to +0.65) | 7.90 | 17.13 | 80.0 / 72.0 | 72.0 / 59.3 |
| e09_conservation | new framing | ok | 36 | 24.30 | 33.29 / 24.28 / 15.33 | -0.71 (-1.10 to -0.32) | 7.19 | 17.11 | 76.0 / 71.0 | 66.7 / 57.0 |
| e10_history | inputs | ok | 33 | 25.28 | 35.43 / 25.34 / 15.08 | +0.28 (-0.28 to +0.84) | 7.50 | 17.78 | 78.7 / 72.7 | 70.7 / 60.0 |
| e11_days111 | data size | ok | 47 | 25.22 | 34.54 / 25.74 / 15.37 | +0.21 (-0.20 to +0.65) | 7.22 | 18.00 | 81.3 / 75.7 | 76.0 / 62.0 |
| e12_days203 | data size | ok | 71 | 25.66 | 35.43 / 25.98 / 15.56 | +0.65 (+0.01 to +1.25) | 7.38 | 18.28 | 78.7 / 73.0 | 72.0 / 59.7 |

Variants printed by the same experiments (not eligible for the keep rule):

| experiment | variant | M | day / week / month | dM | P5 / P20 | Meq | PF5 |
|---|---|---|---|---|---|---|---|
| e07_state_thresholds | same_model_no_offsets | 24.77 | 35.07 / 23.96 / 15.27 | -0.24 | 76.0 / 70.3 | - | - |

## Batch 2

| experiment | family | status | s | M | day / week / month | dM (interval) | a2 | skill | P5 / P20 any | P5 / P20 collision |
|---|---|---|---|---|---|---|---|---|---|---|
| e01_bar | control | ok | 29 | 25.01 | 34.75 / 25.02 / 15.25 | - | 7.17 | 17.84 | 81.3 / 71.7 | 73.3 / 57.3 |
| e21_jepa_surprise | representation | ok | 155 | 25.01 | 34.18 / 25.76 / 15.10 | +0.01 (-0.43 to +0.38) | 7.06 | 17.96 | 81.3 / 71.7 | 70.7 / 58.3 |
| e23_forecast_surprise | representation | ok | 150 | 24.87 | 34.56 / 24.96 / 15.08 | -0.14 (-0.65 to +0.36) | 7.71 | 17.16 | 81.3 / 71.3 | 70.7 / 57.7 |
| e22_jepa_embed | representation | ok | 141 | 24.78 | 34.27 / 25.30 / 14.78 | -0.23 (-0.60 to +0.12) | 7.28 | 17.50 | 80.0 / 70.7 | 70.7 / 59.3 |
| e24_ganomaly | generative | ok | 171 | 24.75 | 33.82 / 25.30 / 15.14 | -0.25 (-0.70 to +0.21) | 7.38 | 17.37 | 81.3 / 72.3 | 72.0 / 57.3 |
| e27_gat_graph | graph | ok | 205 | 17.92 | 27.65 / 17.07 / 9.03 | -7.09 (-7.95 to -6.21) | 4.94 | 12.98 | 70.7 / 57.3 | 60.0 / 46.0 |
| e28_net_corridor | graph | ok | 203 | 20.41 | 28.65 / 20.89 / 11.70 | -4.59 (-5.29 to -3.82) | 4.61 | 15.80 | 69.3 / 64.0 | 60.0 / 52.7 |
| e31_rl_fire_wait | decision | ok | 56 | 21.65 | 26.99 / 23.41 / 14.55 | -3.36 (-3.94 to -2.83) | 4.18 | 17.47 | 82.7 / 69.7 | 70.7 / 57.0 |
| e32_rl_sampler | loss/sampling | ok | 106 | 24.63 | 34.86 / 23.73 / 15.31 | -0.37 (-0.89 to +0.13) | 7.80 | 16.83 | 78.7 / 73.7 | 66.7 / 59.0 |
| e33_self_training | labels | ok | 66 | 24.08 | 34.73 / 23.92 / 13.59 | -0.93 (-1.38 to -0.41) | 7.22 | 16.86 | 78.7 / 72.0 | 70.7 / 59.3 |
| e25_aug_physics | generative | ok | 32 | 23.25 | 35.26 / 21.97 / 12.51 | -1.76 (-2.12 to -1.35) | 7.18 | 16.06 | 78.7 / 69.0 | 69.3 / 59.3 |
| e26_aug_cgan | generative | ok | 142 | 24.80 | 34.86 / 24.09 / 15.46 | -0.20 (-0.61 to +0.25) | 7.53 | 17.27 | 82.7 / 70.0 | 68.0 / 55.7 |

Variants printed by the same experiments (not eligible for the keep rule):

| experiment | variant | M | day / week / month | dM | P5 / P20 | Meq | PF5 |
|---|---|---|---|---|---|---|---|
| e21_jepa_surprise | surprise_alone | 4.35 | 11.13 / 1.57 / 0.34 | -20.66 | 12.0 / 9.7 | - | - |
| e23_forecast_surprise | surprise_alone | 16.45 | 29.69 / 13.06 / 6.62 | -8.55 | 22.7 / 30.7 | - | - |
| e22_jepa_embed | surprise_alone | 8.37 | 20.10 / 4.33 / 0.68 | -16.64 | 9.3 / 13.7 | - | - |
| e24_ganomaly | anomaly_alone | 9.66 | 20.55 / 7.00 / 1.44 | -15.34 | 12.0 / 9.0 | - | - |
| e31_rl_fire_wait | wait_c025 | 22.10 | 28.88 / 23.45 / 13.97 | -2.91 | 84.0 / 69.7 | - | - |
| e31_rl_fire_wait | wait_c15 | 21.59 | 26.17 / 23.81 / 14.78 | -3.42 | 84.0 / 68.7 | - | - |
| e31_rl_fire_wait | no_wait_stage2 | 21.83 | 26.99 / 23.60 / 14.91 | -3.17 | 82.7 / 69.7 | - | - |
| e31_rl_fire_wait | same_model_plain | 24.77 | 35.07 / 23.96 / 15.27 | -0.24 | 76.0 / 70.3 | - | - |
| e32_rl_sampler | same_model_plain | 24.49 | 34.29 / 23.88 / 15.31 | -0.52 | 73.3 / 71.0 | - | - |
| e33_self_training | suspects_as_positives | 23.76 | 34.61 / 23.37 / 13.30 | -1.25 | 81.3 / 73.3 | - | - |

## Batch 3

| experiment | family | status | s | M | day / week / month | dM (interval) | a2 | skill | P5 / P20 any | P5 / P20 collision | Meq | PF2 | PF5 (events per day) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e01_bar | control | ok | 29 | 25.01 | 34.75 / 25.02 / 15.25 | - | 7.17 | 17.84 | 81.3 / 71.7 | 73.3 / 57.3 | 25.01 | 77.4 | 71.0 (26.2) |
| e12_days203 | data size | ok | 81 | 25.66 | 35.43 / 25.98 / 15.56 | +0.65 (+0.01 to +1.25) | 7.38 | 18.28 | 78.7 / 73.0 | 72.0 / 59.7 | 25.24 | 78.7 | 71.1 (25.8) |
| e54_days203_history | data size | ok | 112 | 25.76 | 36.32 / 25.72 / 15.22 | +0.75 (-0.02 to +1.49) | 7.19 | 18.57 | 84.0 / 73.0 | 73.3 / 60.3 | 25.24 | 77.7 | 70.7 (25.9) |
| e51_days203_big | data size | ok | 173 | 26.09 | 35.71 / 26.40 / 16.16 | +1.08 (+0.39 to +1.74) | 7.22 | 18.87 | 81.3 / 74.7 | 72.0 / 58.7 | 26.07 | 82.1 | 74.0 (24.6) |
| e56_days203_recent | data size | ok | 75 | 25.52 | 35.14 / 26.21 / 15.20 | +0.51 (-0.08 to +1.09) | 7.54 | 17.97 | 80.0 / 71.7 | 70.7 / 57.7 | 25.68 | 78.4 | 70.3 (26.7) |
| e57_history_prior | inputs | ok | 36 | 25.33 | 33.40 / 26.42 / 16.18 | +0.33 (-0.45 to +0.98) | 7.83 | 17.51 | 78.7 / 74.0 | 73.3 / 59.3 | 25.45 | 76.0 | 70.2 (25.9) |
| e34_duration | labels | ok | 58 | 24.47 | 34.27 / 24.22 / 14.93 | -0.54 (-0.91 to -0.22) | 7.70 | 16.77 | 78.7 / 72.3 | 68.0 / 59.7 | 24.39 | 76.2 | 71.9 (25.6) |
| e36_tail_weights | loss/sampling | ok | 90 | 25.08 | 35.07 / 24.87 / 15.31 | +0.08 (-0.49 to +0.60) | 6.95 | 18.14 | 76.0 / 70.3 | 64.0 / 58.0 | 25.25 | 79.2 | 70.5 (26.9) |
| e37_footprint | new framing | ok | 31 | 21.44 | 33.18 / 19.57 / 11.56 | -3.57 (-4.48 to -2.53) | 6.52 | 14.92 | 70.7 / 64.3 | 62.7 / 54.7 | 20.98 | 71.6 | 63.9 (28.5) |
| e44_verifier_booster | verifier | ok | 53 | 24.98 | 35.07 / 25.04 / 14.82 | -0.03 (-0.56 to +0.54) | 7.38 | 17.60 | 86.7 / 71.7 | 69.3 / 56.7 | 24.89 | 78.5 | 70.2 (26.1) |
| e35_hov_ramps | new measurement | ok | 35 | 24.77 | 34.29 / 24.79 / 15.25 | -0.23 (-0.76 to +0.28) | 7.62 | 17.15 | 78.7 / 70.3 | 62.7 / 56.3 | 24.90 | 74.3 | 67.3 (27.9) |
| e38_jepa_finetune | representation | error | 0 | - | - / - / - | - | - | - | - / - | - / - | - | - | - (-) |
| e41_cnn13_40d | seed network | ok | 241 | 26.58 | 42.73 / 23.71 / 13.32 | +1.58 (+0.64 to +2.37) | 9.60 | 16.98 | 72.0 / 65.3 | 58.7 / 50.7 | 24.63 | 69.8 | 60.0 (33.3) |
| e42_cnn13_203d | seed network | error | 0 | - | - / - / - | - | - | - | - / - | - / - | - | - | - (-) |
| e43_stack_203d | seed network | error | 0 | - | - / - / - | - | - | - | - / - | - / - | - | - | - (-) |
| e46_cnn13_shape_203d | verifier | error | 0 | - | - / - / - | - | - | - | - / - | - / - | - | - | - (-) |
| e45_verifier_net203 | verifier | error | 0 | - | - / - / - | - | - | - | - / - | - / - | - | - | - (-) |
| e53_days488 | data size | error | 0 | - | - / - / - | - | - | - | - / - | - / - | - | - | - (-) |

Variants printed by the same experiments (not eligible for the keep rule):

| experiment | variant | M | day / week / month | dM | P5 / P20 | Meq | PF5 |
|---|---|---|---|---|---|---|---|
| e34_duration | long_collisions_only | 25.45 | 36.15 / 24.43 / 15.75 | +0.44 | 77.3 / 71.0 | 25.08 | 68.7 |
| e36_tail_weights | hard_negatives_x5 | 26.48 | 38.61 / 25.30 / 15.52 | +1.47 | 81.3 / 73.0 | 25.66 | 70.5 |
| e44_verifier_booster | head_collision_window | 25.42 | 35.07 / 25.42 / 15.75 | +0.41 | 80.0 / 73.3 | 25.47 | 72.5 |
| e44_verifier_booster | first_stage_plain | 24.77 | 35.07 / 23.96 / 15.27 | -0.24 | 76.0 / 70.3 | 24.78 | 68.1 |

`e38_jepa_finetune` failed: OutOfMemoryError: CUDA out of memory. Tried to allocate 530.00 MiB. GPU 0 has a total capacity of 14.56 GiB of which 45.81 MiB is free. Including non-PyTorch memory, this process has 14.52 GiB memory in use. Of the allocated memory 14.17 GiB is allocated by PyTorch, and 107.18 MiB is reserved by PyTorch but unallocat

`e42_cnn13_203d` failed: data service: OutOfMemoryError: CUDA out of memory. Tried to allocate 772.00 MiB. GPU 0 has a total capacity of 14.56 GiB of which 343.81 MiB is free. Including non-PyTorch memory, this process has 14.22 GiB memory in use. Of the allocated memory 13.92 GiB is allocated by PyTorch, and 67.15 MiB is reserved by PyTorch but unallocat

`e43_stack_203d` failed: data service: OutOfMemoryError: CUDA out of memory. Tried to allocate 772.00 MiB. GPU 0 has a total capacity of 14.56 GiB of which 343.81 MiB is free. Including non-PyTorch memory, this process has 14.22 GiB memory in use. Of the allocated memory 13.92 GiB is allocated by PyTorch, and 67.15 MiB is reserved by PyTorch but unallocat

`e46_cnn13_shape_203d` failed: data service: OutOfMemoryError: CUDA out of memory. Tried to allocate 772.00 MiB. GPU 0 has a total capacity of 14.56 GiB of which 343.81 MiB is free. Including non-PyTorch memory, this process has 14.22 GiB memory in use. Of the allocated memory 13.92 GiB is allocated by PyTorch, and 67.15 MiB is reserved by PyTorch but unallocat

`e45_verifier_net203` failed: data service: OutOfMemoryError: CUDA out of memory. Tried to allocate 772.00 MiB. GPU 0 has a total capacity of 14.56 GiB of which 343.81 MiB is free. Including non-PyTorch memory, this process has 14.22 GiB memory in use. Of the allocated memory 13.92 GiB is allocated by PyTorch, and 67.15 MiB is reserved by PyTorch but unallocat

`e53_days488` failed: data service: TypeError: keywords must be strings

## Batch 4

| experiment | family | status | s | M | day / week / month | dM (interval) | a2 | skill | P5 / P20 any | P5 / P20 collision | Meq | PF2 | PF5 (events per day) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e01_bar | control | ok | 30 | 25.01 | 34.75 / 25.02 / 15.25 | - | 7.17 | 17.84 | 81.3 / 71.7 | 73.3 / 57.3 | 25.01 | 77.4 | 71.0 (26.2) |
| e42_cnn13_203d | seed network | ok | 251 | 28.49 | 46.01 / 24.47 / 14.99 | +3.48 (+2.64 to +4.30) | 9.55 | 18.94 | 74.7 / 70.0 | 65.3 / 56.7 | 26.78 | 71.4 | 67.6 (27.8) |
| e43_stack_203d | seed network | ok | 202 | 28.30 | 44.19 / 25.21 / 15.50 | +3.29 (+2.59 to +4.00) | 10.04 | 18.26 | 82.7 / 67.0 | 68.0 / 55.3 | 26.26 | 71.0 | 69.8 (25.8) |
| e45_verifier_net203 | verifier | ok | 225 | 27.16 | 43.51 / 23.56 / 14.40 | +2.15 (+1.20 to +3.09) | 8.34 | 18.81 | 80.0 / 74.3 | 70.7 / 59.3 | 25.30 | 80.3 | 71.4 (25.7) |
| e46_cnn13_shape_203d | verifier | ok | 224 | 27.69 | 43.36 / 24.26 / 15.46 | +2.69 (+2.07 to +3.29) | 8.74 | 18.95 | 73.3 / 67.7 | 57.3 / 54.3 | 25.76 | 69.1 | 68.3 (27.3) |
| e38_jepa_finetune | representation | ok | 228 | 22.71 | 36.68 / 21.14 / 10.31 | -2.30 (-3.16 to -1.46) | 8.10 | 14.61 | 26.7 / 33.0 | 17.3 / 22.3 | 21.32 | 31.8 | 36.6 (63.9) |
| e53_days488 | data size | ok | 166 | 25.65 | 35.79 / 25.53 / 15.63 | +0.64 (+0.01 to +1.24) | 7.51 | 18.14 | 80.0 / 70.0 | 66.7 / 56.3 | 25.42 | 77.7 | 69.6 (26.3) |

Variants printed by the same experiments (not eligible for the keep rule):

| experiment | variant | M | day / week / month | dM | P5 / P20 | Meq | PF5 |
|---|---|---|---|---|---|---|---|
| e43_stack_203d | network_alone | 27.01 | 42.77 / 23.90 / 14.36 | +2.00 | 80.0 / 67.3 | 25.52 | 64.8 |
| e43_stack_203d | booster_alone | 25.01 | 34.75 / 25.02 / 15.25 | +0.00 | 81.3 / 71.7 | 25.01 | 71.0 |
| e45_verifier_net203 | head_collision_window | 28.46 | 43.53 / 25.19 / 16.67 | +3.46 | 72.0 / 72.7 | 26.43 | 71.3 |
| e45_verifier_net203 | first_stage_plain | 28.27 | 46.27 / 23.77 / 14.76 | +3.26 | 80.0 / 66.0 | 26.63 | 66.5 |
| e38_jepa_finetune | from_scratch_same_time | 22.60 | 38.87 / 19.23 / 9.69 | -2.41 | 36.0 / 39.3 | 20.48 | 35.7 |

## Confirmation slice (16-30 Nov 2024, 4,844 collisions; thresholds frozen on the search slice; used once per batch)

| batch file | experiment | M | day / week / month | dM against the bar (interval) | skill | P5 (events) | P20 (events) |
|---|---|---|---|---|---|---|---|
| batch_1.txt | e01_bar | 21.46 | 29.89 / 21.49 / 12.99 | - | 16.77 | 82.0 (61) | 76.3 (253) |
| batch_1.txt | e12_days203 | 22.38 | 31.73 / 22.19 / 13.21 | +0.92 (+0.32 to +1.54) | 17.01 | 87.7 (73) | 77.8 (248) |
| batch_3.txt | e01_bar | 21.46 | 29.89 / 21.49 / 12.99 | - | 16.77 | 82.0 (61) | 76.3 (253) |
| batch_3.txt | e51_days203_big | 22.74 | 31.96 / 22.30 / 13.96 | +1.28 (+0.66 to +1.94) | 17.93 | 88.1 (67) | 80.1 (246) |
| batch_3.txt | e54_days203_history | 22.25 | 31.83 / 21.88 / 13.03 | +0.79 (+0.26 to +1.29) | 17.04 | 87.3 (63) | 76.0 (250) |
| batch_4.txt | e01_bar | 21.46 | 29.89 / 21.49 / 12.99 | - | 16.77 | 82.0 (61) | 76.3 (253) |
| batch_4.txt | e42_cnn13_203d | 24.24 | 39.86 / 19.90 / 12.94 | +2.78 (+2.26 to +3.23) | 18.18 | 77.8 (63) | 74.6 (236) |
| batch_4.txt | e43_stack_203d | 24.99 | 39.62 / 21.86 / 13.48 | +3.53 (+2.85 to +4.14) | 18.38 | 80.0 (85) | 74.3 (288) |

## Sealed month: February 2024 (opened once, after the freeze below)

Freeze written 2026-12-31 03:32:50 (thresholds of each model from the search slice; `inbox/final.txt`).

| model | collisions in range | M | day / week / month (interval by day) | no skill a2 | skill | false alarms per sensor per day obtained | dM against the bar (interval) | P5 any / collision (events per day) | P20 any / collision (events per day) |
|---|---|---|---|---|---|---|---|---|---|
| e01_bar | 10161 | 22.14 | 31.40 (29.4-33.2) / 21.71 (20.1-23.2) / 13.31 (11.8-14.8) | 10.60 / 3.32 / 0.92 | 17.20 | 0.506 / 0.129 / 0.028 | - | 76.5 / 63.6 (4.5) | 68.1 / 55.0 (19.0) |
| e51_days203_big | 10161 | 23.77 | 33.39 (31.7-34.8) / 23.42 (21.9-24.8) / 14.51 (12.9-16.1) | 11.47 / 3.29 / 0.96 | 18.53 | 0.586 / 0.123 / 0.027 | +1.63 (+1.16 to +2.15) | 77.4 / 73.4 (4.3) | 69.5 / 55.9 (19.7) |
| e43_stack_203d | 10161 | 21.63 | 34.08 (31.9-35.9) / 18.94 (17.0-20.7) / 11.85 (10.4-13.3) | 15.32 / 2.94 / 0.85 | 15.25 | 0.902 / 0.140 / 0.036 | -0.52 (-0.87 to -0.18) | 69.0 / 60.9 (6.0) | 64.5 / 52.6 (20.5) |

