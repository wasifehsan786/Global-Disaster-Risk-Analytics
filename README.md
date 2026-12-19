# Global Disaster Risk Analytics

**Earthquakes and floods in one view: where they strike, how many people they reach, and which countries face both.**
Geospatial pipeline (GeoPandas, H3, PostGIS) on the USGS earthquake catalogue and district-level flood exposure for 38 countries from FAO's EVE global flood monitoring system, refreshed every month, with a country risk index and a Power BI report.

**Who it is for:** the catastrophe-risk team of an insurer or reinsurer writing property and crop cover in South and Southeast Asia and other emerging markets. Their decisions: where exposure piles up, when in the year it peaks, and which countries need tighter accumulation limits or more reinsurance. Humanitarian teams can use the same view for preparedness (see the [recommendation memo](docs/recommendation_memo.md)).

![build](https://github.com/wasifehsan786/Global-Disaster-Risk-Analytics/actions/workflows/ci.yml/badge.svg)
![refresh](https://github.com/wasifehsan786/Global-Disaster-Risk-Analytics/actions/workflows/refresh.yml/badge.svg)

![Earthquake hotspots and seismic zones](images/hotspot_map.png)

## Key findings
Earthquakes 1 Jan 2024 – 14 Jun 2026 (65,900 events, M2.5+). Floods 1 Jul 2024 – 31 May 2026 (45 half-month periods). All numbers: [`docs/key_numbers.md`](docs/key_numbers.md).

| # | Finding |
|---|---|
| 1 | **37.0 million people** were exposed to floods in an average half-month, peaking at **65.2 million** on 1–15 Sep 2025. September is the worst month every year. |
| 2 | **Bangladesh** averages **10.4 million** people exposed per half-month (6.4% of its population). Across all 38 countries, **2,766 of 7,330 districts** had people exposed in every period they were monitored. |
| 3 | The **M8.8 Kamchatka** earthquake of 29 Jul 2025 released **73%** of all seismic energy in the period. |
| 4 | **Two thirds** of M4.5+ events belong to aftershock or foreshock sequences, so raw counts overstate independent hazard. |
| 5 | The catalogue is complete from **M2.8 in North America** but only from **M4.6** elsewhere: regions are compared from M4.5. |
| 6 | **Myanmar, Bangladesh and the Philippines** top the combined risk index; 13 of 38 countries are in the High class. |

![Risk matrix](images/risk_matrix.png)

## What an insurer does with this

| Finding | Underwriting or risk decision |
|---|---|
| Flood exposure peaks every September | Price seasonal flood and crop cover on the September peak, not the annual average, and review limits before the monsoon |
| 2,766 districts were exposed in every monitored period | Treat them as known accumulations: cap sums insured or require mitigation, instead of pricing them as random events |
| Bangladesh averages 10.4 million people exposed per half-month | The largest flood accumulation in the group, so the first candidate for an accumulation limit and reinsurance |
| Two thirds of M4.5+ events belong to sequences | The event definition (hours clause) decides whether a main shock and its aftershocks count as one loss; compare regions on declustered counts |
| One earthquake released 73% of the period's seismic energy | Seismic loss is driven by rare large events, so use magnitude and energy views rather than event counts |
| Myanmar, Bangladesh and the Philippines lead both hazards | Flood and earthquake accumulations sit in the same countries; check both before writing property cover there |

This project ranks exposure; it does not price policies. Insured values, premiums and claims are not in the public data.

## Power BI report
One file, [`powerbi/Disaster_Risk.pbix`](powerbi/Disaster_Risk.pbix), five pages. It reads the tables in `data/marts` from this repository, so **Refresh** picks up each monthly update.

| Page | What it answers |
|---|---|
| Overview | How many people floods reach, how active the earth was, and which countries face both |
| Earthquakes | Where the hotspots and seismic zones are, how big and deep the events were, main shocks vs aftershocks |
| Floods | When exposure peaks, which countries and districts carry it, which districts flood every period |
| Risk | Each country's flood and earthquake scores, its risk class and main hazard |
| Country | One country on both hazards (also opened by right-click → Drill through from any page) |

![Overview](images/pbi_overview.png)
![Earthquakes](images/pbi_earthquakes.png)
![Floods](images/pbi_floods.png)
![Risk](images/pbi_risk.png)
![Country](images/pbi_country.png)

## What was wrong in the source data, and fixed
- **Swapped dates:** 8 of 45 flood periods had day and month swapped (`2024-01-07` for 1 July 2024), which made periods look seven months long. Rebuilt from the end date and checked: every period is a half-month and none overlap.
- **Double counting:** adding `pop_exposed` across periods gives 1.66 billion, the same people counted up to 45 times. Exposure is reported per period (average and peak).
- **Uneven catalogue:** small quakes are only recorded densely in the US; comparisons use the magnitude of completeness.

## Methods
| Step | Method |
|---|---|
| Country assignment | Epicentre inside a country, else nearest country within 200 km by geodesic distance, else open ocean. Done twice, in Python and in PostGIS; they agree on 99.86% of events |
| Completeness and b-value | Maximum-curvature Mc + 0.2; Aki maximum-likelihood b-value with Shi & Bolt standard error |
| Aftershocks | Gardner–Knopoff (1974) space-time windows, largest events first |
| Seismic zones | DBSCAN on great-circle distance (75 km, 15 events) for M4.5+ |
| Hotspots | Uber H3 resolution-3 hexagons, events and seismic energy (10^(1.5M+4.8) J) |
| Flood persistence | Share of monitored periods in which a district had people exposed |
| Risk index | Percentile ranks of flood exposure share (average, peak) and earthquake activity (M5+ per year, largest magnitude); same result in SQL and Python. See [`docs/kpi_definitions.md`](docs/kpi_definitions.md) |

## Architecture
```mermaid
flowchart LR
    A[USGS API<br/>monthly] --> T[Python pipeline<br/>clean · fix dates · geodesic join]
    B[FAO flood exposure<br/>admin 2, via HDX] --> T
    N[Natural Earth] --> T
    T --> X[Analysis<br/>Mc · b-value · Gardner-Knopoff<br/>DBSCAN · H3 · risk index]
    X --> M[(CSV marts)]
    T --> G[(PostgreSQL + PostGIS<br/>star schema · spatial join · views)]
    M --> G
    M --> P[Power BI]
```
GitHub Actions: **build** rebuilds every table from the raw snapshots, runs 17 tests, checks that the committed tables match, and builds the PostGIS warehouse with its SQL checks. **monthly refresh** downloads the latest USGS earthquakes, rebuilds and commits.

## Repository
```
src/disaster/   extract · transform · analysis · marts · numbers · load_db · pipeline
sql/            01_schema · 02_spatial · 03_views · 04_checks (PostgreSQL 16 + PostGIS 3)
tests/          data checks and method tests (pytest)
notebooks/      01 data quality · 02 earthquakes · 03 floods and risk
data/           raw snapshots · marts (see data/README.md)
docs/           requirements · KPI definitions · data dictionary · data model · memo · key numbers
powerbi/        Power BI report
```

## Run it
```bash
pip install -r requirements.txt
PYTHONPATH=src python -m disaster.pipeline              # rebuild from the snapshots
PYTHONPATH=src python -m disaster.pipeline --download   # fetch the latest earthquakes first
PYTHONPATH=src pytest -q
PGHOST=localhost PGUSER=postgres PGDATABASE=disaster PYTHONPATH=src python -m disaster.load_db   # needs PostGIS
```

## Documents
[Requirements](docs/requirements.md) · [KPI definitions](docs/kpi_definitions.md) · [Data dictionary](docs/data_dictionary.md) · [Data model](docs/data_model.md) · [Recommendation memo](docs/recommendation_memo.md) · [Key numbers](docs/key_numbers.md) · [Data sources](data/README.md)

## Author
**Wasif Ehsan** · [LinkedIn](https://www.linkedin.com/in/wasif-ehsan/) · [GitHub](https://github.com/wasifehsan786)
