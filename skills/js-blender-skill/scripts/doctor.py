#!/usr/bin/env python3
"""Inspect the execution host. No installs, MCP connections, or preference changes."""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
from pathlib import Path

from host_common import capture, now, write_json


def find_blender(explicit: str | None = None) -> Path | None:
    requested = explicit or os.environ.get('JS_BLENDER_BINARY')
    if requested:
        resolved = shutil.which(requested) or requested
        path = Path(resolved).expanduser().absolute()
        return path if path.is_file() and os.access(path, os.X_OK) else None
    candidates: list[Path] = []
    found = shutil.which('blender')
    if found:
        candidates.append(Path(found))
    if sys.platform == 'darwin':
        for base in [Path('/Applications'), Path.home() / 'Applications']:
            candidates.extend(sorted(base.glob('Blender*.app/Contents/MacOS/Blender'), reverse=True))
    if os.name == 'nt':
        for variable in ['ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA']:
            value = os.environ.get(variable)
            if value:
                candidates.extend(sorted(Path(value).glob('Blender Foundation/Blender*/blender.exe'), reverse=True))
    return next((p.absolute() for p in candidates if p.is_file() and os.access(p, os.X_OK)), None)


PROBE = """import bpy,json,sys
engines=[]
initial=bpy.context.scene.render.engine
for candidate in ['CYCLES','BLENDER_EEVEE_NEXT','BLENDER_EEVEE','BLENDER_WORKBENCH']:
 try:
  bpy.context.scene.render.engine=candidate
  engines.append(candidate)
 except (TypeError,ValueError):
  pass
bpy.context.scene.render.engine=initial
print('JS_BLENDER_PROBE_JSON='+json.dumps({'blender_version':bpy.app.version_string,'python_version':sys.version.split()[0],'background':bpy.app.background,'accepted_engine_ids':engines,'engine_probe':'assignment_only_not_rendered','scene_name':bpy.context.scene.name,'gpu_render':'not_tested'}))
"""


def inspect(explicit: str | None, probe: bool, timeout: float, project: str | None) -> dict:
    selected = find_blender(explicit)
    result = {
        'schema_version': 1, 'observed_at': now(), 'scope': 'agent_execution_host_only',
        'host': {'system': platform.system(), 'architecture': platform.machine(), 'python': platform.python_version()},
        'blender': {'path': str(selected) if selected else None,
                    'requested': explicit or os.environ.get('JS_BLENDER_BINARY'), 'version': None},
        'tools': {name: shutil.which(name) for name in ['uv', 'uvx', 'ffmpeg']},
        'project': None,
        'readiness': {'executable': 'found' if selected else 'missing', 'bpy': 'not_tested',
                      'mcp': 'not_tested', 'render': 'not_tested', 'visual_review': 'not_tested'},
        'notes': ['This is not an inventory of a separate user device.',
                  'An executable or open TCP port does not establish MCP readiness.'],
    }
    if project:
        root = Path(project).expanduser().absolute()
        result['project'] = {'path': str(root), 'exists': root.is_dir(),
                             'has_project_marker': (root / 'js-blender-project.json').is_file()}
    if selected:
        try:
            version = capture([str(selected), '--version'], min(timeout, 15))
            result['blender']['version_check'] = {k: version[k] for k in ['returncode', 'timed_out']}
            if version['returncode'] == 0 and not version['timed_out']:
                result['blender']['version'] = next((line.strip() for line in version['stdout'].splitlines() if line.startswith('Blender ')), None)
            if probe:
                observed = capture([str(selected), '--background', '--factory-startup', '--disable-autoexec',
                                    '--python-exit-code', '1', '--python-expr', PROBE], timeout)
                result['blender']['probe_status'] = {k: observed[k] for k in ['returncode', 'timed_out']}
                marker = next((line.partition('=')[2] for line in observed['stdout'].splitlines()
                               if line.startswith('JS_BLENDER_PROBE_JSON=')), None)
                if marker and observed['returncode'] == 0 and not observed['timed_out']:
                    result['blender']['probe'] = json.loads(marker)
                    result['readiness']['bpy'] = 'verified'
                else:
                    result['readiness']['bpy'] = 'failed'
                    result['blender']['probe_error'] = observed['stderr'][-3000:]
        except (OSError, ValueError) as exc:
            result['blender']['error'] = str(exc)
            if probe:
                result['readiness']['bpy'] = 'failed'
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender', help='Exact executable path or command. Invalid explicit choices never fall back.')
    parser.add_argument('--project', help='Project to inspect without changing it.')
    parser.add_argument('--probe', action='store_true', help='Launch an isolated factory-startup bpy probe; does not render.')
    parser.add_argument('--timeout', type=float, default=30)
    parser.add_argument('--output', help='New JSON report path; otherwise print to stdout.')
    parser.add_argument('--overwrite', action='store_true', help='Allow replacement of the specified report.')
    args = parser.parse_args()
    if not 1 <= args.timeout <= 600:
        parser.error('--timeout must be between 1 and 600 seconds')
    result = inspect(args.blender, args.probe, args.timeout, args.project)
    try:
        if args.output:
            write_json(Path(args.output), result, args.overwrite)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except OSError as exc:
        parser.exit(2, f'Cannot save report: {exc}\n')
    return 0 if result['blender']['version'] and result['readiness']['bpy'] != 'failed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
