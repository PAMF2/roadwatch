# High-precision level: validation search (22-25 and 30 Nov 2026, nine districts)

Model `noD`. 5508 settings tried (threshold x k x rules). A setting qualifies for a target if its strict precision on these five days is at least the target with at least 15 events; the one with the most true events is frozen. These numbers are optimistic (chosen on the same days).

| target precision | frozen setting (threshold, k, rules) | events | true (strict) | precision strict | precision wide | best score-only setting: events, true, precision |
|---|---|---|---|---|---|---|
| 90% | **not reached on validation** | | | | | none qualifies |
| 80% | **not reached on validation** | | | | | none qualifies |
| 70% | **not reached on validation** | | | | | none qualifies |
| 50% | score >= 3.782, k=1, rules: v=0.6, s=0.05 | 32 | 16 | 50% | 72% | none qualifies |

Score only, one step, by threshold (events, true events, strict precision, wide precision):

| threshold | events | true | strict | wide |
|---|---|---|---|---|
| 1.644 | 684 | 114 | 17% | 37% |
| 2.096 | 422 | 85 | 20% | 41% |
| 2.535 | 276 | 68 | 25% | 42% |
| 2.948 | 187 | 58 | 31% | 50% |
| 3.339 | 118 | 40 | 34% | 53% |
| 3.631 | 71 | 28 | 39% | 55% |
| 3.838 | 47 | 20 | 43% | 57% |
| 4.072 | 33 | 14 | 42% | 58% |
| 4.304 | 24 | 11 | 46% | 58% |
| 4.475 | 17 | 7 | 41% | 59% |
| 4.605 | 8 | 3 | 38% | 38% |
| 4.784 | 4 | 2 | 50% | 50% |
