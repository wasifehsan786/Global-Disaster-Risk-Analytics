-- Assign every earthquake to a country inside the database, independently of Python:
-- on land when the epicentre falls inside a country, otherwise the nearest country within 200 km
-- (geodesic distance), otherwise open ocean.

-- Country outlines cut into small pieces so the spatial index stays selective
CREATE TABLE core.country_part AS
SELECT iso3, ST_Subdivide(geom, 64) AS geom FROM core.dim_country;
CREATE INDEX ON core.country_part USING gist (geom);
ANALYZE core.country_part;

CREATE TABLE core.earthquake_country AS
WITH on_land AS (
    SELECT DISTINCT ON (e.event_id) e.event_id, p.iso3
    FROM core.fact_earthquake e
    JOIN core.country_part p ON ST_Intersects(p.geom, e.geom)
    ORDER BY e.event_id, p.iso3
),
offshore AS (
    SELECT e.event_id, n.iso3, n.dist_km
    FROM core.fact_earthquake e
    CROSS JOIN LATERAL (
        SELECT c.iso3, ST_Distance(c.geom::geography, e.geom::geography) / 1000 AS dist_km
        FROM (SELECT p.iso3, p.geom FROM core.country_part p ORDER BY p.geom <-> e.geom LIMIT 8) c
        ORDER BY 2
        LIMIT 1
    ) n
    WHERE NOT EXISTS (SELECT 1 FROM on_land l WHERE l.event_id = e.event_id)
      AND n.dist_km <= 200
)
SELECT e.event_id,
       COALESCE(l.iso3, o.iso3, 'OCEAN')                           AS iso3,
       CASE WHEN l.iso3 IS NOT NULL THEN 'On land'
            WHEN o.iso3 IS NOT NULL THEN 'Offshore (<200 km)'
            ELSE 'Open ocean' END                                   AS location_type,
       ROUND(COALESCE(o.dist_km, 0)::numeric, 1)                    AS distance_to_coast_km
FROM core.fact_earthquake e
LEFT JOIN on_land l USING (event_id)
LEFT JOIN offshore o USING (event_id);

ALTER TABLE core.earthquake_country ADD PRIMARY KEY (event_id);
