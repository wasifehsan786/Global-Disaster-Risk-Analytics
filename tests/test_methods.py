"""Unit tests for the analysis methods on synthetic data with known answers."""
import numpy as np
import pandas as pd
import pytest

from disaster import analysis as A
from disaster.transform import fix_period_start


def test_b_value_recovers_known_slope():
    rng = np.random.default_rng(0)
    b_true, mc = 1.0, 4.0
    mags = mc - 0.05 + rng.exponential(np.log10(np.e) / b_true, 20000)
    b, se, n = A.b_value(pd.Series(np.round(mags, 1)), mc)
    assert abs(b - b_true) < 0.05 and n > 15000


def test_completeness_is_mode_plus_correction():
    mags = pd.Series([2.5] * 5 + [3.0] * 50 + [3.5] * 20)
    assert A.completeness(mags) == pytest.approx(3.2)


def test_gardner_knopoff_windows_grow_with_magnitude():
    d, t = A.gk_window(np.array([5.0, 6.0, 7.0]))
    assert (np.diff(d) > 0).all() and (np.diff(t) > 0).all()
    assert d[2] == pytest.approx(10 ** (0.1238 * 7 + 0.983))


def test_aftershock_inside_window_is_grouped():
    t0 = pd.Timestamp("2025-01-01")
    eq = pd.DataFrame({"event_id": ["main", "after", "far"],
                       "event_time_utc": [t0, t0 + pd.Timedelta(days=2), t0 + pd.Timedelta(days=2)],
                       "latitude": [0.0, 0.1, 30.0], "longitude": [0.0, 0.1, 30.0], "magnitude": [7.0, 5.0, 5.0]})
    d = A.decluster(eq, 4.5).set_index("event_id")
    assert d.loc["after", "sequence_role"] == "Aftershock" and d.loc["after", "sequence_id"] == "main"
    assert d.loc["far", "sequence_role"] == "Mainshock"


def test_haversine_one_degree_at_equator():
    assert A.haversine_km(0, 0, 0, 1) == pytest.approx(111.2, abs=0.1)


def test_circular_mean_across_dateline():
    assert abs(A.circular_mean(pd.Series([179.0, -179.0]))) == pytest.approx(180, abs=1e-6)


def test_period_start_rebuilt_from_end():
    end = pd.Series(pd.to_datetime(["2024-07-15", "2024-07-31", "2025-02-28"]))
    start = fix_period_start(end)
    assert list(start.dt.strftime("%Y-%m-%d")) == ["2024-07-01", "2024-07-16", "2025-02-16"]
