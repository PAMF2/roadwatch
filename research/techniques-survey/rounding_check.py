# Minute rounding in police crash times (CCRS 2026) versus dispatch log times (XTraffic CHP incidents 2024).
import pandas as pd
c = pd.read_csv('../../local/pems_arch/crashes_2026.csv', low_memory=False)
c.columns = [x.strip() for x in c.columns]
tcol = [x for x in c.columns if 'time' in x.lower() or 'date' in x.lower()]
print('CCRS 2026 rows', len(c), 'time-like columns', tcol)
for x in tcol:
    s = pd.to_datetime(c[x], errors='coerce')
    if s.notna().mean() > 0.5 and (s.dt.minute != 0).mean() > 0.05:
        print(' ', x, 'valid', round(s.notna().mean(), 3), '| minute multiple of 5:', round((s.dt.minute % 5 == 0).mean(), 3),
              '| minute 0 or 30:', round(s.dt.minute.isin([0, 30]).mean(), 3), '(0.2 and 0.033 expected if not rounded)')
d = pd.read_csv('raw/xt_incidents_y2024.csv', sep='\t', low_memory=False)
s = pd.to_datetime(d['dt'], format='%m/%d/%Y %H:%M:%S', errors='coerce')
col = d['DESCRIPTION'].str.contains('Collision', case=False, na=False)
print('CHP log 2024 rows', len(d), 'collisions', int(col.sum()))
print('  collisions: minute multiple of 5:', round((s[col].dt.minute % 5 == 0).mean(), 3), '| minute 0 or 30:', round(s[col].dt.minute.isin([0, 30]).mean(), 3))
print('  collision duration minutes quantiles 10/50/90:', d.loc[col, 'duration'].quantile([.1, .5, .9]).values)
