"""Blender toolkit for inspecting, previewing and re-exporting GLB assets.

Run inside Blender (4.x):

    blender -b --python blender_asset_toolkit.py -- \
        --input path/to/model.glb \
        --report path/to/report.json \
        --thumb path/to/preview.png [--size 512] \
        --export path/to/optimized.glb

What it reports:
  * every object name, type and vertex/triangle count;
  * material names and image texture names (helps spot missing textures);
  * world-space bounding box (Blender units, Y-up converted to Blender Z-up
    by the importer);
  * the list of objects with a separate origin/pivot (candidates for exploded
    views and part picking).

Options:
  --thumb    renders a 512 px preview PNG with EEVEE (falls back to Cycles CPU
             when EEVEE is unavailable in a headless build)
  --export   re-exports the scene to GLB with modifiers applied and textures
             included (never overwrites --input)

This script is run by hand on a workstation; the repository CI does not need
Blender.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

try:
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
except ImportError:  # Allow importing the file outside Blender for linting.
    bpy = None  # type: ignore
    Vector = None  # type: ignore


def parse_args() -> dict:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    options = {"input": None, "report": None, "thumb": None, "export": None, "size": 512}
    index = 0
    while index < len(argv):
        key = argv[index].lstrip("-")
        if key in options and index + 1 < len(argv):
            options[key] = argv[index + 1]
            index += 2
        else:
            index += 1
    options["size"] = int(options["size"])
    return options


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def inspect_scene() -> dict:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    objects = []
    materials: set[str] = set()
    textures: set[str] = set()
    world_min = [math.inf] * 3
    world_max = [-math.inf] * 3

    for obj in bpy.context.scene.objects:
        entry = {
            "name": obj.name,
            "type": obj.type,
            "parent": obj.parent.name if obj.parent else None,
            "has_separate_origin": bool(obj.parent is not None or (obj.location.length > 1e-6 if hasattr(obj.location, "length") else False)),
        }
        if obj.type == "MESH":
            evaluated = obj.evaluated_get(depsgraph)
            mesh = evaluated.to_mesh()
            mesh.calc_loop_triangles()
            entry["vertices"] = len(mesh.vertices)
            entry["triangles"] = len(mesh.loop_triangles)
            entry["materials"] = [slot.material.name for slot in obj.material_slots if slot.material]
            for material in entry["materials"]:
                materials.add(material)
            for corner in obj.bound_box:
                world = obj.matrix_world @ Vector(corner)
                for axis in range(3):
                    world_min[axis] = min(world_min[axis], world[axis])
                    world_max[axis] = max(world_max[axis], world[axis])
            evaluated.to_mesh_clear()
        objects.append(entry)

    for material in bpy.data.materials:
        if material.use_nodes and material.node_tree:
            for node in material.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image:
                    textures.add(node.image.name)

    return {
        "objects": objects,
        "object_count": len(objects),
        "mesh_count": sum(1 for o in objects if o["type"] == "MESH"),
        "triangle_count": sum(o.get("triangles", 0) for o in objects),
        "materials": sorted(materials),
        "textures": sorted(textures),
        "bounds_world": {
            "min": [round(v, 4) for v in world_min] if world_min[0] != math.inf else None,
            "max": [round(v, 4) for v in world_max] if world_max[0] != -math.inf else None,
        },
        "notes": "Bounds are in Blender world units after glTF import (Y-up → Z-up). Units of the source file are not available from the GLB.",
    }


def add_camera_and_light(bounds_min, bounds_max) -> None:
    centre = Vector(((bounds_min[0] + bounds_max[0]) / 2, (bounds_min[1] + bounds_max[1]) / 2, (bounds_min[2] + bounds_max[2]) / 2))
    size = max(bounds_max[i] - bounds_min[i] for i in range(3)) or 1.0

    camera_data = bpy.data.cameras.new("PreviewCamera")
    camera = bpy.data.objects.new("PreviewCamera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = centre + Vector((size * 1.4, -size * 1.8, size * 1.0))
    direction = centre - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera_data.lens = 50
    bpy.context.scene.camera = camera

    sun_data = bpy.data.lights.new("PreviewSun", type="SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("PreviewSun", sun_data)
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    bpy.context.scene.collection.objects.link(sun)

    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs[0].default_value = (0.05, 0.05, 0.06, 1.0)
        background.inputs[1].default_value = 1.0
    bpy.context.scene.world = world


def render_thumbnail(path: Path, size: int) -> None:
    scene = bpy.context.scene
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(path)
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        try:
            scene.render.engine = engine
            if engine == "CYCLES":
                scene.cycles.samples = 32
            bpy.ops.render.render(write_still=True)
            return
        except Exception:  # noqa: BLE001 - try the next engine
            continue
    raise RuntimeError("no usable render engine (tried EEVEE Next, EEVEE, Cycles)")


def export_glb(path: Path) -> None:
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_apply=True,
        export_yup=True,
        export_cameras=False,
        export_lights=False,
    )


def main() -> int:
    if bpy is None:
        print("This script must be run inside Blender: blender -b --python blender_asset_toolkit.py -- --input model.glb", file=sys.stderr)
        return 2
    options = parse_args()
    if not options["input"]:
        print("error: --input is required", file=sys.stderr)
        return 2
    source = Path(options["input"]).resolve()
    if not source.is_file():
        print(f"error: input not found: {source}", file=sys.stderr)
        return 2

    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(source))
    report = inspect_scene()
    report["source"] = str(source)

    bounds = report["bounds_world"]
    if options["thumb"] and bounds["min"] and bounds["max"]:
        add_camera_and_light(bounds["min"], bounds["max"])
        render_thumbnail(Path(options["thumb"]).resolve(), options["size"])
        report["thumbnail"] = options["thumb"]

    if options["export"]:
        target = Path(options["export"]).resolve()
        if target == source:
            print("error: --export would overwrite the input file", file=sys.stderr)
            return 5
        export_glb(target)
        report["exported"] = str(target)
        report["export_note"] = "Re-export for optimisation only. Keep the original file; record the relationship in metadata.json."

    if options["report"]:
        Path(options["report"]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
