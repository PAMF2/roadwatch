# Plan: do the travel times on message signs rank the delay of a logged collision?

Written 2027-01-01, 12:55 Pacific (20:55 UTC), **before any score of sign minutes against delay was computed**,
and before the product had stored one row. Known at this time, and nothing else:

- the numbers of the source hunt of the same day, a holiday (`RESULTS.md`, section 20): 68 signs, 170
  sign-destination series in 60 readings over 118 minutes; 72 to 107 of 681 collisions with no working sensor on
  the stretch of such a sign; 33 collisions with sign minutes before and after, of which 4 rose by 2 minutes or
  more (12%) against 10.8% of 1,001 moments with no collision. That comparison looked at the sign minutes around
  collisions, not at the delay that followed, and showed no effect;
- that the parser reads the messages of that day, and that the product's tests pass.

Anything changed later is listed in the last section with the time and the reason. No script of this study
exists yet: the scoring script is written after this file and may not change a rule of it.

**Question.** Ten minutes after a collision is logged, does the rise of the minutes on a sign before it rank the
delay of the next three hours, where loops measure that delay? If it does, the same number could order the
collisions with no working sensor, where nothing else does. If it does not, the product keeps showing the
minutes as a plain reading, or drops them.

## 1. Data

| name | what |
|---|---|
| rows | `data/triage.jsonl` of the product: one row per fused collision, written at the first cycle at or after log + 10 minutes. From the commit that adds this plan, each row holds `sign_times`: every sign-destination series whose stretch holds the collision, with `minutes` (at log + 10), `minutes_at_log`, `lowest` (the lowest the series showed in the last 14 days), `lowest_days`, `miles_before`, `stretch_miles`; in the order of the third change at the end |
| stretch | fixed in `fuse.match_sign_times` and `fuse.stretch_end`: same route, the direction the log names, the sign upstream, the collision before the end of the stretch: the junction with the road the destination names where stations of that road stand within 2.5 km (`end_by` "junction"), else `lowest` minutes x 65 mph past the sign along the sign's own route ("minutes"). See the first change at the end. Not changed for the test |
| changes | `data/sign_times/<day>.jsonl`: every change of every series (kept 60 days) |
| outcome arrays | the product's day arrays of speed, flow and % observed and its usual profiles (kept 60 days) |

Nothing is tuned on these rows: the stretch rule, the 65 mph and the 14 days were fixed before the first row.

## 2. Collisions that enter

A row enters when all of these hold:

1. logged on a **weekday that is not a public holiday** (Monday to Friday; out: 1 January, 18 January and
   15 February 2027), on a day on which the product wrote rows in at least 20 of the 24 hours;
2. `same_collision_as` is null (log entries of one collision count once, the product's rule);
3. `direction_inferred` is false;
4. it **has the sensors** at log + 10: `delay_vh` is not null (`triage.py`: measuring stations cover half of the
   5.5-mile stretch and one is at the scene);
5. the first entry of `sign_times` has `minutes` and `lowest` not null and `lowest_days` of 5 or more (a free-flow
   value that has seen fewer days may be a congested one). That first entry is **the** series of the collision;
   the others are not used.

Counted and reported for each condition: how many rows it removes, per district.

## 3. The number that is tested

**R = `minutes` - `lowest`** of that series at log + 10: the minutes above free flow. It is called the rise.

The change between the logged minute and log + 10 (`minutes` - `minutes_at_log`) is **not** the tested number: a
series changed about once an hour on 1 January, so in ten minutes it is zero for nearly every collision. It is
reported as description.

Described beside it, never a replacement if R fails: R divided by `lowest`; R minus the median of the same
series at the same clock (within 15 minutes) on the earlier weekdays in the changes file, where at least three
exist; the largest R over all entries of `sign_times`.

## 4. Outcome

**F = the delay of the 170 minutes after log + 10**, as the product measures delay (`triage.delay`): vehicle-hours
lost against the usual speed of each station and time of week, from 0.5 mile downstream to 5 miles upstream of
the collision, steps `i0 + 2 .. i0 + 35` (`i0` holds the logged minute), the equal share where stretches of
several collisions overlap, summed over the steps that have the sensors. A collision with fewer than 18 such
steps is left out and counted. The usual speed takes recurring congestion out of F; it is not taken out of R,
which is measured against free flow, so a sign that is slow every weekday at that hour gets a high R and no F.
That is part of what is tested.

## 5. Measures

Each with a 95% interval from 2,000 resamples of calendar days, the whole statistic redone.

1. **Headline: the share of all F held by the fifth of the collisions with the largest R** (ties in random
   order, fixed seed). No skill gives 20%.
2. The same share for the **loop delay at log + 10** (`delay_vh`, the order the product uses today) on the same
   collisions, for hindsight (F itself), and the paired difference R - loops.
3. Rank correlation (Spearman) of R and F.
4. The shares of 1 for the top tenth and the top third; split by district; split by `miles_before` under and
   over half of `stretch_miles` (a collision near the sign moves the whole stretch, one near the end little);
   split by `end_by` (added with the first change at the end).
5. Placebo: for each collision, the same series and the same clock on the other weekdays of the span with no
   logged collision on its stretch in the two hours before: R there, against R at the collision. Says how much
   of R is the hour of the day.
6. Agreement of the two instruments where both exist, with no collision involved: for series with measuring
   stations on at least 70% of the stretch, the loop travel time over the stretch minus its free-flow value
   against the sign's R, at every change of the series. Reported: rank correlation, and the share of sign rises
   of 3 minutes or more that the loops also show as 2 minutes or more.

## 6. What counts as a result (fixed now)

- **R ranks delay** when the headline share is at least **35%** and its interval lies above 20%, and the rank
  correlation has an interval above zero.
- **Worth using as an order where no loop measures** when R ranks delay and, in addition, keeps at least half
  of what the loops gain on the same collisions: (share of R - 20) >= 0.5 x (share of the loops - 20). Then the
  product may order the collisions with no working sensor by R, saying that the order was measured only where
  loops exist and that the transfer to where they do not is assumed.
- **Null** in every other case: the page keeps the plain reading with its "not tested" changed to "tested, no
  ranking value", or loses it. Reported whichever way it falls.
- A result counts only with measure 6 beside it: if the signs and the loops do not agree in time (rank
  correlation under 0.5), a passing headline is reported as unexplained and is not used.

## 7. Days needed and when it stops

- **10 weekdays** of section 2, counted from the first full day after the commit is running.
- Enough to test: at least **150** collisions that enter, and at least **15** of them with R of 3 minutes or
  more. With fewer after 10 weekdays the collection goes on to **20 weekdays**, and the test is then run once
  whatever the counts are, and called underpowered if they are still below these.
- Before that moment the rows are counted (section 2) and nothing else: no F is computed, no share, no
  correlation. The test is run **once**. A rerun after a bug fix is listed in the last section with the numbers
  of both runs.

## 8. What the test cannot say

- Nothing about collisions with no working sensor directly: they have no F. District 4 has had no measuring
  loop since 30 December 2026 10:25 Pacific; while that lasts, the test rests on districts 3 and 8 (27 of the
  68 signs of 1 January) and says nothing measured about the Bay Area, where most of the signs are.
- Nothing about the stretch rule: a destination reached over another road gives a stretch that is wrong past
  the junction, and the test takes the rule as it is.
- A sign shows travel times only while its operators do not use it for something else, and they use it for
  something else at a large incident: the collisions that enter may be the lighter ones.

## Changes after the plan

1. **2027-01-01 13:10 Pacific, before the first stored row and before any delay was looked at.** The first dry
   run on a copy of the product's data (5 readings of the feed, 12:55 to 13:04: 65 signs, 164 series) listed which
   collisions of the last 24 hours fell on a stretch. Two of the first rows shown were plainly wrong: a collision
   on SR-91 west at SR-241 matched "CA-60via15 16 MIN" of a sign 13 miles before it (the stretch leaves SR-91 at
   I-15, 4 miles after the sign), and collisions on I-10 west in Los Angeles County matched a sign 32 miles
   before them in San Bernardino. The stretch rule was changed for that reason, on the geometry alone: when the
   destination (or the road of a "VIA ... TO" line, or of "...via15") is a route number other than the sign's
   own and stations of that route stand within 2.5 km of the sign's road, between the sign and 1.5 times the
   minutes-at-65-mph distance, the stretch ends where the two roads come closest; a "VIA" series with no such
   point has no stretch. 23 of the 164 series end at a junction, 133 by the minutes, 8 stand on roads without stations.
   Named places that lie on another road are still placed by the minutes (the I-10 case remains: "Devore"), so
   section 8 holds. The rows store `end_by`, and measure 4 gained the split by it. Counts after the change, last
   24 hours: 131 of 688 collisions with no working sensor on a stretch (district 4: 50 of 108; district 8: 79 of
   217; district 7: 2 of 304) and 96 of 765 of the others (district 8: 60, district 7: 15, district 3: 13).
   No sign minutes were compared with any delay.
2. **The same hour.** District 8 has had no measuring loop since 1 January 01:40 Pacific, and only scattered
   steps since 31 December 18:15 (its files still come, with 0% observed), like district 4 since 30 December
   10:25. While both last, only district 3 (13 signs) has signs and loops together, and the 60 district-8
   collisions "with sensors" above are from before that. The counts of section 7 will then not be reached in 10
   weekdays; the plan is not changed for it.
3. **2027-01-01 13:45 Pacific, after an independent review of the first version of the code, still before the
   first stored row and before any delay was compared with any sign minute.** The review judged the geography of
   the matches by hand (a small sample). Collisions with no working sensor, 24 hours: 15 of 134 on the wrong
   road (11.2%), 0 of 28 where the stretch ends at a junction, 15 of 106 where it was placed by the minutes. All
   matches, 24 hours: 38 of 231 (16.5%), 0 of 61 and 38 of 170. Its re-review of the display rule below: 0 wrong
   of 72 shown over 24 hours (upper 95% bound 5.1%). What changed, and what it means here:
   - The field `usual` is named `lowest` (and `usual_days` `lowest_days`) in the rows and in this file: it is the
     lowest of 14 days, not a usual value. R is unchanged: `minutes` - `lowest`.
   - The rows keep every match and gain `shown` (the stretch ends at a junction, or the sign stands at most 5
     miles before the collision and `lowest_days` is 5 or more) and `line` (the place of the destination on the
     sign). The order of `sign_times` is now: those with `shown` first, then the nearest sign, on one sign the
     junction before the minutes, then the smallest `line`. Before, on one sign, the nearest end came first, which
     took the third line of the three-line signs of district 4, often a place on another road.
   - **The series of a collision** (section 2, condition 5) is the first entry under that order, as written. So
     the headline is computed on all collisions that enter, whatever `shown` says, and measure 4 gains the split
     by `shown`: if the headline passes only among the shown ones, that is reported as description and is not a
     pass.
   - Signs are told apart by district, index, route, direction and name: every sign of district 12 carries the
     index "1". No travel-time series of district 12 was seen, so no row was affected.
   - Travel runs to smaller postmiles for N and E on I-580, I-780 and SR-71 (read from the station table); the
     product had assumed the opposite everywhere. On those routes this moves what lies upstream of a collision,
     so both the matches and F (the product's delay) changed there.
