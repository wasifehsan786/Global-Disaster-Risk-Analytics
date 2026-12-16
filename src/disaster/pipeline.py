"""Run the whole pipeline.

    python -m disaster.pipeline              # rebuild from the snapshots in data/raw
    python -m disaster.pipeline --download   # refresh earthquakes and boundaries first
"""
import argparse

from . import extract, marts, numbers, transform


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true", help="download the latest USGS earthquakes first")
    args = ap.parse_args()
    if args.download:
        extract.download_all()
    transform.run()
    marts.run()
    numbers.run()


if __name__ == "__main__":
    main()
