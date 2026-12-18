"""Tests for the in-repository glTF to GLB packer (Acquisition/gltf_to_glb.py).

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import base64
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition"))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))

from gltf_to_glb import pack_gltf  # noqa: E402
from glb_parser import parse_glb_bytes  # noqa: E402

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def tiny_gltf() -> tuple[bytes, bytes]:
    """A minimal .gltf (one triangle, one image) and the buffer bytes it uses."""
    positions = struct.pack("<9f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
    indices = struct.pack("<3H", 0, 1, 2)
    buffer = positions + indices
    document = {
        "asset": {"version": "2.0", "generator": "test"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "triangle"}],
        "meshes": [{
            "name": "triangle",
            "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}],
        }],
        "materials": [{
            "name": "material",
            "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}},
        }],
        "textures": [{"source": 0}],
        "images": [{"mimeType": "image/png", "uri": "textures/base.png"}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
             "min": [0.0, 0.0, 0.0], "max": [1.0, 1.0, 0.0]},
            {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(positions)},
            {"buffer": 0, "byteOffset": len(positions), "byteLength": len(indices)},
        ],
        "buffers": [{"byteLength": len(buffer), "uri": "triangle.bin"}],
    }
    return json.dumps(document).encode("utf-8"), buffer


class GltfToGlbTest(unittest.TestCase):
    def setUp(self) -> None:
        self.gltf_bytes, self.buffer = tiny_gltf()
        self.requested: list[str] = []

        def resolve(uri: str) -> tuple[bytes, str | None]:
            self.requested.append(uri)
            if uri == "triangle.bin":
                return self.buffer, None
            if uri == "textures/base.png":
                return PNG_BYTES, "image/png"
            raise ValueError(f"unexpected uri {uri!r}")

        self.resolve = resolve

    def json_chunk(self, glb: bytes) -> dict:
        length, kind = struct.unpack_from("<II", glb, 12)
        self.assertEqual(kind, 0x4E4F534A)
        return json.loads(glb[20:20 + length].decode("utf-8").rstrip(" "))

    def test_the_packed_file_is_a_valid_self_contained_glb(self) -> None:
        glb = pack_gltf(self.gltf_bytes, self.resolve)
        report = parse_glb_bytes(glb, "packed")
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.external_image_uris, [])
        self.assertEqual(report.images, 1)
        self.assertEqual(report.meshes, 1)
        self.assertEqual(report.triangles, 1)
        self.assertEqual(glb[:4], b"glTF")
        total = struct.unpack_from("<I", glb, 8)[0]
        self.assertEqual(total, len(glb))

    def test_buffers_and_images_are_embedded_and_no_uri_remains(self) -> None:
        document = self.json_chunk(pack_gltf(self.gltf_bytes, self.resolve))
        self.assertEqual(len(document["buffers"]), 1)
        self.assertNotIn("uri", document["buffers"][0])
        self.assertNotIn("uri", document["images"][0])
        self.assertIn("bufferView", document["images"][0])
        self.assertEqual(document["images"][0]["mimeType"], "image/png")
        for view in document["bufferViews"]:
            self.assertEqual(view["buffer"], 0)
        self.assertEqual(document["nodes"][0]["name"], "triangle")

    def test_every_chunk_is_padded_to_four_bytes(self) -> None:
        glb = pack_gltf(self.gltf_bytes, self.resolve)
        length, _kind = struct.unpack_from("<II", glb, 12)
        self.assertEqual(length % 4, 0)
        bin_offset = 20 + length
        bin_length, bin_kind = struct.unpack_from("<II", glb, bin_offset)
        self.assertEqual(bin_kind, 0x004E4942)
        self.assertEqual(bin_length % 4, 0)

    def test_jpeg_data_uri_image_is_decoded_and_typed(self) -> None:
        jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 8
        document = json.loads(self.gltf_bytes.decode("utf-8"))
        document["images"] = [{
            "uri": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii"),
        }]
        glb = pack_gltf(json.dumps(document).encode("utf-8"), self.resolve)
        packed = self.json_chunk(glb)
        self.assertEqual(packed["images"][0]["mimeType"], "image/jpeg")
        self.assertNotIn("uri", packed["images"][0])
        self.assertTrue(parse_glb_bytes(glb, "packed").valid)

    def test_a_short_buffer_is_refused(self) -> None:
        document = json.loads(self.gltf_bytes.decode("utf-8"))
        document["buffers"][0]["byteLength"] = len(self.buffer) + 64
        with self.assertRaises(ValueError):
            pack_gltf(json.dumps(document).encode("utf-8"), self.resolve)

    def test_a_bundle_above_the_cap_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            pack_gltf(self.gltf_bytes, self.resolve, max_bytes=64)

    def test_an_image_with_no_mime_and_no_magic_is_refused(self) -> None:
        document = json.loads(self.gltf_bytes.decode("utf-8"))
        document["images"] = [{"uri": "textures/base.png"}]

        def resolve(uri: str) -> tuple[bytes, str | None]:
            if uri == "triangle.bin":
                return self.buffer, None
            return b"not an image", None

        with self.assertRaises(ValueError):
            pack_gltf(json.dumps(document).encode("utf-8"), resolve)


if __name__ == "__main__":
    unittest.main()
