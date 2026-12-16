"""Download the source data.

Earthquakes come from the USGS FDSN event web service (public domain).
Country boundaries come from Natural Earth (public domain).
"""
from __future__ import annotations

import io
from datetime import date

import pandas as pd
import requests

from . import config


def month_starts(start: str, end: date) -> list[date]:
    first = date.fromisoformat(start).replace(day=1)
    out = []
    d = first
    while d <= end:
        out.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def fetch_usgs(start: str = config.START_DATE, end: date | None = None,
               min_magnitude: float = config.MIN_MAGNITUDE) -> pd.DataFrame:
    """Download every event of min_magnitude and above, one month per request
    (the service caps a single request at 20,000 events)."""
    end = end or date.today()
    frames = []
    months = month_starts(start, end)
    for i, m in enumerate(months):
        nxt = months[i + 1] if i + 1 < len(months) else end
        params = {"format": "csv", "starttime": m.isoformat(), "endtime": nxt.isoformat(),
                  "minmagnitude": min_magnitude, "eventtype": "earthquake", "orderby": "time-asc"}
        r = requests.get(config.USGS_URL, params=params, timeout=120)
        r.raise_for_status()
        if r.text.strip():
            frames.append(pd.read_csv(io.StringIO(r.text)))
    df = pd.concat(frames, ignore_index=True).drop_duplicates("id")
    return df.sort_values("time", ascending=False, ignore_index=True)


def download_all() -> None:
    config.RAW.mkdir(parents=True, exist_ok=True)
    fetch_usgs().to_csv(config.EARTHQUAKES_RAW, index=False, compression="gzip")
    r = requests.get(config.BOUNDARIES_URL, timeout=120)
    r.raise_for_status()
    config.BOUNDARIES_RAW.write_bytes(r.content)


if __name__ == "__main__":
    download_all()
