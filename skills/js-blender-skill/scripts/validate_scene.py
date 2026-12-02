"""Structural scene checks. Passing does not mean a scene looks or moves correctly."""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_common import absolute_path, external_resources, script_args, source_record, utc_now, write_json


def validate(bpy, require_camera=False, require_mesh=False, strict_resources=False):
    scene = bpy.context.scene
    errors, warnings = [], []

    def record(target, code, message, object_name=None):
        target.append({"code": code, "message": message, "object": object_name})

    if not scene.camera or scene.camera.type != "CAMERA" or scene.camera.name not in scene.objects:
        record(errors if require_camera else warnings, "active_camera_missing", "No valid active render camera in the current scene.")
    visible_meshes = [obj for obj in scene.objects if obj.type == "MESH" and not obj.hide_render]
    if require_mesh and not visible_meshes:
        record(errors, "renderable_mesh_missing", "No mesh with hide_render disabled in the current scene.")
    if scene.frame_end < scene.frame_start:
        record(errors, "frame_range_invalid", "End frame precedes start frame.")
    if scene.render.fps <= 0 or scene.render.fps_base <= 0:
        record(errors, "fps_invalid", "Frame rate must be positive.")
    for obj in scene.objects:
        if not all(math.isfinite(value) for row in obj.matrix_world for value in row):
            record(errors, "transform_nonfinite", "Object transform contains NaN or infinity.", obj.name)
        if any(abs(value) < 1e-9 for value in obj.scale):
            record(warnings, "zero_scale", "Object has a nearly zero scale component.", obj.name)
        if obj.type == "MESH":
            if not len(obj.data.vertices):
                record(warnings, "empty_mesh", "Mesh has no vertices.", obj.name)
            if any(not all(math.isfinite(value) for value in vertex.co) for vertex in obj.data.vertices):
                record(errors, "geometry_nonfinite", "Mesh coordinates contain NaN or infinity.", obj.name)
            if not obj.hide_render and not obj.material_slots:
                record(warnings, "material_missing", "Visible mesh has no assigned material.", obj.name)
            if any(item.type in {"CLOTH", "FLUID", "SOFT_BODY", "PARTICLE_SYSTEM"} for item in obj.modifiers):
                record(warnings, "simulation_cache_unverified", "Check simulation cache and frame continuity separately.", obj.name)
        for constraint in obj.constraints:
            if hasattr(constraint, "target") and constraint.target is None and constraint.type not in {"LIMIT_LOCATION", "LIMIT_ROTATION", "LIMIT_SCALE"}:
                record(warnings, "constraint_target_missing", "Constraint target is empty; verify whether intentional.", obj.name)
    resources = external_resources(bpy)
    for resource in resources:
        if resource["status"] == "missing":
            record(errors if strict_resources else warnings, "resource_missing",
                   "Missing external resource: " + resource["resolved_path"], resource["name"])
        elif resource["status"] == "unverified_tiles":
            record(warnings, "tiled_resource_unverified", "Check all referenced UDIM tiles explicitly.", resource["name"])
    return {"schema_version": 1, "kind": "scene-validation", "observed_at": utc_now(),
            "blender_version": bpy.app.version_string, "source": source_record(bpy),
            "scene": scene.name, "passed": not errors, "errors": errors, "warnings": warnings,
            "external_resources": resources,
            "checked": ["active camera", "requested mesh presence", "frame range", "frame rate",
                        "finite object transforms", "finite mesh coordinates", "stored resource paths"],
            "not_checked": ["aesthetic quality", "collisions or foot sliding", "topology suitability",
                            "all sequence frames or caches", "faithfulness to visual references"],
            "options": {"require_camera": require_camera, "require_mesh": require_mesh,
                        "strict_resources": strict_resources}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Absolute JSON report path")
    parser.add_argument("--require-camera", action="store_true")
    parser.add_argument("--require-mesh", action="store_true")
    parser.add_argument("--strict-resources", action="store_true")
    args = parser.parse_args(script_args())
    output = absolute_path(args.output)
    if output.suffix.lower() != ".json":
        raise ValueError("--output must name a .json report")
    import bpy
    report = validate(bpy, args.require_camera, args.require_mesh, args.strict_resources)
    write_json(output, report)
    print("JS_BLENDER_VALIDATE=" + str(output))
    if not report["passed"]:
        raise RuntimeError("Structural validation failed; see " + str(output))


if __name__ == "__main__":
    main()
