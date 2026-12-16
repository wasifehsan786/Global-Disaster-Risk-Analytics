"""Load the processed tables into PostgreSQL/PostGIS and run the SQL scripts in order.

Connection settings come from the standard PG* environment variables
(PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE).
"""
from __future__ import annotations

import io

import geopandas as gpd
import pandas as pd
import psycopg
from shapely.geometry import MultiPolygon

from . import config

SQL = config.ROOT / "sql"


def copy_df(cur, table: str, df: pd.DataFrame) -> None:
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="\\N")
    buf.seek(0)
    with cur.copy(f"COPY {table} ({', '.join(df.columns)}) FROM STDIN WITH (FORMAT csv, NULL '\\N')") as cp:
        cp.write(buf.read())


def run_sql(cur, name: str) -> None:
    cur.execute((SQL / name).read_text())


def main() -> None:
    P = config.PROCESSED
    ctry = gpd.read_file(P / "countries.geojson")
    ctry["geom"] = ["SRID=4326;" + (g if g.geom_type == "MultiPolygon" else MultiPolygon([g])).wkt for g in ctry.geometry]
    eq = pd.read_parquet(P / "earthquakes.parquet")
    eq["geom"] = "SRID=4326;POINT(" + eq["longitude"].astype(str) + " " + eq["latitude"].astype(str) + ")"
    fl = pd.read_parquet(P / "floods.parquet")
    periods = pd.read_parquet(P / "flood_periods.parquet")
    risk = pd.read_csv(config.MARTS / "risk_index.csv")

    with psycopg.connect(autocommit=True) as con, con.cursor() as cur:
        con.add_notice_handler(lambda n: print("  ", n.message_primary))
        run_sql(cur, "01_schema.sql")
        copy_df(cur, "core.dim_country", ctry[["iso3", "country", "continent", "region", "population", "income_group", "geom"]])
        copy_df(cur, "core.fact_earthquake", eq.rename(columns={"iso3": "iso3_python"})[
            ["event_id", "event_time_utc", "magnitude", "depth_km", "iso3_python", "place", "network", "review_status", "geom"]])
        copy_df(cur, "core.dim_flood_period", periods[["period_id", "period_start", "period_end"]])
        copy_df(cur, "core.dim_district", fl.drop_duplicates("admin2_code")[["admin2_code", "admin2_name", "admin1_code", "admin1_name", "iso3"]])
        copy_df(cur, "core.fact_flood_exposure", fl[["admin2_code", "period_id", "area_flooded_km2", "cropland_flooded_km2",
                                                    "area_flooded_pct", "cropland_flooded_pct", "population_exposed"]])
        print("loaded; spatial join ...")
        run_sql(cur, "02_spatial.sql")
        run_sql(cur, "03_views.sql")
        cur.execute("CREATE TABLE mart.risk_index_published (iso3 char(3) PRIMARY KEY, risk_index numeric)")
        copy_df(cur, "mart.risk_index_published", risk[["iso3", "risk_index"]])
        run_sql(cur, "04_checks.sql")
        for t in ["core.dim_country", "core.fact_earthquake", "core.fact_flood_exposure", "core.earthquake_country"]:
            cur.execute(f"SELECT COUNT(*) FROM {t}")
            print(f"  {t}: {cur.fetchone()[0]:,} rows")


if __name__ == "__main__":
    main()
