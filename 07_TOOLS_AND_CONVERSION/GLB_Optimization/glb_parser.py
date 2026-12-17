"""Pure-standard-library GLB (glTF 2.0 binary) parser and integrity checker.

Used by ``inspect_glb.py`` and ``Validation/validate_repo.py`` so the repository
can be validated on any machine and in GitHub Actions without third-party
packages. It checks the container structure, the JSON document, accessor /
bufferView references and counts meshes, triangles and bounds. It does not
validate the rendered look of a model, and it does not run the official Khronos
glTF Validator (that is a separate, optional check in CI).
"""
from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

GLB_MAGIC = b"glTF"
CHUNK_TYPE_JSON = 0x4E4F534A
CHUNK_TYPE_BIN = 0x004E4942
GITHUB_WARN_BYTES = 50 * 1024 * 1024
GITHUB_HARD_BYTES = 100 * 1024 * 1024

MODE_TRIANGLES = 4
MODE_TRIANGLE_STRIP = 5
MODE_TRIANGLE_FAN = 6


@dataclass
class GLBReport:
    path: str = ""
    valid: bool = False
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    size_bytes: int = 0
    sha256: str = ""
    gltf_version: str | None = None
    generator: str | None = None
    extensions_used: list[str] = field(default_factory=list)
    extensions_required: list[str] = field(default_factory=list)
    scenes: int = 0
    nodes: int = 0
    meshes: int = 0
    primitives: int = 0
    materials: int = 0
    textures: int = 0
    images: int = 0
    animations: int = 0
    skins: int = 0
    cameras: int = 0
    vertices: int = 0
    triangles: int = 0
    parts: list[str] = field(default_factory=list)
    bounds_min: list[float] | None = None
    bounds_max: list[float] | None = None
    external_image_uris: list[str] = field(default_factory=list)
    embedded_binary_chunk: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sha256_and_size(path: str | Path) -> tuple[str, int]:
    """Return (sha256 hex digest, size in bytes) without loading the file."""
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size


def _as_index(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def parse_glb(path: str | Path) -> GLBReport:
    """Parse and structurally validate a .glb file. Never raises for bad input."""
    file_path = Path(path)
    if not file_path.is_file():
        report = GLBReport(path=str(file_path))
        report.errors.append("file not found")
        return report
    return parse_glb_bytes(file_path.read_bytes(), str(file_path))


def parse_glb_bytes(data: bytes, label: str = "<bytes>") -> GLBReport:
    """Parse a GLB held in memory (used by the acquisition pipeline)."""
    report = GLBReport(path=label)
    report.size_bytes = len(data)
    report.sha256 = hashlib.sha256(data).hexdigest()

    if report.size_bytes > GITHUB_HARD_BYTES:
        report.errors.append(
            f"file is {report.size_bytes / 1048576:.1f} MiB; GitHub rejects blobs above 100 MiB "
            "(store it with Git LFS or external storage instead)"
        )
    elif report.size_bytes > GITHUB_WARN_BYTES:
        report.warnings.append(
            f"file is {report.size_bytes / 1048576:.1f} MiB; GitHub warns above 50 MiB "
            "(consider Git LFS)"
        )

    if len(data) < 12:
        report.errors.append("file is shorter than the 12-byte GLB header")
        return report

    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC:
        report.errors.append(f"bad GLB magic {magic!r} (expected b'glTF')")
        return report
    if version != 2:
        report.errors.append(f"unsupported GLB container version {version} (expected 2)")
        return report
    if length != len(data):
        report.errors.append(f"declared GLB length {length} != actual size {len(data)}")

    json_doc: Any = None
    bin_present = False
    offset = 12
    while offset + 8 <= len(data):
        chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        end = offset + chunk_length
        if end > len(data):
            report.errors.append("chunk length runs past the end of the file")
            break
        chunk = data[offset:end]
        offset = end
        if chunk_type == CHUNK_TYPE_JSON:
            if json_doc is not None:
                report.errors.append("file has more than one JSON chunk")
            try:
                text = chunk.decode("utf-8").rstrip("\x00 ")
                json_doc = json.loads(text) if text else {}
            except Exception as exc:  # noqa: BLE001 - report, never crash
                report.errors.append(f"JSON chunk is not valid JSON: {exc}")
        elif chunk_type == CHUNK_TYPE_BIN:
            bin_present = True
        # Unknown chunk types are skipped, as the glTF specification requires.

    if offset != len(data):
        report.warnings.append(f"{len(data) - offset} trailing byte(s) after the last chunk")
    if json_doc is None:
        report.errors.append("no JSON chunk found")
        return report
    if not isinstance(json_doc, dict):
        report.errors.append("JSON chunk root is not an object")
        return report

    report.embedded_binary_chunk = bin_present
    asset = json_doc.get("asset") if isinstance(json_doc.get("asset"), dict) else {}
    report.gltf_version = asset.get("version")
    report.generator = asset.get("generator")
    if not isinstance(report.gltf_version, str) or not report.gltf_version.startswith("2."):
        report.errors.append(
            f"asset.version is {report.gltf_version!r}; this repository only accepts glTF 2.x"
        )

    used = json_doc.get("extensionsUsed") or []
    required = json_doc.get("extensionsRequired") or []
    report.extensions_used = sorted(x for x in used if isinstance(x, str))
    report.extensions_required = sorted(x for x in required if isinstance(x, str))
    for ext in report.extensions_required:
        if ext not in report.extensions_used:
            report.warnings.append(
                f"extension {ext} is in extensionsRequired but missing from extensionsUsed"
            )

    accessors = json_doc.get("accessors") or []
    buffer_views = json_doc.get("bufferViews") or []
    meshes = json_doc.get("meshes") or []
    images = json_doc.get("images") or []

    def accessor_count(index: Any) -> int | None:
        idx = _as_index(index)
        if idx is None or not (0 <= idx < len(accessors)):
            return None
        count = accessors[idx].get("count")
        return int(count) if isinstance(count, int) else None

    report.scenes = len(json_doc.get("scenes") or [])
    report.nodes = len(json_doc.get("nodes") or [])
    report.meshes = len(meshes)
    report.materials = len(json_doc.get("materials") or [])
    report.textures = len(json_doc.get("textures") or [])
    report.images = len(images)
    report.animations = len(json_doc.get("animations") or [])
    report.skins = len(json_doc.get("skins") or [])
    report.cameras = len(json_doc.get("cameras") or [])

    for index, image in enumerate(images):
        uri = image.get("uri") if isinstance(image, dict) else None
        if isinstance(uri, str) and not uri.startswith("data:"):
            report.external_image_uris.append(uri)
    if report.external_image_uris:
        report.warnings.append(
            f"{len(report.external_image_uris)} image(s) use external URIs; the GLB is not self-contained"
        )

    for buf in json_doc.get("buffers") or []:
        if isinstance(buf, dict) and not buf.get("uri") and not bin_present:
            report.errors.append("a buffer has no uri but the file has no BIN chunk")

    bounds_min: list[float] | None = None
    bounds_max: list[float] | None = None

    for mesh_index, mesh in enumerate(meshes):
        if not isinstance(mesh, dict):
            continue
        mesh_name = mesh.get("name") if isinstance(mesh.get("name"), str) else f"mesh_{mesh_index}"
        if len(report.parts) < 200:
            report.parts.append(mesh_name)
        for primitive in mesh.get("primitives") or []:
            if not isinstance(primitive, dict):
                continue
            report.primitives += 1
            attributes = primitive.get("attributes") if isinstance(primitive.get("attributes"), dict) else {}
            position_index = attributes.get("POSITION")
            position_count = accessor_count(position_index) or 0
            if position_index is None:
                report.warnings.append(f"mesh {mesh_name!r} has a primitive without POSITION")
            report.vertices += position_count

            indices = primitive.get("indices")
            element_count = accessor_count(indices) if indices is not None else position_count
            if element_count is None:
                report.errors.append(f"mesh {mesh_name!r} references accessor {indices!r} which does not exist")
                element_count = 0

            mode = primitive.get("mode", MODE_TRIANGLES)
            if mode == MODE_TRIANGLES:
                report.triangles += element_count // 3
            elif mode in (MODE_TRIANGLE_STRIP, MODE_TRIANGLE_FAN):
                report.triangles += max(element_count - 2, 0)

            pos_idx = _as_index(position_index)
            if pos_idx is not None and 0 <= pos_idx < len(accessors):
                acc = accessors[pos_idx]
                lo, hi = acc.get("min"), acc.get("max")
                if (
                    isinstance(lo, list)
                    and isinstance(hi, list)
                    and len(lo) >= 3
                    and len(hi) >= 3
                ):
                    lo3 = [float(v) for v in lo[:3]]
                    hi3 = [float(v) for v in hi[:3]]
                    bounds_min = lo3 if bounds_min is None else [min(a, b) for a, b in zip(bounds_min, lo3)]
                    bounds_max = hi3 if bounds_max is None else [max(a, b) for a, b in zip(bounds_max, hi3)]

    report.bounds_min = bounds_min
    report.bounds_max = bounds_max

    for accessor_index, accessor in enumerate(accessors):
        if not isinstance(accessor, dict):
            continue
        bv = accessor.get("bufferView")
        if bv is not None and not (0 <= int(bv) < len(buffer_views)):
            report.errors.append(f"accessor {accessor_index} references missing bufferView {bv}")

    if not meshes:
        report.warnings.append("file contains no meshes")

    report.valid = not report.errors
    return report


def summarise(report: GLBReport) -> dict[str, Any]:
    """Compact dict stored inside asset metadata.json as ``glb_report``."""
    return {
        "valid": report.valid,
        "validation": "valid" if report.valid and not report.warnings else ("valid_with_warnings" if report.valid else "invalid"),
        "errors": report.errors,
        "warnings": report.warnings,
        "gltf_version": report.gltf_version,
        "generator": report.generator,
        "size_bytes": report.size_bytes,
        "sha256": report.sha256,
        "extensions_used": report.extensions_used,
        "extensions_required": report.extensions_required,
        "scenes": report.scenes,
        "nodes": report.nodes,
        "meshes": report.meshes,
        "primitives": report.primitives,
        "materials": report.materials,
        "textures": report.textures,
        "images": report.images,
        "animations": report.animations,
        "cameras": report.cameras,
        "vertices": report.vertices,
        "triangles": report.triangles,
        "mesh_names": report.parts,
        "bounds_min": report.bounds_min,
        "bounds_max": report.bounds_max,
    }
