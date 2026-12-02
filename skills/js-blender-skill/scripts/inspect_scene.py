"""Inspect a .blend without saving or altering its scene. Run inside Blender."""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_common import absolute_path, external_resources, script_args, source_record, utc_now, write_json


def collect(bpy):
    scene = bpy.context.scene
    objects = []
    for obj in scene.objects:
        entry = {"name": obj.name, "type": obj.type, "parent": obj.parent.name if obj.parent else None,
                 "location": list(obj.location), "rotation_euler": list(obj.rotation_euler),
                 "scale": list(obj.scale), "dimensions": list(obj.dimensions),
                 "hide_render": obj.hide_render,
                 "materials": [slot.material.name if slot.material else None for slot in obj.material_slots],
                 "modifiers": [{"name": item.name, "type": item.type, "show_render": item.show_render} for item in obj.modifiers]}
        if obj.type == "MESH":
            entry["mesh"] = {"vertices": len(obj.data.vertices), "edges": len(obj.data.edges),
                             "polygons": len(obj.data.polygons), "uv_layers": len(obj.data.uv_layers)}
        if obj.animation_data:
            action = obj.animation_data.action
            entry["animation"] = {"action": action.name if action else None,
                                  "nla_tracks": len(obj.animation_data.nla_tracks),
                                  "drivers": len(obj.animation_data.drivers)}
        objects.append(entry)
    cameras = [{"name": obj.name, "type": obj.data.type, "lens_mm": obj.data.lens,
                "clip_start": obj.data.clip_start, "clip_end": obj.data.clip_end,
                "active": obj == scene.camera} for obj in scene.objects if obj.type == "CAMERA"]
    materials = [{"name": item.name, "uses_nodes": item.use_nodes,
                  "node_count": len(item.node_tree.nodes) if item.node_tree else 0}
                 for item in bpy.data.materials]
    return {"schema_version": 1, "kind": "scene-inspection", "observed_at": utc_now(),
            "blender_version": bpy.app.version_string, "source": source_record(bpy),
            "scene": scene.name, "scenes": [item.name for item in bpy.data.scenes],
            "counts": {"objects": len(objects), "by_type": dict(Counter(obj.type for obj in scene.objects)),
                       "materials_in_file": len(materials)},
            "render": {"engine": scene.render.engine,
                       "resolution": [scene.render.resolution_x, scene.render.resolution_y],
                       "resolution_percentage": scene.render.resolution_percentage,
                       "fps": scene.render.fps / scene.render.fps_base,
                       "frame_start": scene.frame_start, "frame_end": scene.frame_end,
                       "frame_current": scene.frame_current, "output": scene.render.filepath},
            "cameras": cameras, "objects": objects, "materials": materials,
            "external_resources": external_resources(bpy),
            "limits": ["Inspection is structural; no aesthetic or motion quality judgment is made.",
                       "Sequence, tiled textures and simulation caches require task-specific checks."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Absolute JSON report path")
    args = parser.parse_args(script_args())
    output = absolute_path(args.output)
    if output.suffix.lower() != ".json":
        raise ValueError("--output must name a .json report")
    import bpy
    write_json(output, collect(bpy))
    print("JS_BLENDER_INSPECT=" + str(output))


if __name__ == "__main__":
    main()
