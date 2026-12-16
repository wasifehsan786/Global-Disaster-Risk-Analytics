"""Paths and settings shared by the pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
MARTS = ROOT / "data" / "marts"

EARTHQUAKES_RAW = RAW / "earthquakes_usgs.csv.gz"
FLOODS_RAW = RAW / "flood_exposure.csv.gz"
BOUNDARIES_RAW = RAW / "ne_50m_admin_0_countries.geojson"

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
BOUNDARIES_URL = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
                  "master/geojson/ne_50m_admin_0_countries.geojson")

START_DATE = "2024-01-01"
MIN_MAGNITUDE = 2.5          # USGS catalogue threshold used for the download
SIGNIFICANT_MAGNITUDE = 5.0  # "significant" in this project: M5.0 and above
OFFSHORE_KM = 200            # offshore quakes within this distance are assigned to the nearest country
EQUAL_EARTH = "EPSG:8857"    # equal-area projection for distances and areas
