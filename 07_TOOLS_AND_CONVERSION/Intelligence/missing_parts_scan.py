#!/usr/bin/env python3
"""Scan the shared SimReady GLB directory for the Phase 5 missing component groups.

Reads the file listing of the approved Hugging Face dataset (metadata only: no
model file is downloaded) and looks for file names that match the groups the
repository has no asset for yet: fasteners, AC compressor, condenser, evaporator,
blower motor, expansion valve, wiring harness, EV inverter, CVT transmission and
torque converter. Every prefix of the directory is classified as mapped (in the
acquisition plan prefix map), excluded, or unclassified, so the 296 files under
prefixes outside the mapped set are reported by name instead of being left
unaccounted for.

Candidates are listed for review only. Nothing is downloaded, no licence is
assumed per file, and no SHA-256 or geometry is recorded for a file that was
not downloaded: those fields stay null until a file is actually acquired.

Writes data/discovery/missing_parts_candidates.json. Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition" / "acquisition_plan.json"
OUT = ROOT / "data" / "discovery" / "missing_parts_candidates.json"
USER_AGENT = "Global-Automotive-3D-Assets missing-parts-scan/1.0"
TREE_URL = "https://huggingface.co/api/datasets/codepawl/simready-glb/tree/main/glb?limit=1000"
RESOLVE_BASE = "https://huggingface.co/datasets/codepawl/simready-glb/resolve/main/glb"

FASTENER_TOKENS = {"bolt", "bolts", "nut", "nuts", "washer", "washers", "screw", "screws",
                   "fastener", "fasteners", "clip", "clips", "bracket", "brackets",
                   "connector", "connectors", "rivet", "rivets", "stud", "studs",
                   "clamp", "clamps", "grommet", "grommets"}
WASHER_SYSTEM_WORDS = ("windshield", "wiper", "reservoir", "fluid", "nozzle", "washer_pump", "washer_pump")
AUTO_TOKENS = {"engine", "engines", "motor", "motors", "tire", "tires", "tyre", "tyres", "wheel", "wheels", "rim",
               "rims", "brake", "brakes", "braking", "suspension", "steering", "chassis", "bumper", "bumpers", "hood",
               "fender", "fenders", "door", "doors", "seat", "seats", "mirror", "mirrors", "headlight", "headlights",
               "taillight", "taillights", "lightbulb", "lightbulbs", "battery", "batteries", "alternator", "alternators",
               "starter", "starters", "radiator", "radiators", "hose", "hoses", "belt", "belts", "fan", "fans", "clutch",
               "gearbox", "gearboxes", "drivetrain", "axle", "axles", "differential", "shaft", "shafts", "spark",
               "injector", "injectors", "filter", "filters", "oil", "coolant", "fuel", "exhaust", "muffler", "mufflers",
               "catalytic", "sensor", "sensors", "pump", "pumps", "compressor", "compressors", "car", "cars", "vehicle",
               "vehicles", "truck", "trucks", "van", "vans", "bus", "motorcycle", "motorcycles", "scooter", "scooters",
               "windshield", "wiper", "wipers", "gasket", "gaskets", "piston", "pistons", "crankshaft", "camshaft",
               "flywheel", "valve", "valves", "turbocharger", "intercooler", "fuse", "fuses", "relay", "relays", "bulb",
               "bulbs", "seal", "seals", "socket", "sockets", "bearing", "bearings", "mount", "mounts", "bracket",
               "brackets", "bolt", "bolts", "nut", "nuts", "screw", "screws", "clamp", "clamps"}
RELATED_TOKENS = {"electric", "electronic", "charger", "jack", "ramp", "ramps", "tool", "tools", "equipment", "fluid",
                  "fluids", "container", "can", "gas", "paint", "roof", "rack", "towing", "tow", "trailer", "trailers",
                  "traffic", "highway", "street", "parking", "garage", "wash", "cleaning", "air", "heater", "cooling"}

TARGETS: list[tuple[str, str, str]] = [
    ("fasteners", "Fasteners (bolts, nuts, washers, screws, clips, brackets, connectors, rivets, studs, clamps)",
     "token in FASTENER_TOKENS unless the name is a windshield-washer system part"),
    ("ac_compressor", "AC compressor", "name has a 'compressor' token and an air/ac/condition token"),
    ("condenser", "Condenser", "name has a 'condenser' token"),
    ("evaporator", "Evaporator", "name has an 'evaporator' token"),
    ("blower_motor", "Blower motor", "name has a 'blower' token"),
    ("expansion_valve", "Expansion valve", "name has both 'expansion' and 'valve' tokens"),
    ("wiring_harness", "Wiring harness", "name has a 'harness' token, or 'wiring'/'wire' with 'harness'"),
    ("ev_inverter", "EV inverter", "name has an 'inverter' token"),
    ("cvt_transmission", "CVT transmission", "name has a 'cvt' token, or 'continuously' with 'variable'"),
    ("torque_converter", "Torque converter", "name has both 'torque' and 'converter' tokens"),
]


def fetch(url: str, timeout: int = 60) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code != 429:
                return exc.code, dict(exc.headers or {}), b""
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(4.0 * (attempt + 1))
    status = getattr(last, "code", 0) or 0
    print(f"fetch failed for {url}: {last}", file=sys.stderr)
    return status, {}, b""


def next_link(link_header: str | None, base: str) -> str | None:
    for part in (link_header or "").split(","):
        if 'rel="next"' in part:
            return urllib.parse.urljoin(base, part.split(";")[0].strip().strip("<>"))
    return None


def tokens_of(stem: str) -> set[str]:
    return set(ordered_tokens(stem))


def ordered_tokens(stem: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", stem.lower()) if t]


def matches(target_id: str, low: str, ordered: list[str]) -> bool:
    tokens = set(ordered)
    if target_id == "fasteners":
        # A fastener asset is named prefix_bolt_..., screw_..., hardware_screw_..., so the
        # fastener word must be the prefix or the first word after it; a "washer" or
        # "clamp" further into the name is usually an appliance or a medical tool
        # (equipment_parts_washer_cabinet, instrument_bone_clamp) and is not listed.
        head = set(ordered[:2])
        if not head & FASTENER_TOKENS:
            return False
        if any(word in low for word in WASHER_SYSTEM_WORDS):
            return False
        return True
    if target_id == "ac_compressor":
        return "compressor" in tokens and bool(tokens & {"air", "ac", "hvac", "condition", "conditioning"})
    if target_id == "condenser":
        return "condenser" in tokens
    if target_id == "evaporator":
        return "evaporator" in tokens
    if target_id == "blower_motor":
        return "blower" in tokens
    if target_id == "expansion_valve":
        return "expansion" in tokens and "valve" in tokens
    if target_id == "wiring_harness":
        return "harness" in tokens or (bool(tokens & {"wiring", "wire", "wires", "wireharness"}) and "harness" in low)
    if target_id == "ev_inverter":
        return "inverter" in tokens
    if target_id == "cvt_transmission":
        return "cvt" in tokens or ("continuously" in tokens and "variable" in tokens)
    if target_id == "torque_converter":
        return "torque" in tokens and "converter" in tokens
    return False


def main() -> int:
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    hf_sources = [s for s in plan.get("sources", []) if s.get("kind") == "hf_dataset" and "simready-glb" in str(s.get("dataset") or "")]
    source = next((s for s in hf_sources if s.get("id") == "nvidia-simready-car-parts"), None)
    if not source:
        print("FATAL: nvidia-simready-car-parts missing from the acquisition plan", file=sys.stderr)
        return 1
    # The plan's prefix_map keys carry the trailing underscore ("airSystem_");
    # file stems are split on "_", so both sides use the bare prefix. Every
    # enabled SimReady source in the plan contributes its prefixes and its
    # per-file id_map keys, so a file mapped by any of them counts as mapped.
    prefix_map = {str(k).lower().rstrip("_") for s in hf_sources for k in (s.get("prefix_map") or {})}
    mapped_ids = {str(k).lower() for s in hf_sources for k in (s.get("id_map") or {})}
    exclude = {str(k).lower().rstrip("_") for s in hf_sources for k in (s.get("exclude_prefixes") or [])}
    dataset_licence = source.get("license_type") or "CC-BY-4.0"

    entries: list[dict[str, Any]] = []
    url = TREE_URL
    pages = 0
    while url and pages < 20:
        status, headers, body = fetch(url)
        if status != 200:
            print(f"FATAL: Hugging Face tree listing failed with HTTP {status}", file=sys.stderr)
            return 1
        entries.extend(json.loads(body.decode("utf-8")))
        pages += 1
        url = next_link(headers.get("Link") or headers.get("link"), url)
        time.sleep(0.2)

    files = [e for e in entries if str(e.get("path", "")).lower().endswith(".glb")]
    # Ids already stored in the repository: every SimReady asset's source_url ends
    # with "#<id>" (or the id appears in download_url), so a candidate whose id is
    # already in ASSET_INDEX.json is reported as stored, not as a candidate.
    stored_ids: set[str] = set()
    index_path = ROOT / "ASSET_INDEX.json"
    if index_path.is_file():
        try:
            for asset in json.loads(index_path.read_text(encoding="utf-8")).get("assets") or []:
                for key in ("source_url", "asset_url", "local_path"):
                    text = str(asset.get(key) or "")
                    if "#" in text:
                        stored_ids.add(text.rsplit("#", 1)[-1].lower())
                    if "/" in text:
                        stored_ids.add(Path(text.split("?")[0]).stem.lower())
        except Exception:  # noqa: BLE001
            stored_ids = set()
    unclassified: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "bytes": 0, "examples": []})
    target_hits: dict[str, list[dict[str, Any]]] = {t[0]: [] for t in TARGETS}
    classification: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "bytes": 0,
        "hits": {"automotive": 0, "related": 0, "unrelated": 0}, "examples": []})
    mapped_count = excluded_count = 0
    for entry in files:
        path = str(entry.get("path", ""))
        stem = Path(path).stem
        size = int(entry.get("size") or 0)
        prefix = stem.split("_")[0].lower()
        ordered = ordered_tokens(stem)
        tokens = set(ordered)
        low = stem.lower()
        is_mapped = prefix in prefix_map or stem.lower() in mapped_ids
        is_excluded = prefix in exclude
        cls = "automotive" if tokens & AUTO_TOKENS else ("related" if tokens & RELATED_TOKENS else "unrelated")
        pref = classification[prefix]
        pref["count"] += 1
        pref["bytes"] += size
        pref["hits"][cls] += 1
        if len(pref["examples"]) < 5:
            pref["examples"].append(stem)
        if is_mapped:
            mapped_count += 1
        elif is_excluded:
            excluded_count += 1
        else:
            bucket = unclassified[prefix]
            bucket["count"] += 1
            bucket["bytes"] += size
            if len(bucket["examples"]) < 5:
                bucket["examples"].append(stem)
        for target_id, title, rule in TARGETS:
            if matches(target_id, low, ordered):
                if stem.lower() in stored_ids:
                    continue
                target_hits[target_id].append({
                    "id": stem,
                    "prefix": prefix,
                    "bytes": size,
                    "download_url": f"{RESOLVE_BASE}/{urllib.parse.quote(stem)}.glb",
                    "source_url": f"https://2dto3d.app/free-3d-models/car-parts#{stem}",
                    "dataset_licence": dataset_licence,
                    "dataset_licence_url": source.get("license_url"),
                    "file_licence_verified": False,
                    "sha256": None,
                    "geometry_validated": False,
                    "downloaded": False,
                    "prefix_in_acquisition_plan": prefix in prefix_map or stem.lower() in mapped_ids,
                    "rule": rule,
                })
    # ---------------- classification of all 2,595 SimReady files
    order = ("automotive", "related", "unrelated")
    class_totals = {"automotive": 0, "related": 0, "unrelated": 0}
    class_out = []
    for prefix, info in sorted(classification.items(), key=lambda kv: (-kv[1]["hits"]["automotive"], -kv[1]["count"], kv[0])):
        hits = info["hits"]
        for key in order:
            class_totals[key] += hits[key]
        group = max(order, key=lambda k: (hits[k], -order.index(k)))
        class_out.append({
            "prefix": prefix, "class": group, "files": info["count"], "bytes": info["bytes"],
            "automotive_files": hits["automotive"], "related_files": hits["related"],
            "unrelated_files": hits["unrelated"], "examples": info["examples"],
        })
    cls_path = ROOT / "data" / "discovery" / "nvidia_classification.json"
    cls_path.write_text(json.dumps({
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/missing_parts_scan.py",
        "note": "Keyword classification of every file in the SimReady glb/ listing. A file is 'automotive' when its name carries an automotive engineering word (engine, wheel, brake, suspension, filter, fastener ...), 'related' when it only carries a vehicle-adjacent word (charger, jack, tool, container ...), and 'unrelated' otherwise. It is a name-based triage only: nothing was downloaded or inspected, so a class does not assert a licence or a geometry.",
        "source": {"dataset": "codepawl/simready-glb", "dir": "glb", "tree_api": TREE_URL},
        "file_count": len(files),
        "totals": {**class_totals, "prefixes": len(class_out)},
        "prefixes": class_out,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    unclassified_total = sum(b["count"] for b in unclassified.values())
    unclassified_bytes = sum(b["bytes"] for b in unclassified.values())
    targets_out = []
    for target_id, title, rule in TARGETS:
        hits = sorted(target_hits[target_id], key=lambda h: (-h["bytes"], h["id"]))
        targets_out.append({
            "id": target_id,
            "title": title,
            "rule": rule,
            "candidate_count": len(hits),
            "candidates": hits[:80],
            "note": "Candidates are file names from the dataset listing only: none was downloaded, its per-file licence, SHA-256 and geometry are not verified.",
        })
    out = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/missing_parts_scan.py",
        "note": "Directory listing scan of the approved SimReady mirror. No model file is downloaded: candidates carry their source URL, dataset licence and size, and null SHA-256 / geometry until an acquisition run verifies them. A file name is never evidence of a licence, of a part number or of fitment.",
        "source": {
            "dataset": "codepawl/simready-glb",
            "dir": "glb",
            "tree_api": TREE_URL,
            "resolve_base": RESOLVE_BASE,
            "dataset_licence": dataset_licence,
            "dataset_licence_url": source.get("license_url"),
            "pages_read": pages,
        },
        "file_count": len(files),
        "mapped_prefix_count": mapped_count,
        "excluded_prefix_count": excluded_count,
        "unclassified_file_count": unclassified_total,
        "unclassified_bytes": unclassified_bytes,
        "unclassified_prefixes": [
            {"prefix": k, "count": v["count"], "bytes": v["bytes"], "examples": v["examples"]}
            for k, v in sorted(unclassified.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
        ],
        "targets": targets_out,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"missing parts scan: {len(files)} files, mapped {mapped_count}, excluded {excluded_count}, "
        f"unclassified {unclassified_total} across {len(unclassified)} prefixes"
    )
    for target in targets_out:
        print(f"  {target['id']}: {target['candidate_count']} candidate(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
