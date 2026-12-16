-- Star schema for earthquakes and flood exposure (PostgreSQL 16 + PostGIS 3)
CREATE EXTENSION IF NOT EXISTS postgis;

DROP SCHEMA IF EXISTS core CASCADE;
DROP SCHEMA IF EXISTS mart CASCADE;
CREATE SCHEMA core;
CREATE SCHEMA mart;

CREATE TABLE core.dim_country (
    iso3            char(3) PRIMARY KEY,
    country         text NOT NULL,
    continent       text,
    region          text,
    population      bigint,
    income_group    text,
    geom            geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX ON core.dim_country USING gist (geom);

CREATE TABLE core.fact_earthquake (
    event_id        text PRIMARY KEY,
    event_time_utc  timestamp NOT NULL,
    magnitude       numeric(3,1) NOT NULL CHECK (magnitude BETWEEN 0 AND 10),
    depth_km        numeric(6,2),
    iso3_python     text,                       -- country assigned by the Python pipeline
    place           text,
    network         text,
    review_status   text,
    geom            geometry(Point, 4326) NOT NULL
);
CREATE INDEX ON core.fact_earthquake USING gist (geom);
CREATE INDEX ON core.fact_earthquake (event_time_utc);

CREATE TABLE core.dim_flood_period (
    period_id       int PRIMARY KEY,
    period_start    date NOT NULL UNIQUE,
    period_end      date NOT NULL,
    CHECK (period_end >= period_start)
);

CREATE TABLE core.dim_district (
    admin2_code     text PRIMARY KEY,
    admin2_name     text,
    admin1_code     text,
    admin1_name     text,
    iso3            char(3) NOT NULL REFERENCES core.dim_country (iso3)
);

CREATE TABLE core.fact_flood_exposure (
    admin2_code             text NOT NULL REFERENCES core.dim_district (admin2_code),
    period_id               int  NOT NULL REFERENCES core.dim_flood_period (period_id),
    area_flooded_km2        numeric(12,2) NOT NULL CHECK (area_flooded_km2 >= 0),
    cropland_flooded_km2    numeric(12,2) NOT NULL CHECK (cropland_flooded_km2 >= 0),
    area_flooded_pct        numeric(9,5)  CHECK (area_flooded_pct BETWEEN 0 AND 100),
    cropland_flooded_pct    numeric(9,5)  CHECK (cropland_flooded_pct BETWEEN 0 AND 100),
    population_exposed      bigint NOT NULL CHECK (population_exposed >= 0),
    PRIMARY KEY (admin2_code, period_id)
);
