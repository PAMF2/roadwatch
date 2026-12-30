# Gap between crash time and police notification time, Chicago open crash data (sample of 2025).
import pandas as pd, numpy as np
d = pd.read_csv('raw/chicago_sample.csv', parse_dates=['crash_date', 'date_police_notified'])
g = (d['date_police_notified'] - d['crash_date']).dt.total_seconds() / 60
print('rows', len(d))
print('crash minute on multiple of 5:', round((d['crash_date'].dt.minute % 5 == 0).mean(), 3), '(0.2 expected if not rounded)')
print('crash minute == 0 or 30:', round(d['crash_date'].dt.minute.isin([0, 30]).mean(), 3), '(0.033 expected)')
print('notify minute on multiple of 5:', round((d['date_police_notified'].dt.minute % 5 == 0).mean(), 3))
for name, m in [('all', g.notna()), ('divided roads / expressway types', d['trafficway_type'].astype(str).str.contains('DIVIDED - W/MEDIAN BARRIER|RAMP', regex=True))]:
    x = g[m]
    print(name, 'n', len(x), 'gap minutes quantiles 10/25/50/75/90:', np.round(x.quantile([.1, .25, .5, .75, .9]).values, 1), 'share within 0-10 min', round(((x >= 0) & (x <= 10)).mean(), 3), 'over 60 min', round((x > 60).mean(), 3), 'negative', round((x < 0).mean(), 3))
