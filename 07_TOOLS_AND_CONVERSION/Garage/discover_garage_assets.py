#!/usr/bin/env python3
"""Discover candidate sources for garage architecture and garage equipment.

This is a discovery step only, run as its own workstream beside the vehicle asset
pipeline: it reads ``garage_discovery_sources.json`` (the approved candidate
sources), lists what each source says about its licence, and writes the
candidates that could fill a garage category the repository does not model yet.

It never downloads a file, never edits an asset and never claims a candidate is
an accepted asset: every candidate has ``accepted: false`` and the reason it is
still only a candidate. An asset becomes stored only when an acquisition saves
the GLB with its licence, source URL and SHA-256 into
``data/garage_environments`` and ``validate_garage.py`` passes on it.

Writes:
  data/garage/discovery/candidates.json
  reports/phase6/GARAGE_DISCOVERY.md
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = HERE / "garage_discovery_sources.json"
OUT_PATH = ROOT / "data" / "garage" / "discovery" / "candidates.json"
REPORT_PATH = ROOT / "reports" / "phase6" / "GARAGE_DISCOVERY.md"
GENERATED_BY = "07_TOOLS_AND_CONVERSION/Garage/discover_garage_assets.py"


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def probe(url: str | None, timeout: float = 12.0) -> dict[str, Any]:
    """HEAD a URL and record what came back. Never raises and never saves a file."""
    if not url:
        return {"checked": False, "reason": "no URL"}
    request = urllib.request.Request(url, method="HEAD",
                                     headers={"User-Agent": "aigameria-garage-discovery/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return {"checked": True, "status": response.status,
                    "reachable": 200 <= response.status < 400}
    except urllib.error.HTTPError as error:
        return {"checked": True, "status": error.code, "reachable": False,
                "reason": f"HTTP {error.code}"}
    except Exception as error:  # noqa: BLE001 - a probe failure is reported, not raised
        return {"checked": True, "reachable": False, "reason": str(error)}


def stored_categories() -> dict[str, int]:
    """How many stored garage assets each customization category already holds."""
    counts: dict[str, int] = {}
    customization = ROOT / "data" / "garage" / "customization.json"
    document = load_json(customization) or {}
    for library in document.get("libraries") or []:
        counts[str(library.get("category"))] = len(library.get("options") or [])
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Discover garage and garage-equipment sources.")
    parser.add_argument("--verify-remote", action="store_true",
                        help="HEAD each source URL and record whether it answered")
    parser.add_argument("--out", default=str(OUT_PATH), help="where to write candidates.json")
    args = parser.parse_args(argv)

    sources_doc = load_json(SOURCES)
    if not isinstance(sources_doc, dict):
        print("cannot read garage_discovery_sources.json", file=sys.stderr)
        return 1

    stored = stored_categories()
    candidates: list[dict[str, Any]] = []
    source_rows: list[dict[str, Any]] = []
    for source in sources_doc.get("sources") or []:
        remote = probe(source.get("url")) if args.verify_remote else {"checked": False}
        source_rows.append({
            "source_id": source.get("source_id"),
            "name": source.get("name"),
            "url": source.get("url"),
            "licence": source.get("licence"),
            "formats": source.get("formats") or [],
            "covers": source.get("covers") or [],
            "download_supported": bool(source.get("download_supported")),
            "remote": remote,
        })
        for category in source.get("covers") or []:
            candidates.append({
                "candidate_id": f"CANDIDATE-{source.get('source_id')}-{category}".upper(),
                "category": category,
                "source_id": source.get("source_id"),
                "source_name": source.get("name"),
                "source_url": source.get("url"),
                "licence": source.get("licence"),
                "licence_evidence": source.get("licence_evidence"),
                "formats": source.get("formats") or [],
                "download_supported": bool(source.get("download_supported")),
                "accepted": False,
                "status": "candidate",
                "stored_in_this_category": stored.get(category, 0),
                "note": source.get("note"),
                "why_not_accepted": (
                    "No GLB from this source has been downloaded, licence-checked and stored yet: "
                    "a candidate is a place to look, not an accepted asset."
                ),
            })

    document = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Candidate sources for garage architecture and garage equipment. Every candidate is "
                "unaccepted: nothing is downloaded here and no missing asset is claimed to exist.",
        "remote_checked": bool(args.verify_remote),
        "categories_needed": sources_doc.get("categories_needed") or [],
        "categories_with_stored_assets": stored,
        "source_count": len(source_rows),
        "candidate_count": len(candidates),
        "sources": source_rows,
        "candidates": candidates,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = ["# Garage asset discovery (Phase 6.0)", "",
             f"Generated by `{GENERATED_BY}`.", "",
             f"- Candidate sources inspected: **{len(source_rows)}**",
             f"- Candidates listed: **{len(candidates)}** (none accepted yet)",
             f"- Remote check run: **{bool(args.verify_remote)}**", "",
             "| Source | Licence | Formats | Covers | Download | Reachable |",
             "| --- | --- | --- | --- | --- | --- |"]
    for row in source_rows:
        remote = row["remote"]
        reachable = "not checked" if not remote.get("checked") else (
            "yes" if remote.get("reachable") else f"no ({remote.get('reason') or remote.get('status')})")
        lines.append(f"| {row['name']} | {row['licence']} | {', '.join(row['formats'])} | "
                     f"{', '.join(row['covers'])} | {row['download_supported']} | {reachable} |")
    lines += ["", "## Categories the repository does not model yet", ""]
    missing = [row for row in candidates if not row["stored_in_this_category"]]
    if missing:
        for row in missing:
            lines.append(f"- `{row['category']}` — {row['source_name']} ({row['licence']})")
    else:
        lines.append("- every listed category already has a stored asset")
    lines += ["", "## What is stored today", "",
              "The garage room shell and the equipment GLBs in "
              "`data/garage_environments/garage_equipment/` are modelled in this repository by "
              "`generate_garage_glbs.py` (accuracy class D). The customization library holds stored "
              "automotive parts from ASSET_INDEX.json. A candidate above is a source to acquire from, "
              "not an asset the repository has.", ""]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")

    print(f"garage discovery: {len(source_rows)} source(s), {len(candidates)} candidate(s), "
          f"remote_checked={bool(args.verify_remote)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
