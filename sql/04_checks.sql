-- Data checks: the build stops if any of these fail
DO $$
DECLARE
    n_bad int;
    agree numeric;
    max_diff numeric;
BEGIN
    -- every earthquake has a country assignment
    SELECT COUNT(*) INTO n_bad FROM core.fact_earthquake e
    LEFT JOIN core.earthquake_country c USING (event_id) WHERE c.event_id IS NULL;
    IF n_bad > 0 THEN RAISE EXCEPTION 'earthquakes without a country assignment: %', n_bad; END IF;

    -- PostGIS and Python agree on the country for at least 99% of earthquakes
    -- (small differences come from the two distance methods near borders and coasts)
    SELECT AVG((c.iso3 = e.iso3_python)::int) INTO agree
    FROM core.fact_earthquake e JOIN core.earthquake_country c USING (event_id);
    IF agree < 0.99 THEN RAISE EXCEPTION 'country agreement only %', agree; END IF;
    RAISE NOTICE 'PostGIS / Python country agreement: % %%', ROUND(100 * agree, 2);

    -- half-month periods do not overlap
    SELECT COUNT(*) INTO n_bad FROM (
        SELECT period_start, LAG(period_end) OVER (ORDER BY period_start) AS prev_end FROM core.dim_flood_period) p
    WHERE period_start <= prev_end;
    IF n_bad > 0 THEN RAISE EXCEPTION 'overlapping flood periods: %', n_bad; END IF;

    -- flooded cropland never exceeds flooded area
    SELECT COUNT(*) INTO n_bad FROM core.fact_flood_exposure WHERE cropland_flooded_km2 > area_flooded_km2 + 0.01;
    IF n_bad > 0 THEN RAISE EXCEPTION 'cropland larger than flooded area: % rows', n_bad; END IF;

    -- SQL risk index reproduces the published one
    SELECT MAX(ABS(s.risk_index - r.risk_index)) INTO max_diff
    FROM mart.v_risk_index s JOIN mart.risk_index_published r USING (iso3);
    IF max_diff > 0.2 THEN RAISE EXCEPTION 'risk index differs from the pipeline by %', max_diff; END IF;
    RAISE NOTICE 'risk index max difference SQL vs pipeline: %', max_diff;
END $$;
