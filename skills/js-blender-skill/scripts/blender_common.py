"""Small Blender-only helpers. Run through Blender's --python, not system Python."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def script_args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def absolute_path(value):
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError("Use an absolute path: " + str(value))
    return path.resolve()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    """Atomic report publication; callers own overwrite policy."""
    path = absolute_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp-" + str(os.getpid()))
    try:
        temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_record(bpy):
    filename = bpy.data.filepath
    if not filename:
        return {"path": None, "sha256": None, "saved": False}
    path = Path(filename).resolve()
    return {"path": str(path), "sha256": sha256_file(path) if path.is_file() else None,
            "saved": path.is_file(), "unsaved_changes": bool(bpy.data.is_dirty)}


def external_resources(bpy):
    """Check stored resource paths; do not claim every sequence/cache was verified."""
    results = []
    groups = [("image", bpy.data.images), ("sound", bpy.data.sounds),
              ("movieclip", bpy.data.movieclips), ("font", bpy.data.fonts),
              ("library", bpy.data.libraries)]
    for kind, blocks in groups:
        for block in blocks:
            raw = getattr(block, "filepath", "")
            if not raw or raw == "<builtin>":
                continue
            if kind == "image" and getattr(block, "source", "") in {"GENERATED", "VIEWER"}:
                continue
            packed = bool(getattr(block, "packed_file", None) or getattr(block, "packed_files", []))
            library = getattr(block, "library", None)
            try:
                resolved = bpy.path.abspath(raw, library=library)
            except TypeError:
                resolved = bpy.path.abspath(raw)
            sequence = kind == "image" and getattr(block, "source", "") in {"SEQUENCE", "TILED"}
            path = Path(resolved)
            exists = path.is_file() if "<UDIM>" not in resolved else None
            status = "packed" if packed else ("unverified_tiles" if exists is None else ("present" if exists else "missing"))
            results.append({"kind": kind, "name": block.name, "path": raw,
                            "resolved_path": str(path), "status": status,
                            "sequence_or_tiles": sequence})
    return results


def add_script_directory():
    directory = str(Path(__file__).resolve().parent)
    if directory not in sys.path:
        sys.path.insert(0, directory)
