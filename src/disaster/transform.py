"""Clean the raw files into analysis tables (Parquet).

Outputs in data/processed:
  countries.parquet      one row per country (Natural Earth), with population and region
  earthquakes.parquet    one row per event, with country (on land or within 200 km offshore)
  flood_periods.parquet  one row per half-month monitoring period, dates corrected
  floods.parquet         one row per district and period
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from . import config

MAG_BANDS = [(-np.inf, 4.0, "M2.5-3.9"), (4.0, 5.0, "M4.0-4.9"), (5.0, 6.0, "M5.0-5.9"),
             (6.0, 7.0, "M6.0-6.9"), (7.0, np.inf, "M7.0+")]
DEPTH_BANDS = [(-np.inf, 70, "Shallow (<70 km)"), (70, 300, "Intermediate (70-300 km)"), (300, np.inf, "Deep (>300 km)")]

# flood file names that differ from Natural Earth
COUNTRY_FIXES = {"Viet Nam": "Vietnam", "Democratic Republic of the Congo": "Dem. Rep. Congo",
                 "Lao People's Democratic Republic": "Laos", "United Republic of Tanzania": "Tanzania",
                 "Central African Republic": "Central African Rep.", "South Sudan": "S. Sudan",
                 "Bolivia (Plurinational State of)": "Bolivia", "Venezuela (Bolivarian Republic of)": "Venezuela"}


def band(values: pd.Series, bands) -> pd.Series:
    out = pd.Series(pd.NA, index=values.index, dtype="object")
    for lo, hi, name in bands:
        out[(values >= lo) & (values < hi)] = name
    return out


def countries() -> gpd.GeoDataFrame:
    g = gpd.read_file(config.BOUNDARIES_RAW)
    iso = g["ISO_A3"].where(g["ISO_A3"] != "-99", g["ISO_A3_EH"])
    iso = iso.where(iso != "-99", g["ADM0_A3"])
    out = gpd.GeoDataFrame({
        "iso3": iso, "country": g["NAME"], "continent": g["CONTINENT"], "region": g["SUBREGION"],
        "population": g["POP_EST"].astype("int64"), "income_group": g["INCOME_GRP"].str[3:]},
        geometry=g.geometry, crs=g.crs)
    return out.drop_duplicates("iso3").reset_index(drop=True)


def nearest_country_geodesic(lon: np.ndarray, lat: np.ndarray, ctry: gpd.GeoDataFrame) -> tuple[list, np.ndarray]:
    """Nearest country and true (geodesic, WGS84) distance in km for points outside every country.
    Candidates are the country pieces within ~4 degrees; the closest point on each is measured on the ellipsoid."""
    from pyproj import Geod
    from shapely import STRtree, Point
    from shapely.ops import nearest_points
    geod = Geod(ellps="WGS84")
    parts = ctry[["iso3", "geometry"]].explode(index_parts=False).reset_index(drop=True)
    tree = STRtree(parts.geometry.values)
    iso, dist = [], np.full(len(lon), np.inf)
    for i, (x, y) in enumerate(zip(lon, lat)):
        p = Point(x, y)
        cand = tree.query(p.buffer(4.0 / max(np.cos(np.radians(y)), 0.2)))
        best, best_iso = np.inf, None
        for j in cand:
            q = nearest_points(parts.geometry.values[j], p)[0]
            d = geod.inv(x, y, q.x, q.y)[2] / 1000
            if d < best:
                best, best_iso = d, parts.at[j, "iso3"]
        iso.append(best_iso)
        dist[i] = best
    return iso, dist


def earthquakes(ctry: gpd.GeoDataFrame) -> pd.DataFrame:
    raw = pd.read_csv(config.EARTHQUAKES_RAW, low_memory=False)
    raw = raw[raw["type"] == "earthquake"].drop_duplicates("id")
    t = pd.to_datetime(raw["time"], utc=True, format="ISO8601")
    eq = pd.DataFrame({
        "event_id": raw["id"], "event_time_utc": t.dt.tz_localize(None), "event_date": t.dt.date,
        "latitude": raw["latitude"], "longitude": raw["longitude"], "depth_km": raw["depth"],
        "magnitude": raw["mag"].round(1), "magnitude_type": raw["magType"].str.lower(),
        "place": raw["place"], "network": raw["net"], "review_status": raw["status"],
        "station_count": raw["nst"], "azimuthal_gap_deg": raw["gap"]})
    eq["magnitude_band"] = band(eq["magnitude"], MAG_BANDS)
    eq["depth_band"] = band(eq["depth_km"], DEPTH_BANDS)
    eq["is_significant"] = eq["magnitude"] >= config.SIGNIFICANT_MAGNITUDE

    pts = gpd.GeoDataFrame(eq[["event_id"]], geometry=gpd.points_from_xy(eq.longitude, eq.latitude), crs="EPSG:4326")
    on_land = gpd.sjoin(pts, ctry[["iso3", "geometry"]], how="left", predicate="within").drop_duplicates("event_id")
    eq = eq.merge(on_land[["event_id", "iso3"]], on="event_id", how="left")
    miss = eq["iso3"].isna()
    near_iso, near_km = nearest_country_geodesic(eq.loc[miss, "longitude"].values, eq.loc[miss, "latitude"].values, ctry)
    eq.loc[miss, "iso3_near"], eq.loc[miss, "dist_km"] = near_iso, near_km
    within = eq["dist_km"] <= config.OFFSHORE_KM
    eq["location_type"] = np.where(eq["iso3"].notna(), "On land", np.where(within, "Offshore (<200 km)", "Open ocean"))
    eq["iso3"] = eq["iso3"].fillna(eq["iso3_near"].where(within)).fillna("OCEAN")
    eq["distance_to_coast_km"] = np.where(eq["location_type"] == "Offshore (<200 km)", eq["dist_km"].round(1), 0.0)
    return eq.drop(columns=["iso3_near", "dist_km"]).sort_values("event_time_utc", ignore_index=True)


def fix_period_start(end: pd.Series) -> pd.Series:
    """Half-month periods run 1-15 or 16-end of month. In the source file about half of the
    start dates have day and month swapped (2024-01-07 is 1 July 2024), so the start is
    rebuilt from the end date, which is always correct."""
    month_start = end.dt.to_period("M").dt.start_time
    return month_start.where(end.dt.day == 15, month_start + pd.Timedelta(days=15))


def floods(ctry: gpd.GeoDataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = pd.read_csv(config.FLOODS_RAW, low_memory=False)
    end = pd.to_datetime(raw["end_date"])
    start_raw = pd.to_datetime(raw["start_date"])
    start = fix_period_start(end)
    fl = pd.DataFrame({
        "period_id": raw["period_number"], "iso3": raw["adm0_iso3"], "country_source_name": raw["adm0_name"],
        "admin1_code": raw["adm1_pcode"], "admin1_name": raw["adm1_name"],
        "admin2_code": raw["adm2_pcode"], "admin2_name": raw["adm2_name"],
        "area_flooded_km2": raw["total_area_flooded_sq_km"], "cropland_flooded_km2": raw["cropland_flooded_sq_km"],
        "area_flooded_pct": raw["perc_total_area_flooded"], "cropland_flooded_pct": raw["perc_cropland_flooded"],
        "population_exposed": raw["pop_exposed"].astype("int64")})
    periods = (pd.DataFrame({"period_id": raw["period_number"], "period_start": start, "period_end": end,
                             "start_date_in_source": start_raw})
               .drop_duplicates("period_id").sort_values("period_id", ignore_index=True))
    periods["period_label"] = periods["period_start"].dt.strftime("%d %b %Y") + " - " + periods["period_end"].dt.strftime("%d %b %Y")
    periods["date_was_swapped"] = periods["start_date_in_source"] != periods["period_start"]
    periods["year"] = periods["period_start"].dt.year
    periods["month"] = periods["period_start"].dt.month
    periods["half"] = np.where(periods["period_start"].dt.day == 1, "1st half", "2nd half")
    return fl, periods


def run() -> None:
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    ctry = countries()
    eq = earthquakes(ctry)
    fl, periods = floods(ctry)
    ctry.drop(columns="geometry").to_parquet(config.PROCESSED / "countries.parquet", index=False)
    ctry.to_file(config.PROCESSED / "countries.geojson", driver="GeoJSON")
    eq.to_parquet(config.PROCESSED / "earthquakes.parquet", index=False)
    fl.to_parquet(config.PROCESSED / "floods.parquet", index=False)
    periods.to_parquet(config.PROCESSED / "flood_periods.parquet", index=False)
    print(f"countries {len(ctry)}, earthquakes {len(eq)}, flood rows {len(fl)}, periods {len(periods)}")


if __name__ == "__main__":
    run()
