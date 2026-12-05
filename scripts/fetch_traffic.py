#!/usr/bin/env python3
"""Refresh the seven-day snapshot from the City of Zürich's openly licensed annual CSVs."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cst.geo import ASSETS, ZURICH_DISTRICTS, district_boundary, point_in_polygon

DATASET = "https://data.stadt-zuerich.ch/dataset/sid_dav_verkehrszaehlung_miv_od2031"
CSV_URL = DATASET + "/download/sid_dav_verkehrszaehlung_miv_OD2031_{year}.csv"
USER_AGENT = "cst-traffic-backtest/1.0"
TIMEZONE = "Europe/Zurich"
MOTORWAY_COUNTERS = ("Z024M001", "Z024M002")
LOOKBACK_DAYS = 56


def district_at(east: float, north: float) -> int | None:
    """Assign the location to a district using the swisstopo LV95 approximation."""
    e, n = (east - 2_600_000) / 1e6, (north - 1_200_000) / 1e6
    lon = (2.6779094 + 4.728982 * e + 0.791484 * e * n + 0.1306 * e * n**2
           - 0.0436 * e**3) * 100 / 36
    lat = (16.9023892 + 3.238272 * n - 0.270978 * e**2 - 0.002528 * n**2
           - 0.0447 * e**2 * n - 0.0140 * n**3) * 100 / 36
    for district in ZURICH_DISTRICTS:
        if district == 4:
            if any(point_in_polygon(lat, lon, ring) for ring in district_boundary(district)):
                return district
        else:
            outer, *holes = district_boundary(district)
            if point_in_polygon(lat, lon, outer) and not any(
                point_in_polygon(lat, lon, hole) for hole in holes
            ):
                return district
    return None


def collect(csv_files, first: date, last: date) -> tuple[dict, dict]:
    """Collect valid measured counts by day, civil hour and directional counter."""
    counts = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    stations = {}
    first_iso, last_iso = first.isoformat(), last.isoformat()
    for file in csv_files:
        for row in csv.DictReader(file):
            stamp = row["MessungDatZeit"]
            day, hour = stamp[:10], stamp[11:13]
            if not (first_iso <= day <= last_iso and row["AnzFahrzeugeStatus"] == "Gemessen"):
                continue
            counter = row["MSID"]
            if counter not in stations:
                motorway = counter in MOTORWAY_COUNTERS
                axis = row["Achse"]
                if not motorway and (axis.startswith(("A1L", "A3W")) or "Autobahn" in row["ZSName"]):
                    continue
                try:
                    district = district_at(float(row["EKoord"]), float(row["NKoord"]))
                except ValueError:
                    continue
                if not motorway and district is None:
                    continue
                stations[counter] = {"name": row["ZSName"], "direction": row["Richtung"],
                                     "district": district, "axis": "motorway" if motorway else "city"}
            volume = float(row["AnzFahrzeuge"])
            if volume >= 0:
                counts[day][int(hour)][counter].append(volume)
    return counts, stations


def summarize_day(hours: dict, stations: dict) -> tuple[dict, set[str]] | None:
    output = {"motorway": [], "citywide": [], "districts": {str(n): [] for n in ZURICH_DISTRICTS}}
    used = set()
    for hour in range(24):
        by_counter = {counter: median(values) for counter, values in hours.get(hour, {}).items()}
        if not all(counter in by_counter for counter in MOTORWAY_COUNTERS):
            return None
        city = [(stations[counter]["district"], value) for counter, value in by_counter.items()
                if stations[counter]["axis"] == "city"]
        if not city:
            return None
        output["motorway"].append(max(by_counter[counter] for counter in MOTORWAY_COUNTERS))
        output["citywide"].append(median(value for _, value in city))
        for district, series in output["districts"].items():
            values = [value for area, value in city if area == int(district)]
            series.append(median(values) if values else None)
        used.update(by_counter)
    return output, used


def build_snapshot(counts: dict, stations: dict, last: date, *, exact: bool) -> dict:
    complete = {day: result for day, hours in counts.items()
                if (result := summarize_day(hours, stations)) is not None}
    last_sunday = last - timedelta(days=(last.weekday() + 1) % 7)
    candidates = [last]
    if not exact:
        candidates.extend(last_sunday - timedelta(weeks=i) for i in range(8))
    for end in candidates:
        dates = [(end - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
        if all(day in complete for day in dates):
            used = set().union(*(complete[day][1] for day in dates))
            return {
                "start_date": dates[0],
                "end_date": dates[-1],
                "timezone": TIMEZONE,
                "source": {
                    "name": "Stadt Zürich · DAV MIV-Verkehrszählung",
                    "url": DATASET,
                    "license": "CC0 1.0",
                    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                    "csv_urls": [CSV_URL.format(year=year) for year in sorted({d[:4] for d in dates})],
                },
                "motorway_proxy": "A1L Schwamendingen",
                "stations": {key: stations[key] for key in sorted(used)},
                "days": {day: complete[day][0] for day in dates},
            }
    raise ValueError(f"Keine vollständige Woche bis {last.isoformat()} gefunden.")


def download_years(first: date, last: date):
    for year in range(first.year, last.year + 1):
        request = Request(CSV_URL.format(year=year), headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=60) as response:
            yield io.TextIOWrapper(response, encoding="utf-8-sig", newline="")


def local_csvs(paths: list[Path]):
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as file:
            yield file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", type=date.fromisoformat, help="Last date (inclusive) of an exact week")
    parser.add_argument("--city-csv", type=Path, action="append", help="Read an existing official annual CSV")
    parser.add_argument("--output-dir", type=Path, default=ASSETS)
    args = parser.parse_args()
    last = args.end or datetime.now(ZoneInfo(TIMEZONE)).date() - timedelta(days=1)
    first = last - timedelta(days=6 if args.end else LOOKBACK_DAYS)
    try:
        csv_files = local_csvs(args.city_csv) if args.city_csv else download_years(first, last)
        counts, stations = collect(csv_files, first, last)
        snapshot = build_snapshot(counts, stations, last, exact=args.end is not None)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    target = args.output_dir / f"traffic_week_{snapshot['end_date']}.json"
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            # Keep metadata readable and each day's hourly arrays together.
            days = snapshot.pop("days")
            metadata = json.dumps(snapshot, ensure_ascii=False, indent=2).removesuffix("\n}")
            tmp.write(metadata + ',\n  "days": {\n')
            tmp.write(",\n".join(f'    "{day}": {json.dumps(values)}' for day, values in days.items()))
            tmp.write("\n  }\n}\n")
            tmp.close()
            path.replace(target)
        finally:
            path.unlink(missing_ok=True)
    print(target)


if __name__ == "__main__":
    main()
