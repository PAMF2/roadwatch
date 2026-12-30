# CCRS 2026: gap between recorded crash time and police notification time (where both exist).
import pandas as pd, numpy as np
c = pd.read_csv('../../local/pems_arch/crashes_2026.csv', low_memory=False)
c.columns = [x.strip() for x in c.columns]
print('sample values:', c[['Crash Date Time', 'NotificationDate', 'NotificationTimeDescription']].dropna().head(3).values.tolist())
m = c['NotificationDate'].notna()
t = pd.to_datetime(c.loc[m, 'Crash Date Time'], errors='coerce')
n = pd.to_datetime(c.loc[m, 'NotificationDate'], errors='coerce')
g = (n - t).dt.total_seconds() / 60
print('rows with notification time', int(m.sum()), 'of', len(c))
print('notification time has a non-midnight clock time:', round(((n.dt.hour != 0) | (n.dt.minute != 0)).mean(), 3))
ok = g.notna() & ((n.dt.hour != 0) | (n.dt.minute != 0))
g = g[ok]
print('usable gaps', len(g))
print('gap minutes quantiles 5/10/25/50/75/90/95:', np.round(g.quantile([.05, .1, .25, .5, .75, .9, .95]).values, 1))
print('share negative (notified before recorded crash time):', round((g < 0).mean(), 3))
print('share 0 to 5 min:', round(((g >= 0) & (g <= 5)).mean(), 3), '| 0 to 15:', round(((g >= 0) & (g <= 15)).mean(), 3), '| over 30:', round((g > 30).mean(), 3), '| exactly 0:', round((g == 0).mean(), 3))
hw = [x for x in c.columns if 'highway' in x.lower() or 'freeway' in x.lower() or 'route' in x.lower()]
print('highway-like columns:', hw)
for x in hw:
    v = c.loc[g.index, x]
    if v.nunique() <= 6:
        for k in v.dropna().unique():
            s = g[v == k]
            if len(s) > 500:
                print(' ', x, '=', k, 'n', len(s), 'median gap', round(s.median(), 1), 'q25', round(s.quantile(.25), 1), 'q75', round(s.quantile(.75), 1), 'share 0-15 min', round(((s >= 0) & (s <= 15)).mean(), 3))
