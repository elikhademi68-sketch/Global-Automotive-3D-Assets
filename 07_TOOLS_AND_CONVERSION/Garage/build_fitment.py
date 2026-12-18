#!/usr/bin/env python3
"""Phase 6.1: build the vehicle fitment and attachment-point system.

For every vehicle the garage can load, this builder measures the vehicle's own
GLB and writes:

  * a local coordinate system (metres, +Y up, the forward axis taken from the
    tail-light meshes when the GLB has them),
  * attachment points computed from the mesh boxes the GLB itself carries
    (wheel hubs, bumper lines, rear top, side skirts, exhaust exit, roof,
    mirrors, lights, interior),
  * a fitment verdict for every stored customization part: whether the part can
    be scaled to the attachment envelope, whether its proportions match and how
    deep it would sit inside the vehicle body box.

Honesty rules, applied in code and stated in every record:

  * an attachment point is ``computed`` (from geometry), never ``measured`` or
    ``factory``: no factory drawing, part number or tolerance is claimed;
  * ``confirmed_fitment`` is true only when a documented compatibility entry
    exists in ``data/compatibility/oem_cross_reference.json`` for that vehicle
    and part. Without it the record says ``documented_compatibility:
    none_recorded`` and ``confirmed_fitment: false``;
  * a quantized (KHR_mesh_quantization) part has no metre-scale bounds in its
    accessors, so it is recorded as ``scale_known: false`` instead of guessing.

Writes:
  data/garage/fitment/index.json
  data/garage/fitment/<vehicle_asset_id>.json
  data/garage/fitment/parts.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import garage_spec as spec  # noqa: E402
import vehicle_geometry as geo  # noqa: E402

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Garage/build_fitment.py"
GARAGE_DATA = ROOT / "data" / "garage"
FITMENT_DIR = GARAGE_DATA / "fitment"
OEM_CROSS_REFERENCE = ROOT / "data" / "compatibility" / "oem_cross_reference.json"
SEAT_TOLERANCE_M = 0.08
PROPORTION_TOLERANCE = 0.35

LIBRARY_FOR_FEATURE = {
    "wheel_replacement": "wheels",
    "tyre_replacement": "tires",
    "spoiler_installation": "spoilers",
    "bumper_replacement": "bumpers",
    "body_kit_installation": "body_kits",
    "exhaust_customization": "exhausts",
}


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def round3(values: list[float]) -> list[float]:
    return [round(float(v), 3) for v in values]


def round4(values: list[float]) -> list[float]:
    return [round(float(v), 4) for v in values]


def json_sha256(data: Any) -> str:
    return hashlib.sha256((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ geometry
def role_bounds(boxes: list[dict[str, Any]], roles: dict[str, list[str]]) -> dict[str, Any]:
    """Union bounds of the meshes each role names, from the mesh boxes."""
    by_name = {str(box["name"]): box for box in boxes if box.get("bounds")}
    out: dict[str, Any] = {}
    for role, names in roles.items():
        picked = [by_name[name]["bounds"] for name in names if name in by_name]
        merged = geo.union_bounds(picked)
        if merged is not None:
            out[role] = {"bounds": merged, "mesh_names": [n for n in names if n in by_name]}
    return out


def attachment_point(ident: str, kind: str, point: list[float], envelope: list[float],
                     basis: str, evidence: list[str]) -> dict[str, Any]:
    return {
        "id": ident,
        "kind": kind,
        "point_m": round3(point),
        "envelope_m": {"x": round(envelope[0], 3), "y": round(envelope[1], 3),
                       "z": round(envelope[2], 3)},
        "basis": basis,
        "evidence": evidence[:8],
        "confidence": "computed",
        "note": "A geometric anchor computed from the mesh boxes in the vehicle's GLB. It is not a "
                "factory fitment point and no tolerance is claimed.",
    }


def build_attachment_points(vehicle: dict[str, Any], boxes: list[dict[str, Any]]) -> dict[str, Any]:
    roles = vehicle.get("roles") or {}
    role_box = role_bounds(boxes, roles)
    everything = geo.union_bounds([box["bounds"] for box in boxes if box.get("bounds")])
    if everything is None:
        return {"coordinate_system": None, "attachment_points": [], "rear_sign": None}

    low, high = everything
    size = geo.size_of(everything)
    centre = geo.centre_of(everything)
    width, height, length = size[0], size[1], size[2]

    # The rear is the end the tail-light meshes sit on when the GLB has them.
    rear_sign = 1
    rear_basis = "no tail-light mesh names in the GLB: the rear is taken as +Z"
    if "taillight" in role_box:
        light_centre = geo.centre_of(role_box["taillight"]["bounds"])
        rear_sign = 1 if light_centre[2] >= centre[2] else -1
        rear_basis = (f"rear taken from the {len(role_box['taillight']['mesh_names'])} tail-light "
                      "mesh(es) in the GLB")
    front_sign = -rear_sign

    points: list[dict[str, Any]] = []

    # Wheel hubs: the wheel meshes grouped by side (x) and axle (front / rear).
    wheel_meshes = [box for box in boxes if box.get("bounds")
                    and str(box["name"]) in set(roles.get("wheel", []))]
    hubs: dict[str, list[list[float]]] = {}
    for box in wheel_meshes:
        hub = geo.centre_of(box["bounds"])
        box_size = geo.size_of(box["bounds"])
        axle = "F" if (hub[2] - centre[2]) * front_sign > 0 else "R"
        side = "L" if hub[0] <= centre[0] else "R"
        entry = [hub[0], hub[1], hub[2], max(box_size), min(box_size)]
        hubs.setdefault(f"wheel_{axle}{side}", []).append(entry)
    for ident, entries in sorted(hubs.items()):
        mean_hub = [sum(e[axis] for e in entries) / len(entries) for axis in range(3)]
        diameter = sum(e[3] for e in entries) / len(entries)
        thickness = sum(e[4] for e in entries) / len(entries)
        points.append(attachment_point(
            ident, "wheel_hub", mean_hub, [thickness, diameter, diameter],
            "centre and size of the wheel mesh boxes the GLB names",
            [str(box["name"]) for box in wheel_meshes]))

    def face_z(sign: float) -> float:
        return high[2] if sign > 0 else low[2]

    # Bumper lines, rear top and exhaust exit, all from the body box.
    points.append(attachment_point(
        "bumper_front", "bumper", [centre[0], low[1] + height * 0.42, face_z(front_sign)],
        [width * 0.92, height * 0.22, 0.25],
        "front face and width of the vehicle's own bounds", []))
    points.append(attachment_point(
        "bumper_rear", "bumper", [centre[0], low[1] + height * 0.42, face_z(rear_sign)],
        [width * 0.92, height * 0.22, 0.25],
        "rear face and width of the vehicle's own bounds", []))
    points.append(attachment_point(
        "spoiler_rear_top", "spoiler", [centre[0], high[1] - height * 0.06, face_z(rear_sign)],
        [width * 0.6, max(height * 0.08, 0.06), 0.30],
        "rear face and top of the vehicle's own bounds", []))
    points.append(attachment_point(
        "exhaust_rear", "exhaust", [centre[0], low[1] + height * 0.16, face_z(rear_sign)],
        [min(width * 0.3, 0.35), max(height * 0.08, 0.10), 0.30],
        "rear underside of the vehicle's own bounds", []))
    for label, sign in (("L", -1), ("R", 1)):
        points.append(attachment_point(
            f"side_skirt_{label}", "side_skirt",
            [centre[0] + sign * width * 0.5, low[1] + height * 0.18, centre[2]],
            [0.06, max(height * 0.12, 0.12), length * 0.45],
            "side face of the vehicle's own bounds", []))
    points.append(attachment_point(
        "roof", "roof", [centre[0], high[1], centre[2]],
        [width * 0.75, 0.05, length * 0.85],
        "top centre of the vehicle's own bounds", []))
    points.append(attachment_point(
        "interior_anchor", "interior", [centre[0], low[1] + height * 0.55, centre[2]],
        [width * 0.6, height * 0.3, length * 0.4],
        "centre of the vehicle's own bounds", []))

    for role, ident in (("mirror", "mirror"), ("headlight", "headlight"), ("taillight", "taillight")):
        if role not in role_box:
            continue
        box = role_box[role]
        box_low, box_high = box["bounds"]
        box_centre = geo.centre_of(box["bounds"])
        box_size = geo.size_of(box["bounds"])
        points.append(attachment_point(
            f"{ident}_pair" if len(box["mesh_names"]) > 1 else ident, ident,
            box_centre, box_size,
            f"bounds of the {len(box['mesh_names'])} {role} mesh(es) the GLB names",
            box["mesh_names"]))

    coordinate_system = {
        "units": "metres",
        "up_axis": "+Y",
        "forward_axis": "-Z" if front_sign < 0 else "+Z",
        "right_axis": "+X",
        "handedness": "right-handed (glTF 2.0)",
        "origin": "the vehicle's own origin as stored in its GLB",
        "vehicle_bounds_min_m": round3(low),
        "vehicle_bounds_max_m": round3(high),
        "ground_y_m": round3([low[1]])[0],
        "rear_sign": rear_sign,
        "rear_basis": rear_basis,
    }
    return {"coordinate_system": coordinate_system, "attachment_points": points,
            "rear_sign": rear_sign, "rear_basis": rear_basis, "bounds": (low, high)}


# --------------------------------------------------------------------- parts
def measure_part(asset: dict[str, Any]) -> dict[str, Any]:
    """Measure a stored customization part from its own GLB."""
    asset_id = str(asset.get("asset_id"))
    local_path = asset.get("local_path") or asset.get("glb")
    record: dict[str, Any] = {
        "asset_id": asset_id,
        "name": asset.get("name"),
        "glb": local_path,
        "source_url": asset.get("source_url"),
        "license": asset.get("license"),
        "triangle_count": asset.get("triangle_count"),
        "scale_known": False,
        "size_m": None,
        "bounds_note": None,
    }
    if not local_path:
        record["bounds_note"] = "no stored GLB path"
        return record
    path = ROOT / str(local_path)
    boxes = geo.mesh_boxes(path)
    merged = geo.union_bounds([box["bounds"] for box in boxes if box.get("bounds")])
    if merged is None:
        record["bounds_note"] = "the GLB carries no POSITION min/max"
        return record
    size = geo.size_of(merged)
    record["size_m"] = round4(size)
    record["bounds_min_m"] = round4(merged[0])
    record["bounds_max_m"] = round4(merged[1])
    # A KHR_mesh_quantization asset stores integer positions: the accessor bounds
    # are not metres, so its real scale is unknown until it is loaded.
    meta_path = asset.get("metadata_path")
    meta = load_json(ROOT / str(meta_path)) if meta_path else None
    extensions = ((meta or {}).get("compatibility") or {}).get("extensions_used") or []
    quantized = "KHR_mesh_quantization" in extensions
    record["scale_known"] = not quantized
    record["quantized"] = quantized
    record["bounds_note"] = (
        "Accessor bounds are KHR_mesh_quantization integers, not metres: the part has to be scaled by "
        "its measured world size after loading." if quantized
        else "Bounds read from the stored GLB's own accessor boxes.")
    return record


def fit_verdict(part: dict[str, Any], target_size: list[float],
                target_point: list[float], body_bounds: tuple[list[float], list[float]],
                toward_body_axis: int, toward_body_sign: float) -> dict[str, Any]:
    """Scale the part to the attachment envelope and check fit and interference.

    ``toward_body_sign`` is 0 when no interference check applies (a wheel sits in
    its arch by design), +1 or -1 when the body lies on that side of the anchor
    along ``toward_body_axis``.
    """
    if not part.get("scale_known") or not part.get("size_m"):
        return {
            "verdict": "scale_unknown",
            "reason": "the part's accessor bounds are not in metres (quantized), so no metric fit is "
                      "computed; the app scales it by its measured world size after loading",
            "scale": None, "interference_m": None, "proportion_delta": None,
        }
    part_size = [float(v) for v in part["size_m"]]
    if min(part_size) <= 0 or min(target_size) <= 0:
        return {"verdict": "not_evaluated", "reason": "a zero extent in the measured boxes",
                "scale": None, "interference_m": None, "proportion_delta": None}
    part_max = max(part_size)
    target_max = max(target_size)
    scale = target_max / part_max
    scaled = [value * scale for value in part_size]
    part_aspect = min(part_size) / part_max
    target_aspect = min(target_size) / target_max
    proportion_delta = round(abs(part_aspect - target_aspect), 3)

    # Interference: how far the scaled part reaches into the vehicle's body box
    # along the axis that points from the anchor towards the body.
    depth = 0.0
    if toward_body_sign:
        half = scaled[toward_body_axis] / 2
        face = target_point[toward_body_axis]
        part_near = face - half * abs(toward_body_sign)
        part_far = face + half * abs(toward_body_sign)
        body_near = body_bounds[0][toward_body_axis]
        body_far = body_bounds[1][toward_body_axis]
        overlap = min(part_far, body_far) - max(part_near, body_near)
        depth = round(max(0.0, min(overlap, scaled[toward_body_axis])), 3)

    if depth > SEAT_TOLERANCE_M:
        verdict, reason = "interference", (
            f"the scaled part would sit {depth:.3f} m inside the vehicle's body box "
            f"(the seat tolerance is {SEAT_TOLERANCE_M:.2f} m)")
    elif proportion_delta > PROPORTION_TOLERANCE:
        verdict, reason = "proportion_mismatch", (
            f"the part's proportions differ from the attachment envelope by {proportion_delta:.2f}")
    else:
        verdict, reason = "geometric_match", (
            "the scaled part fits the attachment envelope and its proportions are within "
            f"{PROPORTION_TOLERANCE:.2f} of the envelope's")
    if not toward_body_sign:
        reason += "; no interference check applies to a wheel hub"
    return {"verdict": verdict, "reason": reason, "scale": round(scale, 4),
            "scaled_size_m": round4(scaled), "interference_m": depth,
            "proportion_delta": proportion_delta,
            "confirmed_fitment": False,
            "note": "A geometric check on boxes: it is not a fitment confirmation and no OEM "
                    "dimension, bolt pattern or tolerance was used."}


# -------------------------------------------------------------------- builder
def documented_compatibility() -> dict[str, Any]:
    document = load_json(OEM_CROSS_REFERENCE) or {}
    entries = document.get("entries") or document.get("assets") or []
    return {"entries": entries if isinstance(entries, list) else [], "count": len(entries)
            if isinstance(entries, list) else 0}


def build_parts(customization: dict[str, Any]) -> tuple[dict[str, Any], dict[str, list[str]]]:
    parts: dict[str, Any] = {}
    feature_parts: dict[str, list[str]] = {}
    for library in customization.get("libraries") or []:
        category = str(library.get("category"))
        feature = str(library.get("feature"))
        ids: list[str] = []
        for option in library.get("options") or []:
            asset_id = str(option.get("asset_id"))
            if asset_id in parts:
                ids.append(asset_id)
                continue
            meta = load_json(ROOT / str(option.get("metadata_path") or ""))
            asset = dict(option)
            if isinstance(meta, dict):
                asset.setdefault("source_url", meta.get("source_url"))
                asset.setdefault("license", meta.get("license"))
            parts[asset_id] = measure_part(asset)
            ids.append(asset_id)
        feature_parts[feature] = ids
    return parts, feature_parts


def main() -> int:
    index = load_json(GARAGE_DATA / "index.json")
    vehicles_index = load_json(GARAGE_DATA / "vehicles" / "index.json") or {}
    customization = load_json(GARAGE_DATA / "customization.json") or {}
    if not isinstance(index, dict):
        print("cannot read data/garage/index.json; run build_garage.py first", file=sys.stderr)
        return 1

    parts, feature_parts = build_parts(customization)
    documented = documented_compatibility()

    summaries: list[dict[str, Any]] = []
    for summary in vehicles_index.get("vehicles") or []:
        asset_id = str(summary.get("asset_id"))
        detail = load_json(ROOT / str(summary.get("detail_path") or ""))
        if not isinstance(detail, dict) or not detail.get("local_path"):
            continue
        glb_path = ROOT / str(detail["local_path"])
        boxes = geo.mesh_boxes(glb_path)
        if not boxes:
            continue
        built = build_attachment_points(detail, boxes)
        if built.get("coordinate_system") is None:
            continue
        attachments = {row["id"]: row for row in built["attachment_points"]}
        body_low, body_high = built["bounds"]
        rear_sign = int(built["rear_sign"])

        def wheels_average() -> list[float] | None:
            wheel_points = [row for row in built["attachment_points"]
                            if row["kind"] == "wheel_hub"]
            if not wheel_points:
                return None
            return [sum(row["envelope_m"][key] for row in wheel_points) / len(wheel_points)
                    for key in ("x", "y", "z")]

        wheel_envelope = wheels_average()
        fitment: list[dict[str, Any]] = []

        def targets_for(feature: str) -> list[tuple[Any, int, float]]:
            """(anchor, axis facing the body, body direction) per attachment point."""
            wheel_hub = next((row for row in built["attachment_points"]
                              if row["kind"] == "wheel_hub"), None)
            if feature in ("wheel_replacement", "tyre_replacement"):
                return [(wheel_hub, 0, 0.0)] if wheel_hub else []
            if feature == "spoiler_installation":
                anchor = attachments.get("spoiler_rear_top")
                return [(anchor, 2, -float(rear_sign))] if anchor else []
            if feature == "bumper_replacement":
                front = attachments.get("bumper_front")
                rear = attachments.get("bumper_rear")
                rows = []
                if front:
                    rows.append((front, 2, float(rear_sign)))
                if rear:
                    rows.append((rear, 2, -float(rear_sign)))
                return rows
            if feature == "body_kit_installation":
                left = attachments.get("side_skirt_L")
                return [(left, 0, 1.0)] if left else []
            if feature == "exhaust_customization":
                anchor = attachments.get("exhaust_rear")
                return [(anchor, 2, -float(rear_sign))] if anchor else []
            return []

        for feature, library_ids in feature_parts.items():
            for asset_id_part in library_ids:
                part = parts.get(asset_id_part)
                if not part:
                    continue
                targets = targets_for(feature)
                if not targets:
                    fitment.append({
                        "feature": feature, "part_asset_id": asset_id_part,
                        "part_name": part.get("name"),
                        "attachment": None, "verdict": "no_attachment",
                        "reason": "the vehicle's GLB has no mesh of the role this feature needs",
                        "confirmed_fitment": False,
                        "documented_compatibility": "none_recorded",
                    })
                    continue
                for anchor, axis, sign in targets:
                    if feature in ("wheel_replacement", "tyre_replacement"):
                        target = wheel_envelope
                    else:
                        target = [float(anchor["envelope_m"][key]) for key in ("x", "y", "z")]
                    if not target or min(target) <= 0:
                        continue
                    verdict = fit_verdict(part, target,
                                          [float(v) for v in anchor["point_m"]],
                                          (body_low, body_high), axis, sign)
                    fitment.append({
                        "feature": feature, "part_asset_id": asset_id_part,
                        "part_name": part.get("name"),
                        "attachment": anchor["id"],
                        "verdict": verdict["verdict"],
                        "reason": verdict["reason"],
                        "scale": verdict.get("scale"),
                        "interference_m": verdict.get("interference_m"),
                        "proportion_delta": verdict.get("proportion_delta"),
                        "confirmed_fitment": False,
                        "documented_compatibility": "none_recorded",
                    })

        counts: dict[str, int] = {}
        for row in fitment:
            counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
        document = {
            "schema_version": "1.0",
            "generated_by": GENERATED_BY,
            "asset_id": asset_id,
            "name": detail.get("name"),
            "local_path": detail.get("local_path"),
            "coordinate_system": built["coordinate_system"],
            "attachment_points": built["attachment_points"],
            "documented_compatibility_entries": documented["count"],
            "fitment": fitment,
            "verdict_counts": counts,
            "documented_fitment_claimed": False,
            "note": "Attachment points and fitment verdicts computed from the vehicle's own mesh "
                    "boxes and the part's own mesh boxes. No factory fitment point, OEM dimension, "
                    "bolt pattern or tolerance is claimed: a confirmed fitment needs a documented "
                    "entry, and none is recorded yet.",
        }
        write_json(FITMENT_DIR / f"{asset_id}.json", document)
        summaries.append({
            "asset_id": asset_id,
            "name": detail.get("name"),
            "attachment_count": len(built["attachment_points"]),
            "attachment_ids": [row["id"] for row in built["attachment_points"]],
            "coordinate_system": built["coordinate_system"],
            "fitment_count": len(fitment),
            "verdict_counts": counts,
            "detail_path": rel(FITMENT_DIR / f"{asset_id}.json"),
        })

    summaries.sort(key=lambda row: (-row["attachment_count"], row["asset_id"]))
    write_json(FITMENT_DIR / "index.json", {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The vehicle fitment system: per-vehicle local coordinate systems, attachment points "
                "computed from the GLB's own mesh boxes, and geometric fitment verdicts for every "
                "stored customization part. A confirmed fitment is never claimed without documented "
                "evidence.",
        "seat_tolerance_m": SEAT_TOLERANCE_M,
        "proportion_tolerance": PROPORTION_TOLERANCE,
        "documented_compatibility_entries": documented["count"],
        "confirmed_fitment_claimed": False,
        "count": len(summaries),
        "vehicles": summaries,
    })
    write_json(FITMENT_DIR / "parts.json", {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Every stored customization part measured from its own GLB. A part stored as "
                "KHR_mesh_quantization has no metre-scale accessor bounds, so its scale is recorded "
                "as unknown instead of guessed.",
        "count": len(parts),
        "parts": [parts[key] for key in sorted(parts)],
    })

    attached = sum(row["attachment_count"] for row in summaries)
    print(f"garage fitment: {len(summaries)} vehicles, {attached} attachment points, "
          f"{len(parts)} parts measured, "
          f"{sum(1 for p in parts.values() if p.get('scale_known'))} with metre-scale bounds")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
