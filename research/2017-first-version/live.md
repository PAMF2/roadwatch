# What a live version would need

Checked on 2026-12-30 between 16:05 and 16:35 UTC, without logging in anywhere. Each check was one request that
read the headers and at most the first 1.5 kB of the answer (two small pages were read whole: the PeMS landing
page and one directory listing). **Nothing was collected.** "Observed" = seen in the answer today; everything
else is marked as assumed.

## 1. Live speed feeds: what answered today

| # | feed | URL tried | HTTP answer | what was seen | update interval |
|---|---|---|---|---|---|
| 1 | **Caltrans PeMS, 5-minute station aggregates, District 4 (Bay Area)** | `https://pems.dot.ca.gov/feeds/D4/Data/5min/5minagg_latest.txt` | **206 (partial content, no login)** | plain text, 148,995 bytes; first line `12/30/2026 08:10:00`; then one line per station; station ids 400001, 400017, 400030 … are the same ids as the PEMS-BAY sensors | **5 minutes** (observed: `Last-Modified` 16:23:36 UTC = 08:23 local for the interval that starts 08:10, so a value is public about 13 minutes after its interval starts, 8 minutes after it ends) |
| 2 | PeMS, recent files, District 4 | `https://pems.dot.ca.gov/feeds/D4/Data/5min/` | 200 | open directory listing with 7 time-stamped files (07:40 … 08:10) plus `5minagg_latest.txt`, each about 146 kB | one new file every 5 minutes; **only the last 35 minutes are kept** |
| 3 | PeMS, station table | `https://pems.dot.ca.gov/feeds/vds_config.xml` | 200 (headers only) | `text/xml`, 8,950,672 bytes, `Last-Modified` 30 Dec 2026 12:02 UTC | looks daily (one observation) |
| 4 | PeMS landing page | `https://pems.dot.ca.gov/` and `https://pems.dot.ca.gov/?dnode=Clearinghouse` | 200 (both give the same page) | "PeMS is being upgraded. During the upgrade, you can download 5-minute traffic data and station configuration files below." Links for districts 3, 4, 5, 6, … 12. **No login form on the page.** The 30-second raw feed is described but "download links will be added once available". The page states: time stamp = *beginning* of the 5-minute interval | – |
| 5 | Caltrans CWWP2, data root | `https://cwwp2.dot.ca.gov/data/` | **403** | directory listing forbidden | – |
| 6 | CWWP2, travel times, District 4 | `https://cwwp2.dot.ca.gov/data/d4/tt/ttStatusD04.json` (also `.xml`, `.csv`) | **500** (all three) | the documentation page `https://cwwp2.dot.ca.gov/documentation/tt/tt.htm` answers 200, the data files do not answer today | not seen |
| 7 | CWWP2, lane closures, District 4 | `https://cwwp2.dot.ca.gov/data/d4/lcs/lcsStatusD04.json` | 206 | JSON, 712 kB, record time 08:18:01 local, `Last-Modified` 16:21:57 UTC | minutes (one observation) |
| 8 | CWWP2, message signs, District 4 | `https://cwwp2.dot.ca.gov/data/d4/cms/cmsStatusD04.json` | 206 | JSON, 222 kB, record time 08:29:35 local | about a minute (one observation) |
| 9 | CWWP2, cameras, District 4 | `https://cwwp2.dot.ca.gov/data/d4/cctv/cctvStatusD04.json` | 206 | JSON, 2.5 MB, `Last-Modified` 28 Dec 2026 | list of cameras, not speeds |
| 10 | Minnesota DOT (IRIS), detector samples | `https://data.dot.state.mn.us/`, `http://data.dot.state.mn.us/iris_xml/`, `http://data.dot.state.mn.us/iris_xml/det_sample.xml.gz` | **no answer** (connection timed out after 21 s, three tries, ports 443 and 80) | nothing; cannot say from here whether it is down or blocks this network | documented as 30 seconds (**assumed**, not seen) |
| 11 | Washington State DOT, traffic flow | `https://wsdot.wa.gov/Traffic/api/TrafficFlow/TrafficFlowREST.svc/GetTrafficFlowsAsJson` | **401** | "The supplied access code was missing or invalid." → needs a registered access code; stopped | – |
| 12 | Maryland CHART, speed sensors | `https://chartexp1.sha.maryland.gov/CHARTExportClientService/getSpeedSensorMapDataJSON.do`, `https://chart.maryland.gov/DataFeeds/GetDataFeeds` | **403** (both) | Cloudflare "Attention Required" page; stopped | – |
| 13 | New York City DOT, link speeds (Socrata `i4gi-tjb9`) | `https://data.cityofnewyork.us/resource/i4gi-tjb9.json?$limit=2&$order=data_as_of DESC` | 200, no key | JSON with speed and travel time per road link (toll-tag readers, not loops). Newest record seen: `2026-12-18T10:05:17`, status −101, speed 0 → **stale by 12 days today** | documented as a few minutes (**assumed**); not live today |
| 14 | Portland (Oregon) PORTAL archive | `https://portal.its.pdx.edu/` | 200 (redirects to `new.portal.its.pdx.edu`) | public web site of a loop-detector archive; no data request was made | not checked |
| 15 | Oregon TripCheck API | `https://api.odot.state.or.us/tripcheck/Tle/Detectors` | 404 | "Resource not found" (the path was a guess; the API is known to need a key — **assumed**) | – |

**In short:** the one open live loop-sensor feed that answered today is the best possible one for this work —
Caltrans PeMS itself, District 4, the same stations as the study, every 5 minutes, no account. This is a change
from the past (PeMS used to need an account for its Clearinghouse; **assumed** from memory, the old login page
was not seen today). The page calls it a transition state, so it may change again.
One thing to check before use: the first lines of the file (`station, number, .0535, 53, 82.585, …`) do not
obviously follow the field order of the documentation on the landing page; the columns must be identified
against a known station before trusting them.

## 2. Live collision feed (for labels): not reachable today

| feed | URL tried | answer |
|---|---|---|
| California Highway Patrol incident page | `https://cad.chp.ca.gov/Traffic.aspx` | no answer (connection timed out, 21 s) |
| CHP incident XML | `https://media.chp.ca.gov/sa_xml/sa.xml` | no answer (connection timed out, 21 s) |

CCRS, used in this study, is published with months of delay, so it can score a live detector afterwards but
cannot label alarms the same day. A same-day label needs the CHP dispatch log or another incident feed, which
could not be reached from here today.

## 3. What a live version needs

1. **A collector that never misses.** One request every 5 minutes for the District 4 file (about 150 kB, about
   43 MB a day). The server keeps only 35 minutes, so a gap of more than half an hour is lost for good.
2. **The usual-speed profile.** The detector compares with the usual speed of each sensor for each time of
   week. The 2017 profile is too old: at least 4, better 8-17, weeks of collected data are needed before the
   first alarm. This is the real waiting time of a live version.
3. **Re-fitting.** The gradient-boosting model was fitted on 2017 speeds. It must be fitted again on the new
   archive, which also needs collisions with time and place for the same weeks (CCRS, months later), or be run
   first as the training-free rule R1 while the archive grows.
4. **Honest timing.** A value is public about 8 minutes after its interval ends (observed today). In this study
   the median alarm came 10-15 minutes after the recorded time, counted at the end of the interval. Live, add
   the 8 minutes: about 20 minutes after the collision. Dispatch usually knows sooner.
5. **A place to check alarms.** Most alarms are not recorded collisions (see `results.md`). An alarm should say
   "unusual slowdown here", never "collision".
6. **Neighbours.** The model uses the sensors up- and downstream; the station table (`vds_config.xml`) gives
   route, direction and postmile to build that order.
7. **Raw 30-second data** would cut the delay, but the page says its links are not yet available.
