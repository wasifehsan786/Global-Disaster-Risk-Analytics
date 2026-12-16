# KPI definitions

## Earthquakes

| KPI | Definition |
|---|---|
| Events | Count of USGS events of magnitude 2.5 and above, event type "earthquake" |
| M5.0+ events (significant) | Events with magnitude ≥ 5.0 |
| Largest magnitude | Maximum magnitude in the selection |
| Seismic energy | E = 10^(1.5·M + 4.8) joules (Gutenberg–Richter energy relation), summed |
| Energy share | Energy of a cell, zone or country ÷ energy of all events |
| Magnitude of completeness (Mc) | Most frequent 0.1 magnitude bin + 0.2 (maximum-curvature method) |
| b-value | Aki (1965) maximum likelihood: log10(e) / (mean(M) − (Mc − 0.05)), events ≥ Mc; standard error by Shi & Bolt (1982) |
| Aftershock / foreshock | Event M4.5+ inside the Gardner–Knopoff (1974) distance and time window of a larger event |
| Seismic zone | DBSCAN cluster of M4.5+ epicentres (great-circle distance, 75 km radius, at least 15 events) |
| Hotspot | H3 resolution-3 hexagon (about 12,400 km²) ranked by M4.5+ events |
| Location type | On land; offshore within 200 km of a country (geodesic distance); open ocean |

## Floods

| KPI | Definition |
|---|---|
| People exposed (period) | Sum of `population_exposed` over districts for one half-month period |
| Average people exposed | Mean of the period totals over the selected periods. **Never** a sum across periods |
| Peak people exposed | Largest period total in the selection |
| Share of population exposed | People exposed ÷ country population (Natural Earth estimate) |
| Area flooded / cropland flooded | Sum of km² for one period; averaged across periods like people exposed |
| Districts affected | Districts with at least one person exposed in the period |
| Persistence | Share of monitored periods in which a district had people exposed |

## Risk index (38 flood-monitored countries)

| Component | Definition |
|---|---|
| Flood score (0–100) | Average of the percentile ranks of (a) average share of population exposed per period and (b) peak share in any one period |
| Earthquake score (0–100) | Average of the percentile ranks of (c) M5.0+ events per year on land or within 200 km offshore and (d) largest magnitude; 0 when the country had no M5.0+ event |
| Risk index | Mean of the flood and earthquake scores |
| Risk class | High / Medium / Low by tercile of the index |
| Main hazard | Flood or Earthquake when one score is at least 15 points above the other; "Both" otherwise; "Neither high" when both are below 30 |

Percentile rank = share of countries with a value at or below the country's value (SQL `CUME_DIST`, pandas `rank(pct=True, method="max")`).
