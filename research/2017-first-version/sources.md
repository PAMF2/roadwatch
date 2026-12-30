# Sources

All files were fetched on 2026-12-30, one request at a time, with the header
`User-Agent: Tokens4Humanity research (https://github.com/Tokens4Humanity)`. No login, key or account was used.
`python 00_fetch.py` fetches them again and checks the hashes below.

## Used

| file | URL | licence stated at the source | bytes | sha256 |
|---|---|---|---|---|
| `data/PEMS-BAY.csv` (speeds, 325 sensors, 52,116 five-minute rows) | https://zenodo.org/api/records/5146275/files/PEMS-BAY.csv/content (record https://zenodo.org/records/5146275, "PEMS-BAY and METR-LA in csv") | Creative Commons Attribution 4.0 (`cc-by-4.0`, Zenodo record metadata) | 85,718,439 | `c39dc8f5f3a7f1e9e9deeab1f3fdfa7b87d2b4e45b4075d4c3bd3c62c3051ef2` |
| `data/PEMS-BAY-META.csv` (sensor route, direction, postmile, coordinates) | https://zenodo.org/api/records/5146275/files/PEMS-BAY-META.csv/content | same record, CC BY 4.0 | 43,875 | `70e20aca2cc019c100eb83e13811845e801aca366051009327f027648f662213` |
| `data/crashes_2017.csv` (California Crash Reporting System, CCRS, `Crashes_2017`, 493,388 rows statewide) | https://publish.data.ca.gov/dataset/80c6a49d-c6b3-40ba-86d8-379c9741b4be/resource/4784664d-b7cf-4427-af25-7c7307bad56c/download/crashes_2017.csv (dataset `ccrs` on https://data.ca.gov, publisher California Highway Patrol) | "Other (Public Domain)" (CKAN `license_title`) | 208,248,064 | `009a9e86be7c5de8e233360052e8e3c22e7b3bcff636081a77fca60a588af61f` |

Zenodo also gives md5 for its two files (`c8dea58987a5882e946217c22fdb8256`, `6427ca7d8b37140535886dd66d6f0211`); both matched.
The underlying speed measurements are from Caltrans PeMS; the Zenodo record is a re-publication of the extract
made for the DCRNN traffic-forecasting paper (2018).

Metadata requests (answers read, not kept): `https://zenodo.org/api/records/5146275`,
`https://data.ca.gov/api/3/action/package_search?q=crash&rows=30`, `https://zenodo.org/api/records?q=SWITRS&size=10`.

## Which collision source, and why

1. **CCRS (used).** It covers 2017, gives the collision time to the minute and latitude/longitude, and needs no
   login. Of the statewide file only these columns are read: date-time, latitude, longitude, primary road,
   freeway flag, number injured, number killed, collision type. No name, licence plate or narrative column exists
   in this file; the free-text "sketch" column is not read; the road-name text is reduced to a route number and a
   direction and then dropped. Limits observed: 39% of statewide rows have no coordinates, but 97% of the rows
   flagged as freeway in Santa Clara County do; recorded minutes pile up on multiples of 5.
2. **SWITRS on Zenodo (not downloaded).** Record 4284843, `switrs.sqlite.gz`, 1,310,441,152 bytes, public
   domain. Not needed once CCRS worked; it would have used 1.3 GB (more when unpacked) of the 16 GB free.
3. **US-Accidents (not tried).** Not needed; non-commercial licence and times that come from traffic feeds
   rather than police reports made it the last choice.

METR-LA and LargeST were not needed because PEMS-BAY was available.

## Live-feed checks

See `live.md`. Those requests only read headers and the first 1.5 kB of each answer; nothing was collected.
