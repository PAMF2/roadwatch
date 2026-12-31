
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
