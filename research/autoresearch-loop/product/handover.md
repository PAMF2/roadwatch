# Handover: what the autoresearch loop gives the live product

From `../autoresearch-loop`. Numbers and their limits: `results.md` (read it first). Research use only:
the training data (XTraffic, Kaggle `gpxlcj/xtraffic`) is CC BY-NC 4.0.

The final run froze three models on the search slice (1-15 Nov 2024) and scored February 2024 once. They come out
of the GPU session in `/content/ar/final.zip` (put its content in this folder):

| file | what |
|---|---|
| `freeze.json` | for each model: thresholds (`levels` -> `day` / `week` / `month` -> `th`, `k`) and the two event thresholds (`P` -> `5`, `20`), all in the units of that model's score; time of the freeze; hash of the metric code |
| `final_e01_bar_0.json` | the bar: XGBoost booster, 127 inputs, 40 training days (reference only) |
| `final_e51_days203_big_0.json` | **the booster to use**: same 127 inputs, 203 training days, 900 rounds, 127 leaves |
| `final_e43_stack_203d_0.json`, `final_e43_stack_203d_net0.pt` | the stack: a bar-sized booster and the weights of the 13-station x 120-minute corridor network |
| `sealed.json` | the February 2024 numbers of the three models |

## 1. The booster (`e51_days203_big`): drop-in

It uses exactly the inputs of `common.features(..., profile=True)` of `../2024-dispatch-log`, same order (checked
equal on 5,000 rows by `test_feats.py`), so the live scorer changes only the model object and the thresholds:

```python
from ar_live import Winner
w = Winner(name="e51_days203_big")       # loads final_e51_days203_big_0.json and freeze.json from this folder
z = w.predict(X, raw_score=True)         # same call as the LightGBM boosters in score_live.py
th, k = w.levels["week"]["th"], w.levels["week"]["k"]
```

`python ar_live.py` is a self-check (loads the booster, scores one empty row). The score scale is not the scale
of the frozen LightGBM model: take thresholds from `freeze.json`, never from the old `frozen.json`. As for every
threshold of this work they were set on 2024 data: on the live feed keep the label-free budget tracker of
`../arxiv-inputs/handover.md` and re-set them on live scores.

What it buys, from this loop's measurements: more collisions at all three false-alarm levels at the same
false-alarm rates, and higher event precision, than the 40-day booster. It needs no new input and no GPU.

## 2. The corridor network and the stack (`e43_stack_203d`): a daily-level option, not a drop-in

- Inputs: raw speed, occupancy, flow and their usual values for the station and 6 measuring stations each way
  (same route and direction, 3 miles per hop), the last 24 five-minute steps; 5 side numbers (sin and cos of the
  clock, weekend flag, distance to the first neighbour each way / 3 miles). The exact code is in
  `ar_runner_b5.py`: `chain_k(..., K=6)`, `COR13`, `win13`, `chan8`, `side13`, class `Net13`, `score_net13`.
  Load the weights with `Net13().load_state_dict(torch.load("final_e43_stack_203d_net0.pt"))`.
- Stack score = 0.5 x standardized network score + 0.5 x standardized booster score, where "standardized" uses
  the mean and standard deviation of the scores of the scored span (`zscore` in the runner). Live, compute those
  two means and deviations on a trailing window (for example the last 7 days) and keep them fixed for the day.
- What it buys: about 3 to 5 points more collisions found at the daily level at an equal false-alarm rate,
  nothing at the weekly and monthly levels, and lower event precision than the booster. Use it only for a
  tier that accepts about one false alarm per sensor per day.
- It needs two hours of history for 13 stations and a forward pass per station and step (cheap on a CPU for the
  live station count: one convolution over 13 x 24 values).

## 3. The verifier (second stage)

Not frozen by this loop (its gain here was on precision only and smaller than in its own round). The version to
use is the one of `../precision-verifier/handover.md`; this loop adds one fact: placed on the corridor
network's candidates it raised the event precision at 5% of collisions found from 66.5% to 71.4% and at 2% from
72.0% to 80.3%, so if the network is used live, the verifier should sit behind it.

## 4. What not to build (measured here, see `results.md`)

30-second per-lane inputs for the ceiling; HOV and ramp detectors; JEPA or GAN-style anomaly inputs; synthetic
incidents; a fire / wait / dismiss policy; per-state thresholds; footprint labels under the present measure.
