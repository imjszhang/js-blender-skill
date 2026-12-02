"""Blender-native regression cases. No rendering, network, or existing project changes.

Run in a disposable factory process:
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python test/blender_cases.py -- --skill-dir /absolute/skills/js-blender-skill \
  --output /absolute/blender-cases.json
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    import bpy
    if not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath:
        raise RuntimeError("Regression cases require a fresh --background --factory-startup process")
    skill = Path(args.skill_dir).expanduser().resolve()
    output = Path(args.output).expanduser()
    if not output.is_absolute() or output.suffix.lower() != ".json":
        raise ValueError("--output must be an absolute .json report path")
    sys.path.insert(0, str(skill / "scripts"))
    import render_review
    from blender_common import sha256_file, utc_now, write_json
    from validate_scene import validate
    passed = []

    def check_error(label, action, exception=ValueError, message=None):
        try:
            action()
        except exception as error:
            if message and message not in str(error):
                raise AssertionError(label + ": wrong error: " + str(error)) from error
        else:
            raise AssertionError(label + ": expected failure")
        passed.append(label)

    def call_review(directory):
        old = sys.argv[:]
        try:
            sys.argv = ["blender", "--", "--output-dir", str(directory), "--views", "front", "--frames", "1"]
            render_review.main()
        finally:
            sys.argv = old

    with tempfile.TemporaryDirectory(prefix="js-blender-cases-") as directory:
        scratch = Path(directory)
        empty_output = scratch / "unsaved-output"
        check_error("unsaved scene rejected", lambda: call_review(empty_output), RuntimeError, "existing saved .blend")
        assert not empty_output.exists()
        passed.append("unsaved scene refusal writes no evidence")
        check_error("GUI context rejected", lambda: render_review.require_saved_scene(SimpleNamespace(app=SimpleNamespace(background=False))), RuntimeError, "background process")

        scene = bpy.context.scene
        scene.frame_start, scene.frame_end = 1, 48
        assert render_review.parse_frames("1,17,33", scene) == [1, 17, 33]
        passed.append("representative frame selection")
        for value in ("1,1", "49", "0", "1,", "a", ","):
            check_error("invalid frame input " + repr(value), lambda value=value: render_review.parse_frames(value, scene))

        source = scratch / "native-cases.blend"
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(source), check_existing=False)
        # Reload from disk as production does; the raw dirty bit is not a reliable gate.
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
        record = render_review.require_saved_scene(bpy)
        assert record["saved"] and record["sha256"] == sha256_file(source)
        assert record["source_reloaded_for_review"]
        passed.append("saved fresh scene accepted")
        source_hash = sha256_file(source)

        bpy.ops.mesh.primitive_cube_add(location=(2, 0, 0))
        bpy.context.object.name = "Unsaved-only test cube"
        assert "Unsaved-only test cube" in bpy.data.objects
        raw_dirty = bool(bpy.data.is_dirty)
        record = render_review.require_saved_scene(bpy)
        assert "Unsaved-only test cube" not in bpy.data.objects
        assert record["dirty_at_start"] == raw_dirty
        assert sha256_file(source) == source_hash
        passed.append("pre-existing memory edits discarded by saved-source reload")
        passed.append("reload preserves source hash and records raw dirty observation")

        scene = bpy.context.scene
        scene.camera = None
        result = validate(bpy, require_camera=True, require_mesh=True, strict_resources=True)
        assert not result["passed"] and any(row["code"] == "active_camera_missing" for row in result["errors"])
        passed.append("required camera failure")
        image = bpy.data.images.new("Missing test image", width=8, height=8)
        image.source = "FILE"
        image.filepath = str(scratch / "does-not-exist.png")
        result = validate(bpy, strict_resources=True)
        assert not result["passed"] and any(row["code"] == "resource_missing" for row in result["errors"])
        passed.append("strict missing-resource failure")
        result = validate(bpy, strict_resources=False)
        assert result["passed"] and any(row["code"] == "resource_missing" for row in result["warnings"])
        passed.append("non-strict missing-resource warning")

    write_json(output, {"schema_version": 1, "kind": "blender-native-regressions", "observed_at": utc_now(),
                        "blender_version": bpy.app.version_string, "passed": True,
                        "case_count": len(passed), "cases": passed, "rendering_performed": False})
    print(json.dumps({"passed": True, "case_count": len(passed), "report": str(output)}))


if __name__ == "__main__":
    main()
