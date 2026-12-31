# Ideas: why every method stops at the same level, and what could move the ceiling

Written 2026-12-30 18:20, before any number of this folder. Updated after each batch (log at the end).

## 1. Why seven approaches stop at the same place

The facts from the earlier rounds:

- Booster, corridor network, stack, 2017 model, 2026 model, 22 evolved programs, arXiv inputs: all land at about
  32 / 23 / 15% of collisions found at 1 false alarm per sensor per day / week / month. Three different input
  sets give the same score (`../program-search/lessons.md`).
- Only about 35% of in-range collisions slow the nearest sensor by 20% at all, and 16% of the same places and
  clocks do so on other weeks. So the net visible share is about 19 points, the weekly level finds 22.5%, of
  which 3.2 is chance: **the detectors already find about as many collisions as leave a mark that chance does
  not explain**. The model is not the limit.
- 31% of collision-sensor pairs show a "strong drop"; 69% have no onset.
- The precision tiers stop at about 84% because the alarms that match nothing are real queues whose cause was
  logged more than 3 km away or more than an hour before (21 of 30 read by hand).

So the ceiling has four parts, and each needs a different kind of change:

1. **Physics of the sensor** (most of it). A crash that blocks no lane, at night, or between two loops half a
   mile apart moves a 5-minute station average by less than its normal scatter. No model on the same numbers
   can recover it. Only *new measurements* can: finer time (30 s), finer space (per lane), other detectors on
   the same road (HOV lane, ramps), or another source (cameras, the dispatch feed itself).
2. **Label and measure.** The logged minute is the call, not the crash; unlogged incidents sit among the
   negatives; the measure counts an alarm only at a sensor within 800 m and inside -15..+30 min, although a
   queue is seen upstream and later. Part of the "missed" collisions is detected in the wrong place by this
   definition, and part of the "false alarms" is true. A change of framing (footprint) moves the *reported*
   number, but the fixed metric of this loop does not reward it; it is tested through labels and inputs only.
3. **Prior.** With 1-5% of alarms true, the allocation of the alarm budget matters as much as the likelihood.
   Where and when collisions happen (location history, weather) is information no round has used.
4. **Estimation.** 40 days of training, 1.1% of negatives, one seed. If the learning curve still rises, more
   months is the cheapest lever; if it is flat at 20 days, estimation is not the limit and every "better model"
   idea is closed at once.

Reading: ideas that add **information** (1, 3) can move the ceiling; ideas that re-fit the same information (4
and most of "model" ideas) can only close the gap between the model and the ceiling, which is already small.
The loop therefore spends its first batch on measuring (a) the noise floor, (b) the learning curve, (c) the
cheapest new information on the 5-minute base, and the local 30-second check decides whether the larger step
(a 30-second base) is worth building.

## 2. Ranked list (expected gain on M = mean share at the three levels, in points; cost in runner work)

Probability = my belief that the gain exceeds the noise floor (about half a point). Families are the arms of the
bandit that allocates later batches.

| # | idea | family | what it changes | expected gain | P(gain) | cost | batch |
|---|---|---|---|---|---|---|---|
| 1 | **30-second per-lane data** (lane blocked: one lane's flow at zero while the others flow; lane speed spread; sharp onset) | new measurement | the ceiling itself | +5 to +15 if the local check shows collisions hidden from 5 minutes; 0 otherwise | 0.4 | high: new base (2026 raw files, crash reports), own split | local check now; track from batch 2 if the rule in plan section 6 says so |
| 2 | **More training months** (learning curve 10 / 20 / 40 / 111 / 200 days) | data size | estimation | +0.5 to +2 if the curve still rises at 40 days | 0.45 | low (downloads) | 1 |
| 3 | **Location prior**: collisions per sensor in earlier months, by time band, as an input | prior | allocation of the alarm budget | +1 to +3 on M; part of it chance (a2 guard) | 0.5 | low | 1 |
| 4 | **HOV lane and ramp detectors as inputs** (HOV-minus-mainline speed is a per-lane signal that exists in the 5-minute base; off-ramp surge and on-ramp starvation mark a blockage between loops) | new measurement | information | +0.5 to +3 | 0.35 | medium (second sensor table) | 2 |
| 5 | **Vehicle conservation**: cars in minus cars out between consecutive stations, accumulated 15-60 min, against the usual imbalance (unexplained storage = a queue between loops) | new framing | information from flow, which the speed-led inputs under-use | +0.3 to +2 | 0.3 | low | 1 |
| 6 | **Other incident types as positives** (hazards, stalls, fires: 2.4 times more positives, same physics) | labels | estimation and label noise | +0.3 to +1.5; may lower precision for collisions | 0.3 | low | 1 |
| 7 | **Longer context**: the same clock on the previous 6 weeks and the previous day (spread, worst week, how often slow) | inputs | recurring congestion against new slowdown | +0.3 to +1 (evolve found +0.5 with 7 days) | 0.3 | low | 1 |
| 8 | **Counterfactual forecast** (what the corridor would do with no incident, from upstream flow and profile; alarm on accumulated error) and **JEPA latent surprise** (predict the target encoder's latents of the next 15-30 min; surprise = latent distance) with the value-forecast baseline beside | representation | a conditional "usual" instead of the time-of-week median | +0.3 to +2; the booster already sees lags, so the gain must come from space-time accumulation | 0.25 | high (two networks inside 6 min) | 2 |
| 9 | **Decision layer by offline RL** (fire / wait / dismiss per developing event; fitted Q iteration on logged episodes with corridor state, queue growth, time since onset) against threshold + persistence at equal false-alarm rate | decision | when to fire, not what to score | +0.3 to +1.5 at week/month levels; 2017 attempt gave 0 | 0.25 | medium | 2 |
| 10 | **Impact-based labels** (positives only where something is visible; invisible collisions left out) | labels | label noise | +0 to +1.2 (evolve: +1.2 inside noise; onset-only: -2.1) | 0.25 | low | 1 |
| 11 | **Self-training**: high-score unlogged events of the train span leave the negatives (variant A) or become positives (variant B) | labels | unlogged incidents among the negatives | +0.2 to +1 | 0.25 | low | 2 |
| 12 | **Duration and clearance as auxiliary targets** (the log has duration: weight or second head for collisions open 30+ min) | labels | separates blocking crashes from fender-benders | +0.2 to +1; more for precision | 0.25 | low | 2 |
| 13 | **Sampler policy for hard negatives** (bandit over negative strata, reward = gain on the tune slice after a short fine-tune), since top-score mining collapsed | loss/sampling | the low false-alarm region | +0.2 to +1 | 0.2 | medium | 2-3 |
| 14 | **Ranking loss for the low false-alarm region** (pairwise / partial-AUC objective, or negatives weighted by rank) | loss/sampling | month level and precision tiers | +0.2 to +0.8 | 0.2 | low | 2 |
| 15 | **Footprint detection** (label the queue upstream and the discharge downstream, 0-5 km, 0-45 min, instead of the logged minute; score pooled along the corridor) | new framing | where and when the mark is | 0 to +1 under the fixed metric; more under a footprint metric (not this loop's) | 0.2 | medium | 2-3 |
| 16 | **Per-state thresholds** (night / free flow / usually congested) | decision | budget allocation | about 0: a calibrated booster already thresholds the likelihood ratio | 0.1 | low | 1 (asked) |
| 17 | **Corridor as a graph with ramps** (message passing) | model | same information as 4 with more model | about 0 beyond idea 4 | 0.1 | high | only if 4 gains |
| 18 | **Pretraining on all sensors without labels** (masked reconstruction) | representation | estimation | about 0 unless the learning curve rises | 0.1 | high | covered by 8 |
| 19 | **Sensor health model** (which sensors are blind: imputed from neighbours) | inputs | removes undetectable "in range" | 0 on the fixed metric (in-range is fixed); station constants gave -1.2 in evolve | 0.1 | medium | not planned |
| 20 | **Calibration by station** | decision | budget allocation | negative twice in evolve | 0.05 | low | not planned |
| 21 | **Per road type models** | model | estimation | about 0 (trees already split on usual speed and flow) | 0.05 | low | not planned |

The bandit over families (searcher) starts after batch 1 with these priors as a weak prior mean
(prior mean = 0.3 points, prior standard deviation 1 point for every family: the table above orders the first
batch only, it does not feed the posterior).

## 3. What would count as moving the ceiling

- On the 5-minute base: M above the bar by more than the noise floor **with skill (M - a2) not lower**,
  confirmed on 16-30 Nov. A gain that is only prior (idea 3) is reported as "allocation", not as detection.
- On the 30-second question: the decision rule of plan section 6.

## Update log

(appended after each batch)

### 2026-12-30 18:54 after the 30-second check

- Idea 1 (30-second per-lane data): measured. Ceiling unchanged at the 16% placebo level (48.8% -> 48.1%); +5.7
  points at 5% placebo (interval +1.7 to +10.1), from time resolution (1-minute flow drop, occupancy jump), not
  from lanes (blocked-lane statistic 7.7% at 5% placebo). Rank lowered from 1 to "product add-on for the
  precision tiers"; no 30-second base is built unless the district-8 follow-up shows more.

### 2026-12-30 19:10 ideas added by the owner (ranked with the rest; all go to batch 2 as forced exploration)

| # | idea | family | expected gain | P(gain) | cost |
|---|---|---|---|---|---|
| 22 | Bandit over idea families as the searcher (Thompson sampling, reward = M gain) | searcher | allocates budget; no gain by itself | - | low (`bandit.py`) |
| 23 | Offline RL decision layer: fire / wait / dismiss per developing event (fitted Q iteration, corridor state) | decision | +0.3 to +1.5 at week / month | 0.25 | medium |
| 24 | Sampler policy for hard negatives (bandit over strata, reward = tune gain after a short fine-tune) | loss/sampling | +0.2 to +1 | 0.2 | medium |
| 25 | JEPA latent prediction on corridor "video": surprise, frozen embedding, fine-tune; value-forecast control | representation | +0.3 to +2 | 0.25 | high |
| 26 | Counterfactual forecast error accumulated over space and time | representation | same as 25's control | 0.25 | shared with 25 |
| 27 | GANomaly-like anomaly score from incident-free windows | generative | +0 to +1 (anomaly = "unusual", which the usual-value inputs already measure) | 0.15 | medium |
| 28 | Conditional GAN of incident windows to add rare positives; physics injection as comparator | generative | about 0 (no new information); physics injection may help night collisions a little or hurt | 0.1 | medium |
| 29 | Graph attention over the road graph with interchange and opposite-carriageway edges | graph | +0 to +1 over the corridor network; both below the booster unless stacked | 0.2 | high |
| 30 | Duration and clearance as auxiliary targets | labels | +0.2 to +1 | 0.25 | low (batch 3) |
| 31 | Self-training on unlogged events | labels | +0.2 to +1 | 0.25 | low |

Checked before writing batch 2: in the XTraffic files only about 55% of HOV and ramp detectors carry measured
data (33% in district 7; ramps have flow and occupancy only), so idea 4 (HOV and ramps) can help at most about
half of the stations; kept for batch 3.

### 2026-12-30 19:47 seed families reported by other rounds (both go to batch 3)

| # | idea | family | evidence elsewhere | what this loop adds | cost |
|---|---|---|---|---|---|
| 32 | 13-station x 120-minute corridor network, top-3 bag loss + plain-label term, **6 training months** | seed network | sealed May 2024: network 44.9 / 27.1 / 17.8 against booster 35.5 / 26.2 / 16.9, but at 0.96 against 0.72 daily false alarms; on November the gain was at the day level only (42.2 against 32.7; week 24.0 against 23.9) | the same network under 6 minutes, 40 days against 203 days (learning curve of the network), stack with the booster, all compared at equal false-alarm rate (Meq) | high |
| 33 | Second-stage **verifier** on candidate steps (score trajectory, corridor shape, queue, recurrence, sensor health) | verifier | sealed August 2024: +12.2 points of event precision at 5% of collisions found, on the booster's candidates | the verifier on the 203-day network's candidates; the verifier's summary inputs inside the network; precision at fixed found share (PF2, PF5) as second metric | medium |

Reading before any number of this loop: these two say the plateau has two exits that are not "a better model on
the same rows": more training months combined with a wider context (the day level), and a second look at
candidates with event-shaped inputs (the precision end). Neither moves the visibility ceiling; both use more of
what is visible.

### 2026-12-30 20:35 after batches 1 and 2 (24 experiments)

Ranking by what was measured (M against the bar 25.01; noise floor 0.30):

| idea | measured | status |
|---|---|---|
| 2 more training months (booster) | +0.65 at 203 days, confirmed +0.92 [+0.32, +1.54] on 16-30 Nov; curve +0.3 per doubling | **kept; extended to 488 days and to the network in batch 3** |
| 7 longer history inputs | +0.28 (inside noise) | part for combos (batch 3) |
| 16 per-state thresholds | +0.21 against the bar, +0.45 against its own model | closed alone |
| 3 location prior | +0.02 (week +1.0, month +0.7, day -1.6; a2 +0.7) | allocation, not detection; combo in batch 3 |
| 25 JEPA surprise / embedding | +0.01 / -0.23; alone 4.35 | closed for surprise and embedding; fine-tune in batch 3 |
| 26 counterfactual value forecast | -0.14; alone 16.45 | closed as an input (redundant) |
| 27 GANomaly anomaly score | -0.25; alone 9.66 | closed |
| 28 conditional GAN positives / physics injection | -0.20 / -1.76 | closed |
| 24 sampler policy for negatives | -0.37; all arms negative on tune | closed: random negatives are right |
| 31 self-training | -0.93 / -1.25 | closed |
| 6 other incident types as positives | -0.23 | closed as label |
| 10 impact-based labels | -1.07 | closed |
| 5 vehicle conservation inputs | -0.71 | implementation suspect; no slot from the bandit |
| 23 RL fire / wait / dismiss | -3.36 against the bar, -3.1 against its own model plain | closed (third independent failure of a stopping policy) |
| 29 graph attention with cross-carriageway edges | 17.92 against 20.41 for the corridor network, both far under the booster | closed for this budget |
| 1 30-second per-lane data | ceiling unchanged; +3 to +6 points at 5% placebo, not significant in the second district | closed for the loop |

Pattern so far: everything that re-reads the same 60 minutes at the same three stations (labels, samplers,
representation, generators, decision rules) lands inside the noise or below. The one confirmed gain is more data.
Batch 3 tests the two other exits reported elsewhere: wider context with more months (13 stations x 120 min
network), and a second stage with event-shaped inputs.

### 2026-12-31 00:05 after batches 3 and 4 (49 experiments): final ranking by what was measured

Equal-rate mean Meq against the bar's 25.01 (noise floor 0.30); "confirmed" = 16-30 Nov, frozen thresholds.

| rank | idea | measured | status |
|---|---|---|---|
| 1 | Wide-context corridor network (13 stations x 120 min) **with 203 training days** | Meq 26.78 (+1.77; day +4.5, week +0.7, month 0.0); confirmed M +2.78; precision lower (PF5 67.6 against 71.0) | gain at the day level; needs months (40 days: Meq 24.63) |
| 2 | Stack of that network and the booster | Meq 26.26 (+1.25); confirmed M +3.53 [+2.85, +4.14], best on the confirmation slice | frozen for the sealed month |
| 3 | 203 days + larger booster | Meq 26.07 (+1.06), gains at all three levels and in precision (PF5 74.0, PF2 82.1); confirmed +1.28 | frozen for the sealed month; best for week / month and for precision |
| 4 | Verifier on candidates (second stage) | on the network: PF5 +4.9, PF2 +8.3 over its first stage, month level +1.4 at equal rate, Meq unchanged; on the booster: PF5 +4.4 | precision tool, not a detection gain; needs more candidate days than this loop gave it |
| 5 | More months for the booster at fixed size | +0.23 at equal rate at 203 days, flat at 488 | closed: the booster needs capacity, not rows |
| 6 | Longer history inputs; location prior; per-state thresholds | +0.1 to +0.3, inside noise | closed |
| - | 30-second per-lane data | ceiling unchanged | closed for the loop |
| - | JEPA (surprise, embedding, fine-tune), value forecast, GANomaly, conditional GAN and physics positives, RL fire / wait, RL sampler, self-training, impact labels, other types as positives, duration target, footprint labels, HOV and ramp detectors, graph attention, conservation, tail weights | 0 or negative (journal) | closed |

Why the plateau, after the loop: the ceiling of visibility did not move (no new measurement helped: 30-second
lanes, HOV, ramps, opposite carriageway untested). What moved is how much of the visible part is used at a
generous alarm budget: a model that reads 13 stations over two hours, fed five times more months, finds 4.5
points more collisions at the bar's daily rate. At strict budgets nothing of this loop beats a larger booster on
the same months, and the verifier only restores the precision the network loses.

Bandit after batch 4: the seed-network family has posterior mean +1.46 (next: data size +0.47); a batch 5 would
spend all six free slots there (stack with the larger booster, three seeds, verifier on the stack, 488-day
network). It is written (`ar_runner_b5.py`, `AR_BATCH=5`) and not run: the sealed month has been opened.
