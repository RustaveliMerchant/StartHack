"""Refresh cst/assets/zurich_retail_stores.json from OpenStreetMap (Overpass API).

    python scripts/fetch_retail_stores.py [--endpoint URL]

Keeps big-chain stores (cst.retail.classify) inside the 12 Kreise of the city of Zurich.
Data © OpenStreetMap contributors, ODbL.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cst.geo import ASSETS, ZURICH_DISTRICTS, district_boundary, point_in_polygon  # noqa: E402
from cst.retail import ASSET, classify  # noqa: E402

BBOX = (47.32, 8.44, 47.44, 8.63)
QUERY = ('[out:json][timeout:120];nwr["shop"~"^(supermarket|convenience|department_store)$"]'
         f"{BBOX};out center tags;")


def district_of(lat: float, lon: float) -> int | None:
    for d in ZURICH_DISTRICTS:
        b = district_boundary(d)
        rings = b if isinstance(b[0][0], (list, tuple)) else [b]
        if any(point_in_polygon(lat, lon, ring) for ring in rings):
            return d
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default="https://overpass-api.de/api/interpreter")
    args = ap.parse_args()
    req = urllib.request.Request(args.endpoint, data=urllib.parse.urlencode({"data": QUERY}).encode(),
                                 headers={"User-Agent": "cst-last-mile-prototype"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        elements = json.load(resp)["elements"]
    rows = []
    for e in elements:
        tags = e.get("tags", {})
        kind = classify(tags)
        lat = e.get("lat", e.get("center", {}).get("lat"))
        lon = e.get("lon", e.get("center", {}).get("lon"))
        if kind is None or lat is None:
            continue
        district = district_of(lat, lon)
        if district is None:
            continue
        rows.append([f"{e['type']}/{e['id']}", tags.get("name", kind[0]), *kind,
                     round(lat, 6), round(lon, 6), district])
    rows.sort()
    out = {"source": "© OpenStreetMap contributors, ODbL (Overpass API)",
           "query": "shop=supermarket|convenience|department_store, bbox 47.32,8.44,47.44,8.63, nur Stadtkreise 1–12",
           "fetched": dt.date.today().isoformat(), "stores": rows}
    (ASSETS / ASSET).write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print(f"{len(rows)} Filialen gespeichert")


if __name__ == "__main__":
    main()
