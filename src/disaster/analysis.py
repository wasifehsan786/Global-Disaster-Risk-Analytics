"""Earthquake and flood analysis on the processed tables.

Earthquakes
  * magnitude of completeness (Mc, maximum-curvature method + 0.2) and Gutenberg-Richter
    b-value (Aki maximum-likelihood) by region
  * aftershock identification with Gardner-Knopoff (1974) space-time windows
  * DBSCAN seismic zones (epicentres of M4.5+ events grouped by great-circle distance)
  * H3 hexagon hotspots and seismic energy release
Floods
  * exposure per half-month period (people are counted once per period, never summed across periods)
  * seasonality and persistence by district
"""
from __future__ import annotations

import h3
import numpy as np
import pandas as pd

from . import config

BIN = 0.1


def completeness(mags: pd.Series) -> float:
    """Maximum-curvature Mc (most frequent 0.1 bin) plus the usual +0.2 correction."""
    m = mags.dropna().round(1)
    return float(m.value_counts().idxmax()) + 0.2


def b_value(mags: pd.Series, mc: float) -> tuple[float, float, int]:
    """Aki (1965) maximum-likelihood b-value with Shi & Bolt (1982) standard error."""
    m = mags[mags >= mc - 1e-9]
    n = len(m)
    if n < 50:
        return np.nan, np.nan, n
    b = np.log10(np.e) / (m.mean() - (mc - BIN / 2))
    se = 2.3 * b ** 2 * np.sqrt(((m - m.mean()) ** 2).sum() / (n * (n - 1)))
    return round(b, 2), round(se, 2), n


def gk_window(mag: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Gardner-Knopoff distance (km) and time (days) windows."""
    dist = 10 ** (0.1238 * mag + 0.983)
    days = np.where(mag >= 6.5, 10 ** (0.032 * mag + 2.7389), 10 ** (0.5409 * mag - 0.547))
    return dist, days


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def decluster(eq: pd.DataFrame, min_mag: float) -> pd.DataFrame:
    """Label each event M>=min_mag as mainshock, aftershock or foreshock (Gardner-Knopoff).
    Largest events are processed first; events inside a larger event's window join its sequence."""
    d = eq[eq["magnitude"] >= min_mag].sort_values(["magnitude", "event_time_utc"], ascending=[False, True]).reset_index(drop=True)
    t = d["event_time_utc"].values.astype("datetime64[s]").astype(np.int64) / 86400.0
    lat, lon, mag = d["latitude"].values, d["longitude"].values, d["magnitude"].values
    dist_w, time_w = gk_window(mag)
    seq = np.full(len(d), -1)
    role = np.empty(len(d), dtype=object)
    for i in range(len(d)):
        if seq[i] != -1:
            continue
        seq[i], role[i] = i, "Mainshock"
        free = seq == -1
        dt = t - t[i]
        close = free & (np.abs(dt) <= time_w[i])
        idx = np.where(close)[0]
        if len(idx):
            km = haversine_km(lat[i], lon[i], lat[idx], lon[idx])
            hit = idx[km <= dist_w[i]]
            seq[hit] = i
            role[hit] = np.where(dt[hit] >= 0, "Aftershock", "Foreshock")
    d["sequence_id"] = d["event_id"].values[seq]
    d["sequence_role"] = role
    return d[["event_id", "sequence_id", "sequence_role"]]


def seismic_zones(eq: pd.DataFrame, min_mag: float = 4.5, eps_km: float = 75, min_events: int = 15) -> pd.DataFrame:
    """DBSCAN on great-circle distance: dense groups of M4.5+ epicentres become numbered zones,
    scattered events are labelled noise (-1). Zones are numbered by size (1 = largest)."""
    from sklearn.cluster import DBSCAN
    e = eq[eq["magnitude"] >= min_mag]
    X = np.radians(e[["latitude", "longitude"]].values)
    lab = DBSCAN(eps=eps_km / 6371, min_samples=min_events, metric="haversine", algorithm="ball_tree").fit_predict(X)
    z = pd.DataFrame({"event_id": e["event_id"].values, "zone": lab})
    # Size order with ties broken by DBSCAN label, so zone numbers never depend on sort internals
    counts = z[z["zone"] >= 0]["zone"].value_counts().rename_axis("label").reset_index(name="n")
    order = counts.sort_values(["n", "label"], ascending=[False, True], kind="stable")["label"]
    z["zone"] = z["zone"].map({old: new for new, old in enumerate(order, start=1)}).fillna(0).astype(int)
    return z


def circular_mean(lon: pd.Series) -> float:
    """Mean longitude that works across the 180th meridian (Fiji, Tonga, Aleutians)."""
    r = np.radians(lon)
    return float(np.degrees(np.arctan2(np.sin(r).mean(), np.cos(r).mean())))


def zone_summary(eq: pd.DataFrame) -> pd.DataFrame:
    z = eq[eq["zone"] > 0]
    g = z.groupby("zone").agg(events=("event_id", "size"), m5_plus=("is_significant", "sum"),
                              max_magnitude=("magnitude", "max"), latitude=("latitude", "mean"),
                              longitude=("longitude", circular_mean), iso3=("iso3", lambda s: s.mode().iat[0]),
                              first_event=("event_time_utc", "min"), last_event=("event_time_utc", "max")).reset_index()
    return g


def hex_hotspots(eq: pd.DataFrame, res: int = 3, min_mag: float = 4.5) -> pd.DataFrame:
    e = eq[eq["magnitude"] >= min_mag].copy()
    e["h3"] = [h3.latlng_to_cell(a, b, res) for a, b in zip(e["latitude"], e["longitude"])]
    e["energy_j"] = 10 ** (1.5 * e["magnitude"] + 4.8)
    g = e.groupby("h3").agg(events=("event_id", "size"), m5_plus=("is_significant", "sum"),
                            max_magnitude=("magnitude", "max"), energy_j=("energy_j", "sum"),
                            iso3=("iso3", lambda s: s.mode().iat[0])).reset_index()
    cen = [h3.cell_to_latlng(c) for c in g["h3"]]
    g["latitude"], g["longitude"] = [c[0] for c in cen], [c[1] for c in cen]
    g["energy_share_pct"] = 100 * g["energy_j"] / g["energy_j"].sum()
    g["rank"] = g["events"].rank(ascending=False, method="first").astype(int)
    return g.sort_values(["events", "h3"], ascending=[False, True], kind="stable", ignore_index=True)


def region_stats(eq: pd.DataFrame, countries: pd.DataFrame) -> pd.DataFrame:
    e = eq.merge(countries[["iso3", "region"]], on="iso3", how="left")
    e["region"] = e["region"].fillna("Open ocean")
    rows = []
    for reg, g in [("World", e)] + list(e.groupby("region")):
        mc = completeness(g["magnitude"])
        b, se, n = b_value(g["magnitude"], mc)
        rows.append({"region": reg, "events": len(g), "m5_plus": int((g["magnitude"] >= 5).sum()),
                     "max_magnitude": g["magnitude"].max(), "mc": round(mc, 1), "b_value": b, "b_se": se, "events_above_mc": n})
    return pd.DataFrame(rows).sort_values(["events", "region"], ascending=[False, True], kind="stable", ignore_index=True)


def flood_period_totals(fl: pd.DataFrame, periods: pd.DataFrame) -> pd.DataFrame:
    g = fl.groupby("period_id").agg(population_exposed=("population_exposed", "sum"),
                                    area_flooded_km2=("area_flooded_km2", "sum"),
                                    cropland_flooded_km2=("cropland_flooded_km2", "sum"),
                                    districts_affected=("population_exposed", lambda s: int((s > 0).sum())),
                                    countries_reporting=("iso3", "nunique")).reset_index()
    return periods.merge(g, on="period_id")


def district_persistence(fl: pd.DataFrame, periods: pd.DataFrame) -> pd.DataFrame:
    n = fl.groupby("iso3")["period_id"].nunique().rename("periods_reported")
    d = fl.groupby(["iso3", "admin1_name", "admin2_code", "admin2_name"]).agg(
        periods_with_exposure=("population_exposed", lambda s: int((s > 0).sum())),
        avg_exposed=("population_exposed", "mean"), peak_exposed=("population_exposed", "max"),
        avg_area_flooded_pct=("area_flooded_pct", "mean")).reset_index().merge(n, on="iso3")
    d["persistence_pct"] = 100 * d["periods_with_exposure"] / d["periods_reported"]
    return d.sort_values(["avg_exposed", "iso3", "admin2_code"], ascending=[False, True, True], kind="stable",
                         ignore_index=True)
