# Camera confirmation test: results (2026-12-30)

Protocol: `plan.md`, written before any still was judged. Judgments: `judgments.jsonl`, sha256 `6103516456…30090`
(`judgments.sha256`), saved and hashed before `key.json` was opened. All tables: `results_tables.md`, `results.json`.
Demo: `demo.html`.

## Answer

- **90% precision is not reached.** Not by a point estimate on any rule that keeps more than one alarm, and not by an interval.
- The camera check, as tested (four stills, 320x260, nearest camera within 2 km), does **not** separate alarms with a
  logged collision from alarms without one. No gain over the alarm alone is shown.
- One narrow thing held: when the camera showed the incident scene itself, there was a logged collision every time
  (4 of 4 in the whole test, interval 51 to 100%; 1 of them an alarm), and that call was never made on a case without
  a logged collision (0 of 200, interval 0 to 2%). It fires rarely: on 1 of the 27 alarms that had a logged collision,
  and on 4 of all 67 collision cases (6%, 2 to 14%). Three of the four are from the non-alarm group, where a collision
  was known to be within 500 m, so this is a lead, not a measured precision for alarms.

## The set

- Alarms of today 09:35 to 13:05 Pacific, four alarm files pooled: 6416 alarm rows, 936 events.
- 214 events have a monitored camera on the same route within 2 km; 187 have all four stills (110 cameras). No widening was needed.
- All 187 are in daylight. Much of the state had rain: many stills have drops or mist on the lens.
  (`plan.md` said "mild weather"; that was written before any still was seen and is wrong.)
- Labels from the patrol log at the time the key was opened (log read up to 13:26): 27 collision, 19 other incident, 141 nothing.
  25 events were less than 60 minutes old then; the table without them is below.
- Separate group, not chosen by a sensor: 40 collisions logged within 500 m of a camera and 40 calm twins of the same
  cameras (20 day and 20 night each).

## Precision, group A (187 alarm events, daylight)

| rule | alarms kept | precision against collision | precision against any incident |
|---|---|---|---|
| alarm alone | 187 | 27 of 187 = 14% (10 to 20%) | 46 of 187 = 25% (19 to 31%) |
| alarm AND camera says incident visible | 1 | 1 of 1 (21 to 100%) | 1 of 1 (21 to 100%) |
| alarm AND camera says incident or congestion | 33 | 6 of 33 = 18% (9 to 34%) | 10 of 33 = 30% (17 to 47%) |

Intervals are Wilson 95%.

- The second rule keeps 6 of the 27 collisions (22%) and 10 of the 46 incidents (22%). It throws away 78% of the real ones
  for no shown gain in precision.
- Where the collisions went: of the 27 alarms with a logged collision the camera said normal 20 times, congestion 5,
  incident 1, cannot tell 1. Of the 141 with nothing logged it said congestion 23 times.
- Settled events only (162): alarm alone 24 of 162 = 15%; incident or congestion 4 of 27 = 15% (6 to 32%) for collision,
  7 of 27 = 26% for any incident; incident visible kept none.
- Stricter alarms only (month level or stricter, 22 events): alarm alone 8 of 22 = 36%; incident or congestion
  3 of 8 = 38% (14 to 69%). Same picture, 8 cases.
- Label without the route test (any logged incident within 3 km): alarm alone 39 of 187 = 21% collision, 36% any;
  incident or congestion 7 of 33 = 21%, 14 of 33 = 42%. Same picture.
- A rule I tried after opening the key (incident, or congestion that is new against the reference; not in the plan):
  4 of 20 = 20%. No better. It is not a result.

## Share the camera cannot judge

- Day, alarms: 5 of 187 = 3% (1 to 6%). All five are two cameras that do not show the road (one points at trees, one at a bush).
  Another 49 alarm cases were judged on a poor picture (rain on the lens, mist, far view).
- Night (group B only, 40 cases): 14 of 40 = 35% (22 to 51%): dark, glare, lit drops on the lens.
  No alarm happened at night, so there is no night precision at all.

## Group B (not alarms)

| | n | incident visible | incident or congestion | cannot tell |
|---|---|---|---|---|
| day, logged collision within 500 m | 20 | 1 | 5 = 25% (11 to 47%) | 0 |
| day, calm twin | 20 | 0 | 2 = 10% (3 to 30%) | 0 |
| night, logged collision within 500 m | 20 | 2 | 3 = 15% (5 to 36%) | 7 |
| night, calm twin | 20 | 0 | 3 = 15% (5 to 36%) | 7 |

Even with a collision logged within 500 m of the camera, the stills looked normal in 15 of 20 cases by day.
By night the camera calls are the same for collisions and twins.

## Consistency

30 cases appeared twice. Same final call 30 of 30, same answer on all eight questions 30 of 30 (kappa 1.0).
This overstates it: the two copies were judged in the same session and I recognised several of them as pictures
I had already seen. It shows the answers are not random; it does not measure independent agreement.

## What limits this

- One morning of one day, 3.5 hours, rain. 27 collisions. A different day could differ.
- The patrol log is the label. A queue nobody called in counts as "nothing". 23 "nothing" alarms showed real congestion
  on camera: some of those alarms may be right and unlogged. This test cannot tell.
- The logged place can be 3 km from the station and the camera 2 km: the camera was 0.06 to 3.6 km from the logged
  incident (median 1.6 km). A still mostly shows the queue or nothing, not the scene.
- The stills carry a printed time. In group B the calm twins are 15 minutes apart and the collision stills 6, so I
  could have told the two apart. I did not use it, but the blinding of group B is weaker than planned.
- 5 of the 40 calm twins (all dusk on 29 December) fall before the log's first reading, so "calm" is not checked for
  them; 3 of those 5 were called congestion (evening traffic).
- One judge, one pass, no second reader.
- The camera sometimes turned during an incident (operators pointing it at the scene). That happened in 3 of the 4
  "incident visible" calls. It is a signal by itself, not tested here.
