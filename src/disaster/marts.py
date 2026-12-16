"""Build the reporting tables (CSV, data/marts) used by the database views and Power BI,
including the country risk index.

Risk index (38 flood-monitored countries)
  Flood score      = average of the percentile ranks of
                     (a) average share of the population exposed per half-month period
                     (b) peak share exposed in any single period
  Earthquake score = average of the percentile ranks of
                     (c) M5.0+ earthquakes per year on land or within 200 km offshore
                     (d) largest magnitude recorded
  Risk index       = mean of the two scores (0-100); classes by tercile: High / Medium / Low.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import analysis as A
from . import config


def pct_rank(s: pd.Series) -> pd.Series:
    return 100 * s.rank(pct=True, method="max")


def risk_index(eq: pd.DataFrame, cfp: pd.DataFrame, countries: pd.DataFrame) -> pd.DataFrame:
    years = (eq["event_time_utc"].max() - eq["event_time_utc"].min()).days / 365.25
    fl = cfp.groupby("iso3").agg(avg_exposed=("population_exposed", "mean"),
                                 peak_exposed=("population_exposed", "max"),
                                 periods_reported=("period_id", "nunique")).reset_index()
    fl = fl.merge(countries[["iso3", "country", "region", "population", "income_group"]], on="iso3")
    fl["avg_share_exposed_pct"] = 100 * fl["avg_exposed"] / fl["population"]
    fl["peak_share_exposed_pct"] = 100 * fl["peak_exposed"] / fl["population"]
    q = eq.groupby("iso3").agg(m5_events=("is_significant", "sum"), max_magnitude=("magnitude", "max"),
                               m6_shallow=("magnitude", lambda s: 0)).reset_index()
    sh = eq[(eq["magnitude"] >= 6) & (eq["depth_km"] < 70)].groupby("iso3").size().rename("m6_shallow")
    q = q.drop(columns="m6_shallow").merge(sh, on="iso3", how="left").fillna({"m6_shallow": 0})
    r = fl.merge(q, on="iso3", how="left").fillna({"m5_events": 0, "m6_shallow": 0, "max_magnitude": 0})
    r["m5_per_year"] = (r["m5_events"] / years).round(2)
    r["flood_score"] = (pct_rank(r["avg_share_exposed_pct"]) + pct_rank(r["peak_share_exposed_pct"])) / 2
    r["earthquake_score"] = (pct_rank(r["m5_per_year"]) + pct_rank(r["max_magnitude"])) / 2
    r.loc[r["m5_events"] == 0, "earthquake_score"] = 0.0
    r["risk_index"] = ((r["flood_score"] + r["earthquake_score"]) / 2).round(1)
    r[["flood_score", "earthquake_score"]] = r[["flood_score", "earthquake_score"]].round(1)
    r["risk_rank"] = r["risk_index"].rank(ascending=False, method="min").astype(int)
    cut = r["risk_index"].quantile([1 / 3, 2 / 3]).values
    r["risk_class"] = np.select([r["risk_index"] >= cut[1], r["risk_index"] >= cut[0]], ["High", "Medium"], "Low")
    r["main_hazard"] = np.select(
        [r[["flood_score", "earthquake_score"]].max(axis=1) < 30, r["flood_score"] - r["earthquake_score"] >= 15,
         r["earthquake_score"] - r["flood_score"] >= 15], ["Neither high", "Flood", "Earthquake"], "Both")
    cols = ["risk_rank", "iso3", "country", "region", "income_group", "population", "risk_index", "risk_class", "main_hazard",
            "flood_score", "earthquake_score", "avg_exposed", "peak_exposed", "avg_share_exposed_pct", "peak_share_exposed_pct",
            "m5_events", "m5_per_year", "m6_shallow", "max_magnitude", "periods_reported"]
    return r[cols].sort_values("risk_rank", ignore_index=True).round(3)


def run() -> None:
    P, M = config.PROCESSED, config.MARTS
    M.mkdir(parents=True, exist_ok=True)
    eq = pd.read_parquet(P / "earthquakes.parquet")
    ctry = pd.read_parquet(P / "countries.parquet")
    fl = pd.read_parquet(P / "floods.parquet")
    periods = pd.read_parquet(P / "flood_periods.parquet")

    seq = A.decluster(eq, 4.5)
    eq = eq.merge(seq, on="event_id", how="left")
    eq["sequence_role"] = eq["sequence_role"].fillna("Below M4.5")
    zones = A.seismic_zones(eq)
    eq = eq.merge(zones, on="event_id", how="left")
    eq["zone"] = eq["zone"].fillna(0).astype(int)
    hexes = A.hex_hotspots(eq)
    big = eq["magnitude"] >= 4.5
    eq.loc[big, "h3_cell"] = [__import__("h3").latlng_to_cell(a, b, 3) for a, b in zip(eq.loc[big, "latitude"], eq.loc[big, "longitude"])]
    eq["energy_j"] = 10 ** (1.5 * eq["magnitude"] + 4.8)

    cfp = (fl.groupby(["iso3", "period_id"]).agg(population_exposed=("population_exposed", "sum"),
                                                 area_flooded_km2=("area_flooded_km2", "sum"),
                                                 cropland_flooded_km2=("cropland_flooded_km2", "sum"),
                                                 districts_reported=("admin2_code", "nunique"),
                                                 districts_affected=("population_exposed", lambda s: int((s > 0).sum())))
           .reset_index())
    risk = risk_index(eq, cfp, ctry)

    ctry = ctry.assign(flood_monitored=ctry["iso3"].isin(fl["iso3"].unique()))
    ocean = pd.DataFrame([{"iso3": "OCEAN", "country": "Open ocean", "continent": "Ocean", "region": "Open ocean",
                           "population": 0, "income_group": None, "flood_monitored": False}])
    ctry = pd.concat([ctry, ocean], ignore_index=True)

    eq_cols = ["event_id", "event_time_utc", "event_date", "latitude", "longitude", "depth_km", "depth_band", "magnitude",
               "magnitude_band", "is_significant", "place", "iso3", "location_type", "distance_to_coast_km", "network",
               "review_status", "sequence_id", "sequence_role", "zone", "h3_cell", "energy_j"]
    out = {
        "dim_country": ctry,
        "fact_earthquakes": eq[eq_cols],
        "earthquake_hotspots": hexes,
        "earthquake_regions": A.region_stats(eq, ctry),
        "earthquake_zones": A.zone_summary(eq),
        "dim_flood_period": A.flood_period_totals(fl, periods).drop(columns="start_date_in_source"),
        "fact_flood_country_period": cfp,
        "flood_districts": A.district_persistence(fl, periods).round(2),
        "risk_index": risk,
    }
    for name, df in out.items():
        if name == "fact_earthquakes":   # large and refreshed monthly: gzip with a fixed timestamp so rebuilds are identical
            df.to_csv(M / f"{name}.csv.gz", index=False, date_format="%Y-%m-%d %H:%M:%S",
                      compression={"method": "gzip", "mtime": 0})
        else:
            df.to_csv(M / f"{name}.csv", index=False, date_format="%Y-%m-%d %H:%M:%S")
        print(f"{name}: {len(df)} rows")


if __name__ == "__main__":
    run()
