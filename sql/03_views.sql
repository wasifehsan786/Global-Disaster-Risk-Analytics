-- Reporting views

-- Seismic profile per country: counts, largest event, energy (joules) and its share of the world total
CREATE VIEW mart.v_country_seismic AS
WITH e AS (
    SELECT ec.iso3, f.magnitude, f.depth_km, f.event_time_utc,
           power(10, 1.5 * f.magnitude + 4.8) AS energy_j
    FROM core.fact_earthquake f
    JOIN core.earthquake_country ec USING (event_id)
)
SELECT iso3,
       COUNT(*)                                             AS events,
       COUNT(*) FILTER (WHERE magnitude >= 5)               AS m5_events,
       COUNT(*) FILTER (WHERE magnitude >= 6 AND depth_km < 70) AS m6_shallow,
       MAX(magnitude)                                       AS max_magnitude,
       SUM(energy_j)                                        AS energy_j,
       ROUND(100 * SUM(energy_j) / SUM(SUM(energy_j)) OVER (), 3) AS energy_share_pct,
       RANK() OVER (ORDER BY COUNT(*) FILTER (WHERE magnitude >= 5) DESC) AS m5_rank
FROM e
GROUP BY iso3;

-- Monthly M4.5+ activity with change against the previous month and a 3-month moving average
CREATE VIEW mart.v_monthly_seismicity AS
WITH m AS (
    SELECT date_trunc('month', event_time_utc)::date AS month, COUNT(*) AS m45_events
    FROM core.fact_earthquake
    WHERE magnitude >= 4.5
    GROUP BY 1
)
SELECT month, m45_events,
       m45_events - LAG(m45_events) OVER (ORDER BY month)                         AS change_vs_prev,
       ROUND(AVG(m45_events) OVER (ORDER BY month ROWS 2 PRECEDING), 1)           AS moving_avg_3m
FROM m;

-- Flood exposure per country and half-month period (people counted once per period)
CREATE VIEW mart.v_flood_country_period AS
SELECT d.iso3, x.period_id, p.period_start,
       SUM(x.population_exposed)                              AS population_exposed,
       SUM(x.area_flooded_km2)                                AS area_flooded_km2,
       SUM(x.cropland_flooded_km2)                            AS cropland_flooded_km2,
       COUNT(*) FILTER (WHERE x.population_exposed > 0)       AS districts_affected,
       SUM(x.population_exposed) - LAG(SUM(x.population_exposed))
           OVER (PARTITION BY d.iso3 ORDER BY p.period_start)  AS change_vs_prev_period
FROM core.fact_flood_exposure x
JOIN core.dim_district d USING (admin2_code)
JOIN core.dim_flood_period p USING (period_id)
GROUP BY d.iso3, x.period_id, p.period_start;

-- Country flood profile: average and peak exposure, share of population
CREATE VIEW mart.v_country_flood AS
SELECT f.iso3, c.country,
       ROUND(AVG(f.population_exposed))                                   AS avg_exposed,
       MAX(f.population_exposed)                                          AS peak_exposed,
       ROUND(100 * AVG(f.population_exposed) / c.population, 3)           AS avg_share_exposed_pct,
       ROUND(100 * MAX(f.population_exposed)::numeric / c.population, 3)  AS peak_share_exposed_pct,
       COUNT(*)                                                           AS periods_reported
FROM mart.v_flood_country_period f
JOIN core.dim_country c USING (iso3)
GROUP BY f.iso3, c.country, c.population;

-- Risk index rebuilt in SQL with the same method as the Python pipeline (used as a cross-check)
CREATE VIEW mart.v_risk_index AS
WITH base AS (
    SELECT f.iso3, c.country,
           AVG(f.population_exposed) / c.population  AS avg_share,
           MAX(f.population_exposed)::numeric / c.population AS peak_share,
           COALESCE(MAX(s.m5_events), 0) AS m5_events, COALESCE(MAX(s.max_magnitude), 0) AS max_magnitude
    FROM mart.v_flood_country_period f
    JOIN core.dim_country c USING (iso3)
    LEFT JOIN mart.v_country_seismic s USING (iso3)
    GROUP BY f.iso3, c.country, c.population
),
ranks AS (
    SELECT *,
           (CUME_DIST() OVER (ORDER BY avg_share)  + CUME_DIST() OVER (ORDER BY peak_share)) * 50 AS flood_score_raw,
           (CUME_DIST() OVER (ORDER BY m5_events)              + CUME_DIST() OVER (ORDER BY max_magnitude))         * 50 AS quake_score_raw
    FROM base
)
SELECT iso3, country,
       ROUND(flood_score_raw::numeric, 1)                                            AS flood_score,
       CASE WHEN m5_events = 0 THEN 0 ELSE ROUND(quake_score_raw::numeric, 1) END    AS earthquake_score,
       ROUND(((flood_score_raw + CASE WHEN m5_events = 0 THEN 0 ELSE quake_score_raw END) / 2)::numeric, 1) AS risk_index
FROM ranks;
