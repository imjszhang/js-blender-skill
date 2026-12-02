"""Render reproducible evidence frames in an isolated Blender process."""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_common import absolute_path, script_args, sha256_file, source_record, utc_now, write_json

ALLOWED_VIEWS = {"camera", "front", "right", "back", "top"}


def require_saved_scene(bpy):
    """Reload the saved source; Blender's dirty bit is not reliable in all builds.

    This helper is only for disposable background processes. Its in-memory edits
    are intentionally discarded, while the source file is never saved or changed.
    """
    instruction = "Use a new --background process to load a saved .blend before rendering review evidence."
    if not bpy.app.background:
        raise RuntimeError("Review evidence requires an isolated background process. " + instruction)
    before = source_record(bpy)
    if not before.get("saved") or not before.get("sha256"):
        raise RuntimeError("Review evidence requires an existing saved .blend file. " + instruction)
    # Saving and reading a file can both report is_dirty=True during Python
    # execution in distribution builds. An explicit reload is the evidence boundary.
    result = bpy.ops.wm.open_mainfile(filepath=before["path"], load_ui=False, use_scripts=False)
    if "FINISHED" not in result:
        raise RuntimeError("Could not reload the saved source for evidence rendering.")
    source = source_record(bpy)
    if source["path"] != before["path"] or source["sha256"] != before["sha256"]:
        raise RuntimeError("Source .blend changed while reloading; rerun from a stable saved file.")
    source["dirty_at_start"] = before.get("unsaved_changes")
    source["source_reloaded_for_review"] = True
    return source


def parse_frames(value, scene):
    if value is None:
        return [scene.frame_current]
    try:
        values = [int(item.strip()) for item in value.split(",")]
    except (ValueError, AttributeError):
        raise ValueError("--frames must be comma-separated integers") from None
    if not values or len(values) > 24 or len(set(values)) != len(values):
        raise ValueError("Choose 1 to 24 distinct review frames")
    if any(frame < scene.frame_start or frame > scene.frame_end for frame in values):
        raise ValueError("Every review frame must be inside the scene frame range")
    return values


def scene_bounds(bpy, scene):
    from mathutils import Vector
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    for instance in graph.object_instances:
        obj = instance.object
        if obj.type not in {"MESH", "CURVE", "SURFACE", "META", "FONT", "VOLUME", "POINTCLOUD"}:
            continue
        if obj.hide_render or not instance.show_self:
            continue
        bounds = obj.bound_box
        if all(tuple(corner) == (-1.0, -1.0, -1.0) for corner in bounds):
            continue
        points.extend(instance.matrix_world @ Vector(corner) for corner in bounds)
    if not points:
        raise ValueError("Automatic review views need renderable geometry with finite bounds")
    if not all(math.isfinite(component) for point in points for component in point):
        raise ValueError("Geometry bounds contain NaN or infinity")
    lower = Vector(tuple(min(p[index] for p in points) for index in range(3)))
    upper = Vector(tuple(max(p[index] for p in points) for index in range(3)))
    return (lower + upper) * 0.5, max((upper - lower).length * 0.5, 0.1)


def make_review_camera(bpy, scene, view, width, height):
    from mathutils import Vector
    target, radius = scene_bounds(bpy, scene)
    directions = {"front": (0, -1, 0), "right": (1, 0, 0), "back": (0, 1, 0), "top": (0, 0, 1)}
    data = bpy.data.cameras.new("JSReviewCameraData")
    obj = bpy.data.objects.new("JSReview_" + view, data)
    scene.collection.objects.link(obj)
    obj.location = target + Vector(directions[view]) * (radius * 3.5)
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()
    data.type = "ORTHO"
    # Blender's default AUTO sensor fit uses the horizontal size for wide images.
    data.ortho_scale = radius * 2.3 * max(1.0, width / height)
    data.clip_start = max(0.001, radius * 0.0001)
    data.clip_end = max(100.0, radius * 12.0)
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, help="Absolute evidence directory")
    parser.add_argument("--frames", help="Comma-separated scene frame numbers; default current frame")
    parser.add_argument("--views", default="camera", help="Comma-separated camera,front,right,back,top")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=360)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--engine", choices=["CYCLES", "BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"], default="CYCLES")
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args(script_args())
    import bpy
    source = require_saved_scene(bpy)
    scene = bpy.context.scene
    output_dir = absolute_path(args.output_dir)
    if output_dir.exists() and not output_dir.is_dir():
        raise ValueError("--output-dir must name a directory")
    if not (64 <= args.width <= 4096 and 64 <= args.height <= 4096) or args.width * args.height > 8388608:
        raise ValueError("Review size must be 64–4096 per axis and at most 8,388,608 pixels")
    if not 1 <= args.samples <= 1024:
        raise ValueError("--samples must be between 1 and 1024")
    views = [view.strip() for view in args.views.split(",")]
    if not views or set(views) - ALLOWED_VIEWS or len(set(views)) != len(views):
        raise ValueError("Choose distinct views from camera,front,right,back,top")
    if "camera" in views and (scene.camera is None or scene.camera.type != "CAMERA"):
        raise ValueError("The camera view needs an active scene camera")
    frames = parse_frames(args.frames, scene)
    if len(frames) * len(views) > 48:
        raise ValueError("At most 48 evidence images per invocation; choose representative frames")
    filenames = [f"{view}_{frame:06d}.png" for frame in frames for view in views]
    paths = [output_dir / filename for filename in filenames] + [output_dir / "manifest.json"]
    if any(path.is_symlink() for path in paths):
        raise ValueError("Evidence paths must not be symlinks")
    if not args.allow_overwrite:
        existing = [path for path in paths if path.exists()]
        if existing:
            raise FileExistsError("Review artifacts already exist; choose a new revision directory: " + str(existing[0]))
    original = {"engine": scene.render.engine, "camera": scene.camera,
                "resolution_x": scene.render.resolution_x, "resolution_y": scene.render.resolution_y,
                "resolution_percentage": scene.render.resolution_percentage,
                "pixel_aspect_x": scene.render.pixel_aspect_x, "pixel_aspect_y": scene.render.pixel_aspect_y,
                "filepath": scene.render.filepath, "use_file_extension": scene.render.use_file_extension,
                "use_stamp": scene.render.use_stamp, "use_border": scene.render.use_border,
                "use_compositing": scene.render.use_compositing, "use_sequencer": scene.render.use_sequencer,
                "file_format": scene.render.image_settings.file_format,
                "color_mode": scene.render.image_settings.color_mode,
                "color_depth": scene.render.image_settings.color_depth,
                "frame": scene.frame_current, "subframe": scene.frame_subframe,
                "cycles_samples": scene.cycles.samples, "cycles_device": scene.cycles.device,
                "cycles_denoising": scene.cycles.use_denoising}
    manifest = {"schema_version": 1, "kind": "render-evidence", "status": "running",
                "evidence": "review_render", "final_image": False, "started_at": utc_now(),
                "blender_version": bpy.app.version_string, "source": source,
                "source_blend_sha256": source["sha256"], "source_unchanged": None, "scene": scene.name,
                "source_reloaded_for_review": True, "dirty_at_start": source["dirty_at_start"],
                "engine": args.engine, "device": "CPU" if args.engine == "CYCLES" else "engine_default",
                "denoising": False if args.engine == "CYCLES" else None,
                "width": args.width, "height": args.height, "samples": args.samples if args.engine == "CYCLES" else None,
                "requested_frames": frames, "requested_views": views,
                "images": [], "visual_review": "not_performed",
                "limits": ["Diagnostic orthographic views are framing aids, not final compositions.",
                           "The saved .blend was reloaded in this background process; any prior in-memory edits were discarded.",
                           "Scene-only review: compositor and sequencer are disabled; final postprocessing needs a separate review.",
                           "Opening and inspecting the rendered images is a separate required review step."]}
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "manifest.json", manifest)
    created_cameras = []
    try:
        scene.render.engine = args.engine
        scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
        scene.render.resolution_percentage = 100
        scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "8"
        scene.render.use_file_extension = True
        scene.render.use_stamp = scene.render.use_border = False
        # A loaded File Output compositor node could otherwise write beyond this evidence directory.
        scene.render.use_compositing = scene.render.use_sequencer = False
        if args.engine == "CYCLES":
            scene.cycles.device = "CPU"
            scene.cycles.samples = args.samples
            # Some distribution builds omit OIDN, even when the saved scene enables it.
            scene.cycles.use_denoising = False
        for frame in frames:
            scene.frame_set(frame)
            for view in views:
                if view == "camera":
                    scene.camera = original["camera"]
                else:
                    camera = make_review_camera(bpy, scene, view, args.width, args.height)
                    created_cameras.append(camera)
                    scene.camera = camera
                filename = f"{view}_{frame:06d}.png"
                path = output_dir / filename
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True, scene=scene.name)
                if not path.is_file() or path.stat().st_size == 0:
                    raise RuntimeError("Blender returned without the expected image: " + str(path))
                manifest["images"].append({"file": filename, "frame": frame, "view": view,
                                           "camera": scene.camera.name, "engine": args.engine,
                                           "width": args.width, "height": args.height,
                                           "sha256": sha256_file(path), "rendered_at": utc_now(),
                                           "evidence": "review_render", "final_image": False})
                write_json(output_dir / "manifest.json", manifest)
        manifest["status"] = "complete"
        manifest["completed_at"] = utc_now()
        manifest["source_unchanged"] = sha256_file(source["path"]) == source["sha256"]
        if not manifest["source_unchanged"]:
            raise RuntimeError("Source .blend changed during evidence rendering; investigate before using evidence")
    except Exception as error:
        manifest["status"] = "failed"
        manifest["error"] = type(error).__name__ + ": " + str(error)
        manifest["failed_at"] = utc_now()
        raise
    finally:
        scene.camera = original["camera"]
        for obj in created_cameras:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data.users == 0:
                bpy.data.cameras.remove(data)
        scene.render.engine = original["engine"]
        for key in ["resolution_x", "resolution_y", "resolution_percentage", "pixel_aspect_x", "pixel_aspect_y", "filepath", "use_file_extension", "use_stamp", "use_border", "use_compositing", "use_sequencer"]:
            setattr(scene.render, key, original[key])
        for key in ["file_format", "color_mode", "color_depth"]:
            setattr(scene.render.image_settings, key, original[key])
        scene.cycles.samples, scene.cycles.device = original["cycles_samples"], original["cycles_device"]
        scene.cycles.use_denoising = original["cycles_denoising"]
        scene.frame_set(original["frame"], subframe=original["subframe"])
        write_json(output_dir / "manifest.json", manifest)
    print("JS_BLENDER_REVIEW=" + str(output_dir / "manifest.json"))


if __name__ == "__main__":
    main()
