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
