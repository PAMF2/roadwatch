"""handover.md for the live product (../..), written from frozen.json and the August results.

  python 12_handover.py"""
import json
import os

from pc import ROOT, WORK, write_text
from pe import fmt_pct

F = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
T = json.load(open(os.path.join(WORK, "test_aug.json"), encoding="utf-8"))
MAIN = F["main"]
VN = {"ctx": "all sensor inputs", "nc": "no clock or place inputs"}
L = ["# Handover: second-stage verifier for the freeway incident alerts (for `../..`)\n",
     "From `.`. Read `results.md` first: it says what precision was reached on the sealed month "
     "(August 2024) and for what share of incidents. This file says how to run it.\n",
     "## What to copy\n",
     "- `verify.py`: `verify(event_features, head='a', variant=None) -> score`, `thresholds(head)`, `decide(score, head, target)`.",
     "- `frozen.json`: candidate cut, input names, thresholds of every head and variant, hashes of the boosters.",
     "- `model/verifier_<variant>_<head>.txt`: LightGBM boosters (6 files).",
     "- `05_features.py`: `features_block(...)`, the one definition of the inputs (used for training and for the sealed test); "
     "`pc.py` for `corridor()`.\n",
     "## Pipeline\n",
     f"1. First stage: DetectorXT's booster `GB` gives a score per station and 5-minute step. A step with score >= "
     f"{F['candidate_cut']} is a **candidate step** (about 1% of measured steps).",
     "2. Build the inputs of each candidate step with `features_block` and call `verify`. Fire when the score is at or above the "
     "threshold of the wanted level (table below).",
     "3. Alarm = a fired step with no fired step at that station in the 30 minutes before. Event = alarms on the same route and "
     "direction within 2 miles and 15 minutes, merged; it carries the station of its first alarm and the **head** (the most "
     "downstream station of the unbroken run of slow stations that starts at the event's station; `features_block` returns it). "
     "Show the head, or the stretch from the station to the head, as the place of the cause: the incident is usually downstream "
     "of where the alarm starts.",
     f"4. Main variant: `{MAIN}` ({VN[MAIN]}). The other variant is frozen too (second line in `results.md`).\n",
     "## Operating levels (thresholds frozen on November 2024; what they gave on August 2024, never seen before)\n",
     "| head | target on November | reached on November | threshold | August: events per day (8 districts) | (a) any incident | (b) collision | (a) or (d) | chance of the head's own rule | collisions found (coverable) |",
     "|---|---|---|---|---|---|---|---|---|---|"]
for h, lab in (("a", "a"), ("b", "b"), ("ad", "a or d")):
    for t, v in F["variants"][MAIN]["thresholds"][h].items():
        o = T["variants"][MAIN][h]["targets"][t]
        ch = {"a": o["chance_a"], "b": o["chance_b"], "ad": o["chance_ad"]}[h]
        L.append(f"| `{h}` | {t}% under ({lab}) | {'yes' if v['reached_on_november'] else 'no (highest kept)'} | {v['th']:.3f} | "
                 f"{o['events_per_day']:.1f} | {fmt_pct(o['prec_a'], o['prec_a_ci'])} | {fmt_pct(o['prec_b'], o['prec_b_ci'])} | "
                 f"{fmt_pct(o['prec_a_or_d'], o['prec_a_or_d_ci'])} | {fmt_pct(ch)} | {fmt_pct(o['found_col_cov'], d=2)} |")
L += ["",
      "(a) = any incident in the dispatch log on the same route within 3 km, logged 30 min before to 60 min after the event; "
      "(b) = a collision, same window; (d) = an incident up to 10 km downstream of the head, 120 min before to 60 after. "
      "Chance = the same events against the log of other weeks.\n",
      "## Inputs (names and order: `frozen.json` -> `all_inputs`; a variant uses the subset in `variants.<v>.inputs`)\n",
      "All inputs use only values known at the step (stamp + 5 minutes) and earlier days. Missing = NaN (the boosters accept it). "
      "Estimated values (PeMS '% observed' = 0, or a copy of the week before) must be set to missing first, as in training.\n",
      "- `gb0..gb5`, `gb_max12`, `gb_mean12`: first-stage score at the station now, 5..25 minutes ago, maximum and mean of the last hour. "
      "`run_len`, `cand_n24`: candidate steps in a row now, and in the last 2 hours. `gb_p-3..gb_p+3`: score now at the 3 stations "
      "upstream (-) and downstream (+). `gbmax3_up1/dn1`: maximum of the last 15 minutes at the first neighbours. `ncand_*`: "
      "candidate steps in the corridor (6 stations each way): now, last 30 minutes, 30-120 minutes ago, up- and downstream apart.",
      "- `v*`, `o*`, `q*`: speed (mph), occupancy (0-1), flow (vehicles per 5 minutes) at the station at lags 0, 1, 2, 3, 6, 11 steps. "
      "`pv0`, `po0`, `pq0`: usual values (median of the same step in the 6 earlier weeks, 3-step mean). `dv0`, `do0`, `qr0`: "
      "difference or ratio to usual. `ff`: free speed (85th percentile of the last 7 days), `v_ff`, `pv_ff`.",
      "- Corridor, position -6 (upstream) to +6 (downstream), neighbours = next measuring stations of the same route and direction "
      "within 3 miles per hop (`corridor()`): `dv_p*` speed minus usual now, `dv3_p*` 15 minutes ago, `do_p*`, `do3_p*` the same for "
      "occupancy, `qr_p*` flow over usual, `v_p*` speed, `dist_p*` signed miles.",
      "- Queue summary (slow = speed under 0.75 x usual or under 40 mph): `own_slow`, `n_dn_slow`, `n_up_slow`, `head_mi`, `tail_mi`, "
      "`qlen_mi`, the same 15 minutes ago (`*3`), growth in miles per hour, `n_slow*` slow stations now / 15 / 30 minutes ago, "
      "`qr_past_head`, `do_step_head`, `dv_step_head`, `dv_past_head` (the station past the head), `slow_since*` steps the station and "
      "its neighbours have been slow, `fall5_max*` largest 5-minute speed fall in the last 30 minutes, `rise_o_max`.",
      "- Recurrence, from the 14 earlier days at this clock (+-1 step): `rec_valid` days with a value, `rec_asslow` share as slow as "
      "now (+5 mph), `rec_slow75` share under 0.75 x free speed, `rec_fall` share with a fall of 8 mph in 10 minutes, `rec_min_minus_v`.",
      "- Sensor health: `meas_day`, `meas_hr` share of measured steps in the last day and hour (also first neighbours), `rep_v/q/o` "
      "repeated values in the last hour, `q_zero`, `leff_ratio` (speed x occupancy / flow against usual), `nb_dis` (deviation from "
      "the neighbours' deviation), `lone`, `n_cor_meas`.",
      "- Context (variant `ctx` only): `tod` step of day, `dow`, `weekend`, `district`, `rural`, `lanes`. There is no per-lane "
      "series in the training data, so no lane-spread input exists.\n",
      "## What the live run needs per candidate step\n",
      "- 2 hours of speed, occupancy, flow, usual values and first-stage scores for the station and 6 stations each way;",
      "- the speed at this clock on each of the 14 earlier days, and the last 7 days of speed of the station (free speed, share measured);",
      "- the station table with route, direction, absolute postmile, district, lanes (road width / lane width), rural flag.",
      "`features_block` takes whole blocks (all stations, one day); for live use call it with the last 24 + 1 steps as the block.\n",
      "## Cautions\n",
      "- The thresholds were set on November 2024 and checked on August 2024 with DetectorXT's 2024 booster. With the live booster, "
      "station set and year, the score scale and the rates will differ: re-set the thresholds on live candidates, and keep the "
      "label-free false-alarm budget tracker of `../arxiv-inputs/handover.md` on the event rate.",
      "- Where the dispatch log is dense, a match is often chance (see the chance column). Do not read 80% as 'four in five alerts "
      "are incidents the detector found'; read it as 'four in five alerts have a logged incident nearby in time'.",
      "- The input `minutes since the last incident logged nearby` makes precision (a) trivially high (an incident logged in the "
      "last 30 minutes satisfies (a) by definition). It is not in these boosters. If the product joins alerts with the live CHP "
      "feed, show that as 'already reported', not as a detection.",
      "- Licence of the training data (XTraffic, CC BY-NC 4.0): research use, not commercial.",
      "- Self-check after copying: `python verify.py` (must print a largest difference of 0 from the stored November scores).", ""]
write_text(os.path.join(ROOT, "handover.md"), "\n".join(L))
print("handover.md written")
