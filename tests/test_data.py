"""Data checks on the processed tables. Run after the pipeline: pytest -q"""
import pandas as pd
import pytest

from disaster import config

P = config.PROCESSED


@pytest.fixture(scope="module")
def eq():
    return pd.read_parquet(P / "earthquakes.parquet")


@pytest.fixture(scope="module")
def fl():
    return pd.read_parquet(P / "floods.parquet")


@pytest.fixture(scope="module")
def periods():
    return pd.read_parquet(P / "flood_periods.parquet")


@pytest.fixture(scope="module")
def countries():
    return pd.read_parquet(P / "countries.parquet")


def test_earthquake_ids_unique(eq):
    assert eq["event_id"].is_unique


def test_every_raw_earthquake_kept(eq):
    raw = pd.read_csv(config.EARTHQUAKES_RAW, usecols=["id", "type"])
    assert len(eq) == raw.loc[raw["type"] == "earthquake", "id"].nunique()


def test_magnitude_and_depth_in_physical_range(eq):
    assert eq["magnitude"].between(config.MIN_MAGNITUDE, 10).all()
    assert eq["depth_km"].between(-10, 800).all()
    assert eq["latitude"].between(-90, 90).all() and eq["longitude"].between(-180, 180).all()


def test_every_earthquake_has_a_location_class(eq, countries):
    assert eq["iso3"].notna().all()
    assert set(eq["iso3"]) - {"OCEAN"} <= set(countries["iso3"])


def test_flood_periods_are_half_months(periods):
    days = periods["period_start"].dt.day
    assert days.isin([1, 16]).all()
    assert (periods["period_end"] >= periods["period_start"]).all()
    assert ((periods["period_end"] - periods["period_start"]).dt.days <= 15).all()


def test_flood_periods_do_not_overlap(periods):
    p = periods.sort_values("period_start")
    assert (p["period_start"].iloc[1:].values > p["period_end"].iloc[:-1].values).all()


def test_one_row_per_district_and_period(fl):
    assert not fl.duplicated(["admin2_code", "period_id"]).any()


def test_flood_values_reconcile_with_raw(fl):
    raw = pd.read_csv(config.FLOODS_RAW, usecols=["pop_exposed", "total_area_flooded_sq_km"])
    assert fl["population_exposed"].sum() == raw["pop_exposed"].sum()
    assert fl["area_flooded_km2"].sum() == pytest.approx(raw["total_area_flooded_sq_km"].sum())


def test_flood_shares_are_percentages(fl):
    assert fl["area_flooded_pct"].between(0, 100).all()
    assert fl["cropland_flooded_pct"].between(0, 100).all()
    assert (fl["cropland_flooded_km2"] <= fl["area_flooded_km2"] + 0.01).all()


def test_flood_countries_known(fl, countries):
    assert set(fl["iso3"]) <= set(countries["iso3"])
