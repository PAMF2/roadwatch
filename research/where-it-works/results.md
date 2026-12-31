# Where and when the collision detector is strong: 22 hypotheses, two bases

Analysis only; no model was changed. Plan written first: `plan.md` (hypotheses, predictions, what would refute
each; amendment of the domain rule written during discovery). One table per hypothesis: `tables.md`. Rules and
numbers for the product: `handover.md`. Figure: `figure.png`. Sources added: `sources.md`.

- **Base 2026** = the live round-two model on crash reports. Discovery 22-30 Nov 2026 (1,034 collisions in
  range), confirmation 1-14 Dec 2026 (1,980).
- **Base 2024** = the 2024 model on the complete dispatch log. Discovery November 2024 (9,562), confirmation
  December 2024 (9,774).
- **The confirmation periods were opened before** (for the round-one, round-two and 2024 results). Here every
  hypothesis was read on them once, with groups, cut points, domains and station lists frozen from discovery
  (`frozen_disc.json`, `domain_A.json`, `domain_B.json`, hashes in `frozen_before_confirmation.sha256`). This is
  confirmation on an already-opened period, not a blind test. I had already seen the published split by rush
  hour, day and night, and district (H5, H19) before writing the plan.
- "Found" = share of collisions in range with an alarm in the base's own window, at 1 false alarm per station
  per **week** unless said. Intervals: bootstrap over days. p: raw, and Holm-adjusted over the 22 primary
  contrasts.

## The three answers

**1. Where and when it is strong.** There is no domain in which it reaches a high found share together with
high precision. What moves the found share (confirmation, weekly level):

| factor | weak end | strong end |
|---|---|---|
| traffic in the 30 min before (2024 / 2026) | sparse 5% / 14%; free 13% / 21% | dense flowing 28% / 37%; already congested 35% / 34% (no skill there 7%) |
| severity | no injury 17% (2024), 23% (2026); hit and run 12% / 18% | ambulance en route 34% (2024); injured 41%, tow away 44%, both 49% (2026) |
| distance to the nearest measuring station | 600-800 m: 11% / 20%; 0.8-1.5 km 15%, 1.5-3 km 10% (2026) | 0-400 m: 24% / 31%; slope -1.7 pts per 100 m (2024) |
| measuring stations within 800 m | one: 13% / 24% | two or more: 27% / 35% |
| clock | 00-05 h 7% / 20%; 19-24 h 12% / 22% | rush hour 28% / 34% |
| collision type (2026) | sideswipe 20%, hit object 27% | rear end 36% |
| visible change at the sensor (2024) | none (46% of collisions): 4% found | visible (54%): 39% found |

Best frozen domains on confirmation: **wide road, flowing traffic, two sensors near** (2026: 19% of collisions)
finds **49%** (43-55) at 0.95 false alarms per station-day and 37% (32-43) at 0.25; the rest finds 32% and 27%
(at 0.72 and 0.14 false alarms per station-day, the frozen thresholds).
**Tow-away collisions on roads of 4+ lanes in non-sparse traffic** (16% of collisions; known only afterwards)
are found **54%** (47-62) against 25% for the others. **Do not trust**: light traffic on roads of 3 lanes or
fewer (2026: 16% of collisions, 11% found) and light traffic at night (2024: 18% of collisions, 8% found).
Precision stays low everywhere: at the weekly level 5-10% of alarm events match a recorded collision inside or
outside the domains; the most it reaches is about 45% (38-53) for the 6 strongest events a day (2% of the
collisions, 2026) and 31% for the 45 strongest a day (2024).

**2. What explains misses and false alarms.** Misses: 57% (2024) to 67% (2026) of the missed collisions show no
visible change at the sensor at all; a collision that does change traffic is found 39-50% of the time.
False alarms: recurring bottleneck hours are 5% of station time and give 26% (2026) to 40% (2024) of them (rate
x7 to x13); the worst 5% of stations of one period give 18% (2026) to 27% (2024) of the next period's; partly
observed sensors x1.65; district rates differ x13 and keep their order (rank correlation 0.92). Holidays have a
third of the false alarms of an ordinary weekday, the opposite of what I predicted. Rain, planned works, the
side of the sensor and spillback from downstream are not established.

**3. What an alarm predicts beyond its collision (2024, complete log).** In the 30-60 minutes after a
weekly-level alarm, 3.5 collisions per 100 alarms are logged 0.5-5 miles upstream against 2.2 at the same place
and clock in other weeks (x1.58, 1.34-1.82), also when the alarm itself matched no collision (x1.54). Of the
alarms with nothing logged within 3 km in the 90 minutes before (56% of alarms), 19.4% are followed by a logged
incident within an hour against 13.3% by chance (x1.46); the median lead is 24 minutes. The score does not rank
the logged duration (rank correlation 0.06) but it ranks the queue that follows (0.60) and the severity mix:
from under the weekly threshold to the top band the share with an ambulance en route goes from 16% to 33%
(2024) and the share with injuries from 30% to 59% (2026).

**Fixes.** None of the gates or exclusions beats simply moving the single threshold: each lowers false alarms
but loses more collisions than the unchanged detector loses at the same false-alarm rate. Tables below.

## Verdicts on the confirmation periods (22 primary contrasts, Holm-adjusted)

Found shares are at the weekly level (1 false alarm per station per week). pts = percentage points; x = ratio of rates. Interval: bootstrap over days.

| # | primary contrast (base) | predicted | discovery | **confirmation** (95% interval) | raw p | Holm p | verdict |
|---|---|---|---|---|---|---|---|
| H1 | dense minus other states (2024) | >= +10 pts | +5.0 | **+8.2 (+5.8 to +10.5) pts** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H2 | ambulance en route minus no injury (2024) | >= +5 pts | +14.3 | **+16.9 (+12.8 to +21.0) pts** | < 0.0001 | < 0.0001 | **supported** |
| H3 | slope of found share per 100 m (0-800 m) (2024) | about -1 pt per 100 m | -1.43 | **-1.68 (-2.17 to -1.18) pts per 100 m** | < 0.0001 | < 0.0001 | **supported** |
| H4 | 4+ lanes minus 2-3 lanes (2026) | >= +5 pts | +12.4 | **+8.4 (+1.6 to +14.9) pts** | 0.026 | 0.129 | undecided |
| H5 | rush hour minus other hours (2024) | >= +5 pts | +10.7 | **+10.0 (+7.2 to +12.8) pts** | < 0.0001 | < 0.0001 | **supported** |
| H6 | false-alarm rate, wet hours / dry hours (2024) | >= x1.5 | x1.36 | **x0.90 (x0.49 to x1.35)** | 0.695 | 1.000 | undecided |
| H7 | rear end minus hit object (2026) | >= +5 pts | +8.6 | **+9.3 (+4.4 to +14.5) pts** | 0.0027 | 0.019 | **supported** |
| H8 | found share, window on the notification time minus window on the recorded time (paired) (2026) | > 0 | -1.3 | **-0.7 (-1.4 to +0.1) pts** | 0.070 | 0.278 | undecided |
| H9 | share of false alarms from the discovery worst 5% of stations (2026) | >= 25% | 33.4% | **17.8% (16.3% to 19.4%)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H10 | false-alarm rate, bottleneck hours / elsewhere (2026) | >= x3 | x8.55 | **x7.25 (x5.99 to x8.79)** | < 0.0001 | < 0.0001 | **supported** |
| H11 | alarms matching no collision, near an open construction or maintenance log / same sensors and clock in other weeks (2024) | >= x2 | x2.40 | **x1.72 (x1.14 to x2.59)** | 0.012 | 0.073 | undecided |
| H12 | false-alarm rate, holiday days / other weekdays (2024) | >= x1.3 | x0.29 | **x0.34 (x0.28 to x0.41)** | < 0.0001 | < 0.0001 | **refuted** (opposite direction) |
| H13 | false-alarm rate, 50-99% observed / 100% observed (2026) | >= x2 | x1.54 | **x1.65 (x1.58 to x1.75)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H14 | collisions 0.5-5 mi upstream, 30-60 min after an alarm / same place and clock in other weeks (2024) | > x1.5 | x1.49 | **x1.58 (x1.34 to x1.82)** | < 0.0001 | < 0.0001 | **supported** |
| H15 | alarms with nothing logged before: followed by a logged incident within 3 km and 60 min / other weeks (2024) | > x1.5 | x1.40 | **x1.46 (x1.36 to x1.56)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H16 | rank correlation of the highest score in the window with the logged duration (2024) | rho >= 0.15 | 0.06 | **0.06 (0.03 to 0.08)** | < 0.0001 | 0.0003 | **refuted** |
| H17 | only upstream minus only downstream (2024) | >= +5 pts | -0.3 | **+0.4 (-2.3 to +3.2) pts** | 0.770 | 1.000 | undecided |
| H18 | share of missed collisions with no visible change (2024) | >= 60% | 56.9% | **57.0% (54.5% to 59.6%)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H19 | rank correlation of district false-alarm rates, discovery against confirmation (2026) | rho >= 0.7 | n/a | **0.92** | 0.0018 | 0.014 | **supported** |
| H20 | 2+ stations minus 1 (2024) | >= +5 pts | +13.4 | **+14.3 (+12.5 to +16.1) pts** | < 0.0001 | < 0.0001 | **supported** |
| H21 | share of alarms matching a collision: corroborated / isolated (2026) | >= x1.5 | x3.01 | **x2.49 (x2.02 to x3.04)** | < 0.0001 | < 0.0001 | **supported** |
| H22 | downstream already slow: false alarms minus matching alarms (2026) | > 0 | +9.4 | **+3.5 (-0.2 to +6.9) pts** | 0.074 | 0.278 | undecided |

## Domains, base 2026 (frozen on discovery, read on confirmation: 1980 collisions in range, 728 with injury or death)

- **X (rule of the plan)**: collision within 400 m of a measuring station; 2 or more measuring stations within 800 m.
- **X2 (traffic domain, amended rule; can gate alarms)**: not congested before (speed >= 50 mph); 4 or more lanes; 2 or more measuring stations within 800 m.
- **X3 (which collisions; cannot gate)**: not sparse (occupancy >= 3% or speed < 50 mph); tow away; 4 or more lanes.
- **Z (do not trust)**: light traffic before (speed >= 50 mph, occupancy < 7%); 3 lanes or fewer.

| domain | level | collisions (share of all / of severe) | found, alarms of the domain (interval) | found, discovery | false alarms per station-day inside (interval) | event precision (interval), events per day |
|---|---|---|---|---|---|---|
| everywhere | day | 1980 | 36.0% (33.9% to 38.2%) | 33.7% | 1.038 (0.825 to 1.275) | 1.6% (1.4% to 1.8%), 3004 |
| everywhere | week | 1980 | 29.3% (27.7% to 31.1%) | 24.5% | 0.189 (0.143 to 0.248) | 6.0% (5.3% to 6.9%), 645 |
| everywhere | month | 1980 | 19.6% (17.8% to 21.3%) | 16.5% | 0.045 (0.036 to 0.056) | 14.2% (12.9% to 15.7%), 178 |
| X, frozen thresholds | day | 777 (39.2% / 39.8%) | 40.9% (37.6% to 44.4%) | 41.7% | 1.038 (0.825 to 1.275) | 1.6% (1.4% to 1.8%), 3004 |
| X, frozen thresholds | week | 777 (39.2% / 39.8%) | 34.4% (32.0% to 36.9%) | 29.0% | 0.189 (0.143 to 0.248) | 6.0% (5.3% to 6.9%), 645 |
| X, frozen thresholds | month | 777 (39.2% / 39.8%) | 24.2% (21.8% to 26.4%) | 21.2% | 0.045 (0.036 to 0.056) | 14.2% (12.9% to 15.7%), 178 |
| X, thresholds re-set inside on discovery | day | 777 (39.2% / 39.8%) | 44.5% (40.3% to 48.5%) | 42.2% | 0.765 (0.597 to 0.952) | 2.3% (2.0% to 2.5%), 2266 |
| X, thresholds re-set inside on discovery | week | 777 (39.2% / 39.8%) | 36.2% (33.0% to 39.6%) | 29.8% | 0.246 (0.186 to 0.322) | 5.0% (4.4% to 5.8%), 823 |
| X, thresholds re-set inside on discovery | month | 777 (39.2% / 39.8%) | 25.1% (23.1% to 26.9%) | 21.5% | 0.053 (0.041 to 0.067) | 13.1% (11.8% to 14.6%), 206 |
| outside X, frozen thresholds (any alarm) | day | 1203 (60.8% / 60.2%) | 32.8% (29.6% to 35.8%) | 28.9% | 1.038 | 1.6%, 3004 |
| outside X, frozen thresholds (any alarm) | week | 1203 (60.8% / 60.2%) | 26.1% (24.3% to 28.1%) | 21.8% | 0.189 | 6.0%, 645 |
| outside X, frozen thresholds (any alarm) | month | 1203 (60.8% / 60.2%) | 16.6% (14.8% to 18.4%) | 13.7% | 0.045 | 14.2%, 178 |
| outside X, its own confirmation curve read at exactly 1 per day / week / month (description) | | | 33.3% / 24.5% / 14.5% | | | |
| outside X, read at the rates obtained inside with the re-set thresholds (day / week / month; description) | | | 33.5% / 28.0% / 17.8% | | | |
| X + a neighbour also over the weekly threshold | week | | 28.1% (25.3% to 30.5%) | 23.6% | 0.120 | 10.3% (8.6% to 12.2%), 286 |
| X + a neighbour also over the weekly threshold | month | | 22.7% (20.3% to 25.2%) | 20.2% | 0.041 | 15.4% (13.7% to 17.4%), 154 |
| X, highest-precision setting of discovery (score >= 4.05, plain; discovery precision 48.9% on 47 events) | | | 3.3% (2.6% to 4.1%) of all collisions | | | 39.1% (32.0% to 45.9%), 11.1 (156 events) |
| X2, frozen thresholds | day | 372 (18.8% / 19.4%) | 51.1% (44.7% to 57.1%) | 45.0% | 1.618 (1.277 to 2.040) | 1.5% (1.3% to 1.7%), 1730 |
| X2, frozen thresholds | week | 372 (18.8% / 19.4%) | 37.4% (32.1% to 42.8%) | 33.3% | 0.271 (0.201 to 0.379) | 5.3% (4.4% to 6.6%), 351 |
| X2, frozen thresholds | month | 372 (18.8% / 19.4%) | 27.2% (21.6% to 32.6%) | 21.7% | 0.070 (0.056 to 0.088) | 12.7% (11.0% to 15.0%), 101 |
| X2, thresholds re-set inside on discovery | day | 372 (18.8% / 19.4%) | 48.7% (42.8% to 54.9%) | 46.7% | 0.954 (0.733 to 1.253) | 2.3% (2.0% to 2.6%), 1096 |
| X2, thresholds re-set inside on discovery | week | 372 (18.8% / 19.4%) | 37.1% (31.6% to 42.6%) | 32.9% | 0.248 (0.183 to 0.347) | 5.7% (4.6% to 7.0%), 322 |
| X2, thresholds re-set inside on discovery | month | 372 (18.8% / 19.4%) | 24.2% (19.1% to 29.4%) | 20.4% | 0.060 (0.049 to 0.075) | 13.3% (11.8% to 15.6%), 89 |
| outside X2, frozen thresholds (any alarm) | day | 1608 (81.2% / 80.6%) | 32.0% (29.8% to 34.3%) | 29.5% | 0.717 | 1.5%, 1634 |
| outside X2, frozen thresholds (any alarm) | week | 1608 (81.2% / 80.6%) | 27.3% (26.0% to 28.6%) | 21.7% | 0.144 | 6.0%, 382 |
| outside X2, frozen thresholds (any alarm) | month | 1608 (81.2% / 80.6%) | 17.5% (16.0% to 19.0%) | 14.4% | 0.031 | 14.0%, 101 |
| X2 + a neighbour also over the weekly threshold | week | | 29.8% (25.9% to 34.4%) | 26.7% | 0.178 | 8.1% (6.5% to 10.3%), 176 |
| X2 + a neighbour also over the weekly threshold | month | | 24.5% (19.4% to 30.1%) | 20.0% | 0.064 | 13.5% (11.6% to 16.1%), 88 |
| X2, highest-precision setting of discovery (score >= 3.90, plain; discovery precision 41.7% on 36 events) | | | 2.0% (1.3% to 2.6%) of all collisions | | | 32.1% (23.1% to 43.0%), 8.0 (112 events) |
| Z do not trust (any alarm) | day | 309 (15.6% / 14.0%) | 19.7% (16.1% to 24.2%) | 16.7% | 0.181 | 1.3%, 379 |
| Z do not trust (any alarm) | week | 309 (15.6% / 14.0%) | 10.7% (8.0% to 14.2%) | 10.0% | 0.022 | 4.1%, 56 |
| Z do not trust (any alarm) | month | 309 (15.6% / 14.0%) | 6.8% (3.7% to 10.9%) | 5.7% | 0.004 | 11.4%, 13 |
| X3 (any alarm) | day | 326 (16.5%) | 53.1% (45.3% to 60.9%) | 51.9% | | rest of the collisions: 32.6% (29.8% to 35.3%) |
| X3 (any alarm) | week | 326 (16.5%) | 54.0% (47.4% to 61.7%) | 50.4% | | rest of the collisions: 24.5% (22.6% to 26.1%) |
| X3 (any alarm) | month | 326 (16.5%) | 39.9% (36.6% to 44.1%) | 35.3% | | rest of the collisions: 15.6% (13.6% to 17.4%) |

### Fixes, base 2026, confirmation (weekly level)

"Frozen curve at the same rate" = what the unchanged detector finds when its single threshold is moved to give the same false-alarm rate (read from its confirmation curve). A fix is worth having only if it finds more than that.

| fix (defined on discovery) | found (interval) | change, pts (interval) | false alarms per station-day (change) | frozen curve at the same rate | fix minus curve, pts | event precision, events per day | severe found |
|---|---|---|---|---|---|---|---|
| frozen detector, weekly level | 29.3% (27.7% to 31.1%) | +0.0 (+0.0 to +0.0) | 0.189 (+0%) | 29.2% | +0.2 | 6.0%, 645 | 41.1% |
| drop the worst 5% stations | 26.2% (24.4% to 28.0%) | -3.2 (-4.2 to -2.3) | 0.155 (-18%) | 28.0% | -1.8 | 6.2%, 560 | 37.2% |
| worst 5% stations at the monthly threshold | 28.6% (26.7% to 30.5%) | -0.8 (-1.4 to -0.1) | 0.163 (-14%) | 28.3% | +0.3 | 6.6%, 575 | 40.7% |
| gate: no alarm in a recurring bottleneck hour | 22.9% (21.5% to 24.5%) | -6.4 (-7.6 to -5.2) | 0.141 (-26%) | 27.4% | -4.5 | 5.9%, 509 | 32.3% |
| gate: no alarm when already congested before | 20.1% (18.2% to 21.9%) | -9.3 (-10.7 to -7.5) | 0.126 (-33%) | 26.7% | -6.7 | 5.7%, 455 | 28.7% |
| gate: no alarm when congested before in a bottleneck hour | 24.8% (23.2% to 26.3%) | -4.5 (-5.7 to -3.4) | 0.155 (-18%) | 28.0% | -3.2 | 5.9%, 551 | 35.6% |
| show only alarms inside the traffic domain X2 (frozen weekly threshold) | 14.3% (12.2% to 16.5%) | -15.1 (-16.9 to -12.8) | 0.096 (-49%) | 25.0% | -10.7 | 5.3%, 351 | 20.6% |
| only inside X2, at its own weekly threshold | 14.0% (11.9% to 16.2%) | -15.4 (-17.1 to -13.3) | 0.088 (-53%) | 24.4% | -10.4 | 5.7%, 322 | 20.1% |
| two tiers: X2 at its own weekly threshold, elsewhere the monthly threshold | 23.2% (21.3% to 25.1%) | -6.1 (-7.4 to -4.8) | 0.108 (-43%) | 25.7% | -2.5 | 7.9%, 384 | 35.0% |
| require a neighbour over the threshold within 15 min | 22.7% (21.1% to 24.5%) | -6.7 (-8.1 to -5.6) | 0.122 (-36%) | 26.5% | -3.8 | 10.0%, 299 | 32.1% |
| neighbour rule and drop the worst 5% stations | 20.2% (18.5% to 22.0%) | -9.1 (-10.5 to -8.0) | 0.101 (-46%) | 25.3% | -5.1 | 9.7%, 275 | 29.3% |
| thresholds per district (1 per station-week in each, set on discovery) | 29.2% (27.3% to 31.2%) | -0.1 (-0.9 to +0.6) | 0.231 (+22%) | 30.7% | -1.5 | 5.2%, 750 | 41.2% |

### Score as a severity rank, base 2026, confirmation: collisions in range by the highest score in their window

| score band | collisions | injured or killed | tow away | minutes slow at the nearest station in the next 90 |
|---|---|---|---|---|
| under the weekly threshold | 1351 | 29.9% | 24.4% | 16 |
| weekly to monthly | 234 | 41.9% | 37.2% | 38 |
| monthly to monthly + 1 | 164 | 54.9% | 47.6% | 46 |
| above monthly + 1 | 231 | 58.9% | 52.8% | 47 |

## Base 2024 (dispatch log): domain table in `domains.md`

- **X (rule of the plan)**: collision within 400 m of a measuring station; 2 or more measuring stations within 800 m.
- **X2 (traffic domain, amended rule; can gate alarms)**: 05:00-19:00; collision within 400 m of a measuring station; 2 or more measuring stations within 800 m.
- **X3 (which collisions; cannot gate)**: ambulance en route (1179); not sparse (occupancy >= 3% or speed < 50 mph); 05:00-19:00.
- **Z (do not trust)**: light traffic before (speed >= 50 mph, occupancy < 7%); 19:00-05:00.

### Fixes, base 2024, confirmation (weekly level)

"Frozen curve at the same rate" = what the unchanged detector finds when its single threshold is moved to give the same false-alarm rate (read from its confirmation curve). A fix is worth having only if it finds more than that.

| fix (defined on discovery) | found (interval) | change, pts (interval) | false alarms per station-day (change) | frozen curve at the same rate | fix minus curve, pts | event precision, events per day | severe found |
|---|---|---|---|---|---|---|---|
| frozen detector, weekly level | 22.5% (20.7% to 24.3%) | +0.0 (+0.0 to +0.0) | 0.112 (+0%) | 22.4% | +0.1 | 8.8%, 629 | 34.3% |
| drop the worst 5% stations | 19.8% (18.2% to 21.4%) | -2.7 (-3.2 to -2.3) | 0.081 (-27%) | 20.4% | -0.6 | 9.5%, 501 | 31.3% |
| worst 5% stations at the monthly threshold | 21.4% (19.5% to 23.2%) | -1.1 (-1.5 to -0.9) | 0.089 (-21%) | 21.0% | +0.4 | 9.8%, 524 | 33.4% |
| gate: no alarm in a recurring bottleneck hour | 15.6% (14.6% to 16.5%) | -7.0 (-8.1 to -5.8) | 0.067 (-40%) | 19.2% | -3.6 | 9.3%, 410 | 24.7% |
| gate: no alarm when already congested before | 14.9% (13.8% to 15.9%) | -7.7 (-9.1 to -6.2) | 0.063 (-44%) | 18.8% | -4.0 | 9.5%, 385 | 24.5% |
| gate: no alarm when congested before in a bottleneck hour | 17.6% (16.5% to 18.6%) | -5.0 (-6.0 to -4.0) | 0.078 (-31%) | 20.1% | -2.5 | 9.3%, 464 | 28.3% |
| show only alarms inside the traffic domain X2 (frozen weekly threshold) | 20.1% (18.0% to 22.2%) | -2.4 (-2.9 to -2.0) | 0.098 (-12%) | 21.6% | -1.5 | 8.6%, 557 | 29.7% |
| only inside X2, at its own weekly threshold | 17.8% (15.9% to 19.7%) | -4.7 (-5.3 to -4.2) | 0.065 (-42%) | 19.1% | -1.3 | 10.5%, 398 | 27.8% |
| two tiers: X2 at its own weekly threshold, elsewhere the monthly threshold | 19.1% (17.2% to 20.9%) | -3.4 (-3.8 to -3.0) | 0.069 (-38%) | 19.4% | -0.3 | 10.8%, 423 | 30.6% |
| require a neighbour over the threshold within 15 min | 19.5% (17.7% to 21.2%) | -3.0 (-3.5 to -2.6) | 0.075 (-33%) | 19.9% | -0.4 | 14.4%, 318 | 31.6% |
| neighbour rule and drop the worst 5% stations | 17.4% (15.8% to 18.9%) | -5.2 (-5.8 to -4.6) | 0.056 (-49%) | 18.3% | -0.9 | 14.5%, 280 | 29.0% |
| thresholds per district (1 per station-week in each, set on discovery) | 21.9% (19.9% to 23.8%) | -0.6 (-1.1 to -0.0) | 0.119 (+6%) | 22.8% | -0.8 | 8.7%, 618 | 33.9% |

### Score as a severity rank, base 2024, confirmation: collisions in range by the highest score in their window

| score band | collisions | ambulance en route | median logged duration, min | open 60 min or more | minutes slow 30-120 min after, per station | minutes slow at the nearest station in the next 90 |
|---|---|---|---|---|---|---|
| under the weekly threshold | 7388 | 15.6% | 28 | 21.6% | 6 | 7 |
| weekly to monthly | 439 | 16.9% | 30 | 21.2% | 22 | 28 |
| monthly to monthly + 1 | 799 | 23.4% | 34 | 24.3% | 22 | 28 |
| above monthly + 1 | 1148 | 32.5% | 42 | 31.6% | 29 | 29 |

## The honest sentences for the product

- 2026 model, by position (39% of collisions): "**Within 400 m of a working sensor, with two or more sensors
  in range, it finds 45% of recorded collisions at 0.8 false alarms per station per day, 36% at 0.25 and 25% at
  0.05; elsewhere 34%, 28% and 18% at the same rates.**"
- 2026 model, by traffic (19% of collisions): "**On roads of 4 or more lanes, with traffic flowing at 50 mph or
  more and two sensors in range, it finds about half of the recorded collisions (49%, interval 43-55) at 1 false
  alarm per station per day and 37% at 1 per 4 days; elsewhere 32% (at 0.7 per day) and 27% (at 1 per week). In
  light traffic on roads of up to 3 lanes it finds 1 in 5 at the daily level and 1 in 9 at the weekly level: do
  not rely on it there.**"
- Precision: "**An alarm is a slowdown, not a confirmed crash: 1 in 17 weekly-level events matches a recorded
  collision, 1 in 7 at the monthly level, and at most about 4 in 10 of the few strongest ones.**"

## Refuted, undecided, and things that did not work

- **Refuted**: H12 as predicted (holidays have x0.34 the false alarms, not more); H16 as predicted (score against
  logged duration, rank correlation 0.06; it does rank the later queue and the severity mix).
- **Undecided after correction**: H4 lanes (+8.4 pts, raw p 0.026, Holm 0.13; the 2024 width proxy gives +7.3
  pts as a secondary read); H6 rain on false alarms (x0.90 in 2024, x2.8 with a wide interval in 2026); H8 the
  notification time is not a better clock (-0.7 pts, interval -1.4 to +0.1; it is a median 4 minutes later than
  the recorded time and the spread of alarm delays is the same, interquartile range 15 min for both); H11
  planned works (x1.72, raw p 0.012, Holm 0.07; live day with the closure list: x1.0 on 9 to 38 alarms); H17
  the side of the sensor (+0.4 pts; what matters is having sensors on both sides, +13 pts); H22 spillback
  (+3.5 pts in 2026, Holm 0.28; +3.4 pts in 2024 as a secondary read).
- **Smaller than predicted**: H1 (dense flowing against all other states +8.2 pts, not +10, because already
  congested traffic is found as often: the secondary prediction "dense above congested" fails in 2024, -6.5
  pts); H9 (worst 5% of stations: 18% of the next period's false alarms in 2026, not 25%); H13 (x1.65, not x2);
  H15 (x1.46, not x1.5); H18 (57% of misses invisible, not 60%).
- **No fix beats the threshold.** Per-district thresholds, the bottleneck-hour gate, the congested-state gate,
  showing only the strong domain, dropping the worst stations and requiring a neighbour all find fewer
  collisions than the unchanged detector does when its threshold is moved to the same false-alarm rate (2026:
  -1.5 to -10.7 pts). The only neutral one is to put the worst 5% of stations on the monthly threshold: 14%
  (2026) to 21% (2024) fewer false alarms for -0.8 to -1.1 pts, as good as the threshold move (+0.3 / +0.4
  pts). The neighbour rule raises event precision (6.0% to 10.0% in 2026, 8.8% to 14.4% in 2024). In 2026 the
  plain score reaches the same precision at the same number of events (10.1% at 318 events a day, finding 24.4%
  against 22.7% with the rule); in 2024 the rule is somewhat better than the plain score (14.4% at 318 events a
  day finding 19.5%, against 14.5% at 269 a day finding 16.6%).
- **The strong traffic domain does not raise precision**: inside it the events match a collision as rarely as
  outside (5-6% weekly, 13% monthly in 2026).

## Limits

- The confirmation periods were opened before; the 2026 one has 14 days (coarse intervals, Student t with 13
  degrees of freedom), and the 2026 discovery has 9 days with the Thanksgiving break, which is why thresholds
  re-set on it give more false alarms in December than their nominal level (0.25 instead of 0.14 per day).
- The domain rule of the plan picked a domain that cannot gate alarms; the traffic domain X2 and the description
  X3 come from rules added during discovery, before confirmation was read (plan, section 7).
- "Found by alarms of the domain" for X2 counts only alarms raised inside the domain; "outside" counts any
  alarm. Thresholds differ between bases and so do the windows (2024: 15 min before to 30 after).
- Base 2026 misses 20-25% of crashes in its reports, so its precision is a lower bound; base 2024 has no lane
  field: lane blocking was proxied by a SIG alert or traffic break near the collision (77 collisions, no claim).
- Severity, tow away and collision type are known only afterwards; they describe what is found, they cannot
  gate alarms. Traffic state uses fixed cut points (50 mph; occupancy 3% and 7%) chosen before looking.
- H14 compares with the same place and clock in other weeks; part of the excess is congestion itself, which is
  still what a warning needs. In 2026 the same read is x1.22 (0.86 to 2.0), not established on 14 days.
- H18 in 2026 uses the speed sign only; in 2024 the base's own rule (speed, occupancy or flow).
- Rain comes from a reanalysis on a 0.5 degree grid, not from road sensors.
- After the confirmation run, one reading routine was corrected (interpolation of the unchanged detector's
  curve at a given false-alarm rate, used for the "same rate" columns); it reads saved curves only. No table of
  a hypothesis, no domain and no threshold was changed after confirmation was read.
- This analysis did not reproduce any setting with a precision near 85%: with the strict rule used here (a
  recorded freeway collision within 800 m, alarm from 5 min before to 30 min after), the highest event precision
  on 1-14 Dec 2026 is 45% (38-53).

## Three sentences for the public README

> Tested on December days set aside beforehand, the detector finds about a third of recorded freeway collisions
> at one false alarm per station per day; it finds about half on wide roads with flowing traffic and two sensors
> nearby, and of the collisions severe enough for a tow truck on such roads, but only one in five to one in
> seven in light traffic on smaller roads or at night. Most of what it misses never changes the traffic at the sensor (57 to
> 67% of misses), and most of what it flags is a slowdown without a recorded crash: one alarm event in 17
> matches a recorded collision at the weekly level, and at most about 4 in 10 among the few strongest. An alarm
> is still a useful warning: in the hour after one, collisions upstream are about 1.6 times as frequent as at
> the same place and time in other weeks, and a higher score means a longer queue and more often an injury.

## Commands

```
python a0_attr.py && python a1_extract.py val && python a1_extract.py test     # base 2026 tables
python b1_extract.py val && python b1_extract.py test                          # base 2024 tables
python w0_weather.py                                                           # rain (sources.md)
python h_all.py disc && python d1_domain.py A disc && python d1_domain.py B disc   # discovery, freeze
python h_all.py conf && python d1_domain.py A conf && python d1_domain.py B conf   # confirmation, once
python l1_live.py && python r1_report.py                                       # tables.md, results.md, figure.png
```
