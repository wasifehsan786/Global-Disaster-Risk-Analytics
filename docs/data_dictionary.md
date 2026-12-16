# Data dictionary

Reporting tables in `data/marts` (rebuilt by `python -m disaster.pipeline`). Keys in **bold**.

## dim_country — one row per country (Natural Earth 1:50m) plus "OCEAN"
| Column | Description |
|---|---|
| **iso3** | ISO 3166 alpha-3 code ("OCEAN" for open-ocean earthquakes) |
| country, continent, region | Natural Earth name, continent and UN sub-region |
| population | Natural Earth population estimate |
| income_group | World Bank income group |
| flood_monitored | True for the 38 countries in the flood data |

## fact_earthquakes — one row per USGS event, M2.5+
| Column | Description |
|---|---|
| **event_id** | USGS event id |
| event_time_utc, event_date | Origin time (UTC) and date |
| latitude, longitude, depth_km | Epicentre and depth |
| magnitude, magnitude_band, depth_band | Magnitude (0.1) and bands (M2.5–3.9 … M7.0+; shallow < 70 km, intermediate, deep > 300 km) |
| is_significant | Magnitude ≥ 5.0 |
| place | USGS place text |
| iso3, location_type, distance_to_coast_km | Country by spatial join; on land / offshore < 200 km / open ocean; geodesic distance for offshore events |
| network, review_status | Reporting network and review status |
| sequence_id, sequence_role | Gardner–Knopoff sequence (id of its main shock) and role: Mainshock / Aftershock / Foreshock (M4.5+ only) |
| zone | DBSCAN seismic zone (0 = not in a zone or below M4.5) |
| h3_cell | H3 resolution-3 cell (M4.5+) |
| energy_j | Seismic energy, joules |

## earthquake_hotspots — one row per H3 cell with M4.5+ events
h3, events, m5_plus, max_magnitude, energy_j, energy_share_pct, iso3 (most common), latitude/longitude (cell centre), rank.

## earthquake_zones — one row per DBSCAN zone
zone, events, m5_plus, max_magnitude, latitude/longitude (centre, dateline-safe), iso3, first_event, last_event.

## earthquake_regions — magnitude statistics by UN sub-region and "World"
region, events, m5_plus, max_magnitude, mc (completeness), b_value, b_se, events_above_mc.

## dim_flood_period — one row per half-month period
| Column | Description |
|---|---|
| **period_id** | Period number in the source |
| period_start, period_end, period_label | Corrected dates (1–15 or 16–end of month) |
| date_was_swapped | True when the source start date had day and month swapped |
| year, month, half | Calendar attributes |
| population_exposed, area_flooded_km2, cropland_flooded_km2 | Totals for the period over all reporting districts |
| districts_affected, countries_reporting | Districts with people exposed; countries in the period |

## fact_flood_country_period — one row per country and period
**iso3**, **period_id**, population_exposed, area_flooded_km2, cropland_flooded_km2, districts_reported, districts_affected.

## flood_districts — one row per district (admin level 2)
iso3, admin1_name, **admin2_code**, admin2_name, periods_with_exposure, periods_reported, persistence_pct, avg_exposed, peak_exposed, avg_area_flooded_pct.

## risk_index — one row per flood-monitored country
risk_rank, **iso3**, country, region, income_group, population, risk_index, risk_class, main_hazard, flood_score, earthquake_score, avg_exposed, peak_exposed, avg_share_exposed_pct, peak_share_exposed_pct, m5_events, m5_per_year, m6_shallow, max_magnitude, periods_reported. Method in `kpi_definitions.md`.
