#!/usr/bin/env python3
"""Pack a glTF 2.0 bundle (.gltf + external buffers and images) into one GLB.

Standard library only.  A .gltf that Poly Haven (and most exporters) publish is
a small JSON file plus a .bin buffer and separate texture files; this packer
turns that bundle into one self-contained binary glTF:

  * every buffer is read (from a data: URI or through the caller's resolver)
    and concatenated into the single BIN chunk a GLB can hold; bufferView
    byteOffsets are shifted by the base offset of the buffer they belong to and
    every bufferView is re-pointed at buffer 0;
  * every image that carries a uri is stored inside the BIN chunk as a
    bufferView and the uri is removed, so the GLB has no external reference.
    Two images that name the same uri share one bufferView;
  * the JSON chunk is padded with spaces and the BIN chunk with zeros to a
    4-byte boundary, as glTF 2.0 section 4.4.2 requires.

Nothing else is changed: no node, mesh, material, texture, accessor or name is
added, removed or rewritten.  A bundle that cannot be packed raises ValueError.
"""
from __future__ import annotations

import base64
import json
import struct
import urllib.parse
from typing import Callable

JSON_CHUNK_TYPE = 0x4E4F534A
BIN_CHUNK_TYPE = 0x004E4942
MIME_BY_MAGIC = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"RIFF", "image/webp"),
)

# resolve(uri) -> (bytes, content_type or None)
Resolver = Callable[[str], "tuple[bytes, str | None]"]


def _pad(data: bytes, fill: bytes) -> bytes:
    remainder = len(data) % 4
    return data if remainder == 0 else data + fill * (4 - remainder)


def _mime_type(data: bytes, content_type: str | None) -> str:
    for magic, mime in MIME_BY_MAGIC:
        if data.startswith(magic):
            return mime
    if isinstance(content_type, str) and content_type.lower().startswith("image/"):
        return content_type.lower()
    raise ValueError("image MIME type unknown: no magic-byte match and no image Content-Type")


def _read_uri(uri: str, resolve: Resolver) -> tuple[bytes, str | None]:
    """Return (bytes, content_type) for a data: URI or a relative uri."""
    if uri.startswith("data:"):
        header, _, payload = uri.partition(",")
        mime = header[5:].split(";")[0].strip() or None
        if ";base64" in header:
            return base64.b64decode(payload), mime
        return urllib.parse.unquote_to_bytes(payload), mime
    data, content_type = resolve(uri)
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise ValueError(f"resolver returned no data for {uri!r}")
    return bytes(data), content_type


def pack_gltf(gltf_bytes: bytes, resolve: Resolver, max_bytes: int | None = None) -> bytes:
    """Pack one .gltf JSON and everything it references into a GLB."""
    try:
        document = json.loads(gltf_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"the .gltf is not valid JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise ValueError("the glTF JSON root is not an object")

    bin_chunk = bytearray()
    buffers = document.get("buffers") or []
    base_offsets: list[int] = []
    for index, buffer in enumerate(buffers):
        if not isinstance(buffer, dict):
            raise ValueError(f"buffer {index} is not an object")
        uri = buffer.get("uri")
        if not isinstance(uri, str) or not uri:
            raise ValueError(f"buffer {index} has no uri: only external buffers can be packed")
        data, _content_type = _read_uri(uri, resolve)
        expected = int(buffer.get("byteLength") or 0)
        if expected and len(data) < expected:
            raise ValueError(f"buffer {index} is {len(data)} bytes, shorter than its byteLength {expected}")
        base_offsets.append(len(bin_chunk))
        bin_chunk.extend(data)
        bin_chunk.extend(b"\x00" * ((4 - len(bin_chunk) % 4) % 4))
        del buffer["uri"]

    views = document.setdefault("bufferViews", [])
    if not isinstance(views, list):
        raise ValueError("bufferViews is not a list")
    if len(buffers) > 1:
        for view in views:
            which = int(view.get("buffer") or 0)
            if which < len(base_offsets) and base_offsets[which]:
                view["byteOffset"] = int(view.get("byteOffset") or 0) + base_offsets[which]
    for view in views:
        view["buffer"] = 0

    shared: dict[str, int] = {}
    shared_mime: dict[str, str] = {}
    for image in document.get("images") or []:
        if not isinstance(image, dict):
            continue
        uri = image.get("uri")
        if not isinstance(uri, str) or not uri:
            continue  # already a bufferView, or an image with no data
        if uri in shared:
            image["bufferView"] = shared[uri]
            image["mimeType"] = image.get("mimeType") or shared_mime[uri]
            image.pop("uri", None)
            continue
        data, content_type = _read_uri(uri, resolve)
        bin_chunk.extend(b"\x00" * ((4 - len(bin_chunk) % 4) % 4))
        views.append({"buffer": 0, "byteOffset": len(bin_chunk), "byteLength": len(data)})
        bin_chunk.extend(data)
        mime = _mime_type(data, content_type)
        shared[uri] = len(views) - 1
        shared_mime[uri] = mime
        image["bufferView"] = shared[uri]
        image["mimeType"] = image.get("mimeType") or mime
        image.pop("uri", None)

    if buffers:
        buffers[:] = [{"byteLength": len(bin_chunk)}]
        document["buffers"] = buffers
    else:
        document.pop("buffers", None)
    if not views:
        document.pop("bufferViews", None)

    json_chunk = _pad(json.dumps(document, separators=(",", ":"), ensure_ascii=False).encode("utf-8"), b" ")
    bin_bytes = _pad(bytes(bin_chunk), b"\x00")
    total = 12 + 8 + len(json_chunk) + ((8 + len(bin_bytes)) if bin_bytes else 0)
    if max_bytes is not None and total > max_bytes:
        raise ValueError(f"the packed GLB would be {total} bytes, above the {max_bytes}-byte cap")
    out = bytearray()
    out.extend(b"glTF")
    out.extend(struct.pack("<II", 2, total))
    out.extend(struct.pack("<II", len(json_chunk), JSON_CHUNK_TYPE))
    out.extend(json_chunk)
    if bin_bytes:
        out.extend(struct.pack("<II", len(bin_bytes), BIN_CHUNK_TYPE))
        out.extend(bin_bytes)
    return bytes(out)


if __name__ == "__main__":  # pragma: no cover - tiny manual check
    import sys

    if len(sys.argv) != 3:
        raise SystemExit("usage: gltf_to_glb.py INPUT.gltf OUTPUT.glb  (local files, same folder)")
    from pathlib import Path

    source = Path(sys.argv[1])
    base = source.parent

    def local_resolver(uri: str) -> tuple[bytes, str | None]:
        return (base / urllib.parse.unquote(uri)).read_bytes(), None

    Path(sys.argv[2]).write_bytes(pack_gltf(source.read_bytes(), local_resolver))
