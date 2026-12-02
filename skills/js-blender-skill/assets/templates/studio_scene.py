"""Rebuild a small procedural kinetic sculpture. Use a fresh --factory-startup process.

Example:
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python studio_scene.py -- --output /absolute/project/scenes/studio.blend
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Absolute .blend output path")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--allow-overwrite", action="store_true")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def main():
    args = arguments()
    import bpy
    from mathutils import Vector
    target = Path(args.output).expanduser()
    if not target.is_absolute() or target.suffix.lower() != ".blend":
        raise ValueError("--output must be an absolute .blend path")
    if target.is_symlink():
        raise ValueError("Output must not be a symlink")
    target = target.resolve()
    if target.exists() and not args.allow_overwrite:
        raise FileExistsError("Output already exists: " + str(target))
    if bpy.data.filepath:
        raise RuntimeError("Example only runs in a fresh factory scene; do not load an existing .blend")
    if not bpy.app.background or "--factory-startup" not in sys.argv:
        raise RuntimeError("Run the example in an isolated --background --factory-startup process")
    # Reproducibility is scene-level. Pixel equality can vary by Blender version and device.
    rng = random.Random(args.seed)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    scene["js_blender_demo"] = "kinetic-studio-v0.1.0"
    scene["procedural_seed"] = args.seed
    scene.frame_start, scene.frame_end = 1, 48
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    # Keep the example runnable on Blender distribution builds without OIDN.
    scene.cycles.use_denoising = False
    scene.cycles.seed = args.seed
    scene.render.resolution_x, scene.render.resolution_y = 960, 600
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.filepath = "//../renders/final_"
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.72, 0.82, 0.90, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

    def material(name, color, metallic=0.0, roughness=0.4):
        result = bpy.data.materials.new(name)
        result.use_nodes = True
        shader = result.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
        return result

    cream = material("Warm porcelain", (0.76, 0.70, 0.59), roughness=0.36)
    teal = material("Deep teal enamel", (0.018, 0.16, 0.18), metallic=0.25, roughness=0.26)
    gold = material("Brushed brass", (0.60, 0.36, 0.12), metallic=0.78, roughness=0.26)
    orange = material("Tangerine clay", (0.92, 0.22, 0.065), roughness=0.32)
    pale = material("Pale blue clay", (0.25, 0.61, 0.72), roughness=0.36)
    ground = material("Studio backdrop", (0.11, 0.17, 0.19), roughness=0.65)
    dark = material("Slate detail", (0.018, 0.028, 0.035), metallic=0.22, roughness=0.35)

    def finish(obj, name, mat, bevel=0.0):
        obj.name = name
        obj.data.materials.append(mat)
        if bevel:
            modifier = obj.modifiers.new("Soft manufactured edges", "BEVEL")
            modifier.width, modifier.segments = bevel, 3
        if obj.type == "MESH":
            for polygon in obj.data.polygons:
                polygon.use_smooth = True
            if bevel:
                obj.modifiers.new("Weighted studio normals", "WEIGHTED_NORMAL")
        return obj

    def cylinder(name, radius, depth, location, mat, bevel=0.04):
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius, depth=depth, location=location)
        return finish(bpy.context.object, name, mat, bevel)

    def sphere(name, radius, location, mat):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=radius, location=location)
        return finish(bpy.context.object, name, mat)

    def torus(name, major, minor, location, mat, rotation=(0, 0, 0)):
        bpy.ops.mesh.primitive_torus_add(major_segments=96, minor_segments=16, major_radius=major,
                                        minor_radius=minor, location=location, rotation=rotation)
        return finish(bpy.context.object, name, mat)

    # Finite backdrop keeps diagnostic orthographic views useful.
    cylinder("Studio ground", 5.1, 0.15, (0, 0, -0.19), ground, 0.08)
    cylinder("Porcelain display plinth", 2.25, 0.28, (0, 0, 0.025), cream, 0.09)
    cylinder("Lower brass reveal", 1.58, 0.13, (0, 0, 0.25), gold)
    cylinder("Main enamel pedestal", 1.52, 0.43, (0, 0, 0.48), teal, 0.07)
    cylinder("Pedestal upper porcelain disc", 1.39, 0.13, (0, 0, 0.76), cream)
    torus("Concentric brass inlay", 1.15, 0.018, (0, 0, 0.832), gold)
    torus("Concentric dark inlay", 1.30, 0.011, (0, 0, 0.832), dark)
    cylinder("Brass spindle", 0.095, 1.68, (0, 0, 1.62), gold, 0.025)
    cylinder("Spindle collar", 0.30, 0.14, (0, 0, 0.89), teal, 0.035)
    sphere("Central porcelain sun", 0.38, (0, 0, 2.43), cream)
    torus("Orbit ring one", 1.28, 0.044, (0, 0, 2.43), gold, (math.radians(70), 0, 0))
    torus("Orbit ring two", 1.01, 0.047, (0, 0, 2.43), teal, (math.radians(35), math.radians(30), 0))
    torus("Sun equator", 0.383, 0.017, (0, 0, 2.43), gold)

    plane = bpy.data.objects.new("Orbit plane", None)
    scene.collection.objects.link(plane)
    plane.location = (0, 0, 2.43)
    plane.rotation_euler = (math.radians(70), 0, 0)
    pivot = bpy.data.objects.new("Animated orbit pivot", None)
    scene.collection.objects.link(pivot)
    pivot.parent = plane
    planet = sphere("Tangerine orbiting planet", 0.23, (0, 0, 0), orange)
    planet.parent = pivot
    planet.location = (1.28, 0, 0)
    satellite = sphere("Blue orbiting counterweight", 0.16, (0, 0, 0), pale)
    satellite.parent = pivot
    satellite.location = (-1.28, 0, 0)
    pivot.rotation_euler.z = 0
    pivot.keyframe_insert(data_path="rotation_euler", frame=1, index=2)
    pivot.rotation_euler.z = math.tau
    pivot.keyframe_insert(data_path="rotation_euler", frame=49, index=2)
    # Legacy FCurves are present in 4.3; newer versions may use action slots.
    action = pivot.animation_data.action
    if hasattr(action, "fcurves"):
        for curve in action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"

    for index in range(24):
        angle = math.tau * index / 24
        x, y = math.cos(angle) * 1.46, math.sin(angle) * 1.46
        sphere(f"Brass pedestal stud {index:02d}", 0.023, (x, y, 0.51), gold)
    for index in range(7):
        x = -0.48 + index * 0.16
        cylinder(f"Calibration dot {index:02d}", 0.026, 0.018,
                 (x, -0.97, 0.84), orange if index == 3 else gold, 0.0)
    for index in range(3):
        sphere(f"Small study sphere {index:02d}", 0.11 + index * 0.035,
               (-1.72 + index * 0.25, -0.72 - index * 0.22, 0.29 + index * 0.035),
               [teal, pale, orange][index])
    # Seed affects a subtle detail without destabilizing the composition.
    scene["accent_rotation"] = rng.uniform(-0.1, 0.1)

    def point_at(obj, position):
        obj.rotation_euler = (Vector(position) - obj.location).to_track_quat("-Z", "Y").to_euler()

    def area(name, location, energy, size, color):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size, data.color = energy, "DISK", size, color
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = location
        point_at(obj, (0, 0, 1.1))

    area("Large soft key", (2.5, -4, 6.3), 750, 4.5, (1.0, 0.83, 0.68))
    area("Cool studio fill", (-4, -1, 3.5), 500, 3.5, (0.65, 0.85, 1.0))
    area("Warm edge light", (1.5, 3.5, 5), 900, 3.0, (1.0, 0.91, 0.73))
    data = bpy.data.cameras.new("StudioCamera")
    camera = bpy.data.objects.new("StudioCamera", data)
    scene.collection.objects.link(camera)
    camera.location = (6.4, -9.2, 6.0)
    point_at(camera, (0, 0, 1.55))
    data.type = "ORTHO"
    data.ortho_scale = 8.2
    data.lens = 50
    data.clip_start, data.clip_end = 0.1, 100
    scene.camera = camera
    scene.frame_set(1)
    target.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False)
    print("JS_BLENDER_DEMO=" + str(target))


if __name__ == "__main__":
    main()
