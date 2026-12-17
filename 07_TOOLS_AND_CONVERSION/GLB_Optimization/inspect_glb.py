#!/usr/bin/env python3
"""Inspect GLB files and print a JSON report.

Examples:
    python3 inspect_glb.py 05_GLB_ASSETS/Complete_Vehicles/*/*.glb --pretty
    python3 inspect_glb.py path/to/model.glb --summary

Exit code is 0 when every file is a structurally valid GLB 2.0 container, else 1.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glb_parser import parse_glb  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect GLB/glTF binary files.")
    parser.add_argument("paths", nargs="+", help="GLB files or directories to search for *.glb")
    parser.add_argument("--pretty", action="store_true", help="indent the JSON output")
    parser.add_argument("--summary", action="store_true", help="one short line per file instead of JSON")
    args = parser.parse_args(argv)

    files: list[Path] = []
    for raw in args.paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.glb")))
        else:
            files.append(path)
    if not files:
        print("no .glb files found", file=sys.stderr)
        return 2

    reports = [parse_glb(path) for path in files]

    if args.summary:
        for report in reports:
            if report.errors:
                status = report.errors[0]
            elif report.warnings:
                status = "ok (warnings)"
            else:
                status = "ok"
            print(
                f"{report.path}: {status} | {report.size_bytes} bytes | "
                f"{report.triangles} triangles | {report.meshes} meshes | "
                f"{report.materials} materials | {report.textures} textures"
            )
    else:
        payload = [r.to_dict() for r in reports]
        print(json.dumps(payload if len(payload) > 1 else payload[0], indent=2 if args.pretty else None))
    return 0 if all(r.valid for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
