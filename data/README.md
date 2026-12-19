# Data

| Folder | Contents | In git |
|---|---|---|
| `raw/` | Source snapshots: USGS earthquakes (gzip), district flood exposure (gzip), Natural Earth country borders | Yes |
| `processed/` | Clean Parquet tables built by `transform.py` | No (rebuilt) |
| `marts/` | Reporting tables used by PostgreSQL views and Power BI | Yes |

## Sources

| Data | Publisher | Coverage | Licence |
|---|---|---|---|
| Earthquakes | U.S. Geological Survey, ComCat via the FDSN event web service (`earthquake.usgs.gov/fdsnws/event/1`) | Worldwide, M2.5+, from 1 Jan 2024; refreshed monthly | Public domain |
| Flood exposure | FAO, EVE Global Flood Monitoring System, published on the Humanitarian Data Exchange ([data.humdata.org/dataset/fao-eve-global-flood-monitoring-system](https://data.humdata.org/dataset/fao-eve-global-flood-monitoring-system)). Half-month flood exposure by district (admin level 2): flooded area, flooded cropland and population exposed | 38 countries, 1 Jul 2024 – 31 May 2026 | See the HDX dataset page |
| Country borders and population | Natural Earth 1:50m Admin 0 countries | 240 countries | Public domain |

## Known issues in the flood source (fixed in the pipeline)
- 8 of 45 periods have day and month swapped in `start_date` (for example `2024-01-07` for 1 July 2024). Start dates are rebuilt from `end_date`.
- Period 36 (16–30 June 2025) is missing in the source.
- `pop_exposed` is reported for every period, so values must not be added across periods.
