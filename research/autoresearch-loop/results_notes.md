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
