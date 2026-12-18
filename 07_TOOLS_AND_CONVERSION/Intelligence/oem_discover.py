#!/usr/bin/env python3
"""Discover vehicle reference evidence from the public NHTSA vPIC API.

NHTSA vPIC (Vehicle Product Information Catalog) is a free public API of the
United States National Highway Traffic Safety Administration. Government works are
not subject to copyright in the United States, so the responses can be recorded as
reference evidence. vPIC publishes makes, models, model years, engine and body
class variables; it does NOT publish OEM part numbers or fitment of a part to a
vehicle, so nothing here promotes an asset above compatibility state C.
It is re-run whenever the vehicle records change (see the workflow paths).

For every stored vehicle record with a numeric model year, this script asks vPIC
whether that make and model/year is listed and records the exact answer with the
request URL, the request date and the matching vPIC model ids. When the API is
unreachable the record is written with listed null and the error text, never
guessed. Writes data/compatibility/vehicle_reference_evidence.json.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VEHICLES = ROOT / "data" / "vehicles" / "index.json"
OUT = ROOT / "data" / "compatibility" / "vehicle_reference_evidence.json"
API = "https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMakeYear/make/{make}/modelyear/{year}?format=json"
MAKES = {"Mercedes-Benz": "Mercedes-Benz", "BMW": "BMW", "Toyota": "Toyota", "Hyundai": "Hyundai",
         "Kia": "Kia", "Porsche": "Porsche", "Tesla": "Tesla", "Peugeot": "Peugeot"}


def get_json(url: str, timeout: int = 45) -> tuple[int, Any, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "AIGAMERIA oem discovery/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8")), ""
    except urllib.error.HTTPError as exc:
        return exc.code, None, f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return 0, None, str(exc)


def main() -> int:
    index = json.loads(VEHICLES.read_text(encoding="utf-8")) if VEHICLES.is_file() else {}
    records = []
    for entry in index.get("vehicles") or []:
        path = ROOT / str(entry.get("path") or "")
        if not path.is_file():
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        year = record.get("model_year")
        year = int(year) if isinstance(year, (int, str)) and str(year).isdigit() else None
        make = MAKES.get(str(record.get("manufacturer_name") or ""))
        if year is None or make is None:
            records.append({
                "vehicle_id": record.get("vehicle_id"), "make": make, "model": record.get("model"),
                "model_year": record.get("model_year"), "listed": None,
                "note": "No numeric model year or no vPIC make mapping; not queried.",
                "source": "NHTSA vPIC", "source_url": None, "retrieved_utc": None,
            })
            continue
        url = API.format(make=urllib.parse.quote(make), year=year)
        status, body, error = get_json(url)
        matches = []
        if status == 200 and isinstance(body, dict):
            for item in (body.get("Results") or []):
                name = str(item.get("Model_Name") or "")
                wanted = str(record.get("model") or "")
                if name.strip().lower() == wanted.strip().lower():
                    matches.append({"model_name": name, "model_id": item.get("Model_ID"), "make_id": item.get("Make_ID")})
        records.append({
            "vehicle_id": record.get("vehicle_id"),
            "make": make,
            "model": record.get("model"),
            "model_year": year,
            "listed": (len(matches) > 0) if status == 200 else None,
            "http_status": status,
            "error": error or None,
            "matches": matches,
            "source": "NHTSA vPIC (GetModelsForMakeYear)",
            "source_url": url,
            "retrieved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "licence": "U.S. Government work (NHTSA vPIC public API), not subject to copyright in the United States",
            "state": "B (secondary source-supported vehicle reference) only if listed; never an OEM part number; assets stay compatibility state C",
        })
        time.sleep(1.0)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/oem_discover.py",
        "note": "Vehicle reference evidence from the public NHTSA vPIC API. A listed model/year confirms the vehicle identity only; vPIC publishes no OEM part number and no part-to-vehicle fitment, so no asset is promoted above compatibility state C.",
        "source": {"name": "NHTSA vPIC", "url": "https://vpic.nhtsa.dot.gov/api/", "licence": "U.S. Government work, not subject to copyright in the United States"},
        "count": len(records),
        "listed_count": sum(1 for r in records if r.get("listed") is True),
        "unlisted_count": sum(1 for r in records if r.get("listed") is False),
        "unqueried_count": sum(1 for r in records if r.get("listed") is None),
        "records": records,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"oem discovery: {len(records)} vehicles queried, listed {sum(1 for r in records if r.get('listed') is True)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
