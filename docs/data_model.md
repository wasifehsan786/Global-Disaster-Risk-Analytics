# Data model and flow

## Flow

```mermaid
flowchart LR
    A[USGS event API<br/>monthly download] --> C[transform.py<br/>clean, fix dates,<br/>geodesic country join]
    B[Flood exposure<br/>half-month, admin 2] --> C
    N[Natural Earth<br/>country borders] --> C
    C --> P[(Parquet<br/>data/processed)]
    P --> D[analysis.py<br/>Mc, b-value, Gardner-Knopoff,<br/>DBSCAN, H3, persistence]
    D --> M[(CSV marts<br/>data/marts)]
    P --> G[(PostgreSQL + PostGIS<br/>star schema, spatial join,<br/>views, checks)]
    M --> G
    M --> BI[Power BI report]
    M --> K[key_numbers.md]
```

## Warehouse (PostgreSQL 16 + PostGIS 3)

```mermaid
erDiagram
    dim_country ||--o{ dim_district : contains
    dim_country ||--o{ earthquake_country : "assigned to"
    fact_earthquake ||--|| earthquake_country : "located in"
    dim_district ||--o{ fact_flood_exposure : reports
    dim_flood_period ||--o{ fact_flood_exposure : "half-month"
    dim_country { char iso3 PK
                  text country
                  bigint population
                  geometry geom }
    fact_earthquake { text event_id PK
                      timestamp event_time_utc
                      numeric magnitude
                      numeric depth_km
                      geometry geom }
    earthquake_country { text event_id PK
                         text iso3
                         text location_type
                         numeric distance_to_coast_km }
    dim_district { text admin2_code PK
                   text admin2_name
                   text admin1_name
                   char iso3 FK }
    dim_flood_period { int period_id PK
                       date period_start
                       date period_end }
    fact_flood_exposure { text admin2_code PK
                          int period_id PK
                          bigint population_exposed
                          numeric area_flooded_km2
                          numeric cropland_flooded_km2 }
```

SQL files: `01_schema.sql` (tables, constraints, spatial indexes), `02_spatial.sql` (country assignment in PostGIS, independent of Python), `03_views.sql` (country seismic profile with energy share, monthly activity with LAG and moving average, flood exposure per country and period, risk index rebuilt in SQL), `04_checks.sql` (stops the build if a rule fails).

## Power BI model
Star schema on the CSV marts: `dim_country` filters `fact_earthquakes`, `fact_flood_country_period`, `flood_districts` and `risk_index`; `dim_flood_period` filters `fact_flood_country_period`; a DAX date table filters earthquakes.
