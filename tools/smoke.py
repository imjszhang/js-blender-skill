#!/usr/bin/env python3
"""Build and render the procedural example in a NEW project. Visual inspection stays separate."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--skill', type=Path)
    parser.add_argument('--samples', type=int, default=32)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    skill = (args.skill or repo / 'skills/js-blender-skill').resolve()
    project = args.output.expanduser().absolute()
    if project.is_symlink() or (project.exists() and (not project.is_dir() or any(project.iterdir()))):
        parser.error('--output must be a new or empty, non-symlink directory')
    if not 1 <= args.samples <= 1024:
        parser.error('--samples must be between 1 and 1024')
    scripts = skill / 'scripts'
    environment = os.environ.copy()
    environment['PYTHONDONTWRITEBYTECODE'] = '1'

    def host(script, *arguments, expected=0):
        command = [sys.executable, str(scripts / script), *map(str, arguments)]
        result = subprocess.run(command, env=environment, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', timeout=420)
        print(script, 'exit', result.returncode, flush=True)
        if result.returncode != expected:
            print(result.stdout[-5000:] + result.stderr[-5000:], file=sys.stderr)
            raise RuntimeError(f'{script} returned {result.returncode}, expected {expected}')
        return result

    host('init_project.py', '--project', project)
    host('doctor.py', '--blender', args.blender, '--project', project, '--probe', '--output', project / 'review/doctor.json')
    runner = ['--project', project, '--blender', args.blender, '--timeout', 300]
    blend = project / 'scenes/studio.blend'
    host('run_blender.py', *runner, '--script', project / 'src/studio_scene.py', '--label', 'build', '--', '--output', blend)
    source_hash = hashlib.sha256(blend.read_bytes()).hexdigest()

    def job(script, label, *arguments, expected=0):
        return host('run_blender.py', *runner, '--blend', blend, '--script', scripts / script,
                    '--label', label, '--', *arguments, expected=expected)

    job('inspect_scene.py', 'inspect', '--output', project / 'review/inspection.json')
    job('validate_scene.py', 'validate', '--output', project / 'review/validation.json',
        '--require-camera', '--require-mesh', '--strict-resources')
    job('render_review.py', 'render', '--output-dir', project / 'review/r01', '--frames', '1,25',
        '--views', 'camera', '--width', 640, '--height', 400, '--samples', args.samples)
    manifest_path = project / 'review/r01/manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert manifest['status'] == 'complete' and len(manifest['images']) == 2
    assert manifest['source_blend_sha256'] == source_hash
    assert source_hash == hashlib.sha256(blend.read_bytes()).hexdigest()
    for entry in manifest['images']:
        path = manifest_path.parent / entry['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
        assert path.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
        assert int.from_bytes(path.read_bytes()[16:20], 'big') == 640
        assert int.from_bytes(path.read_bytes()[20:24], 'big') == 400
    manifest_before = manifest_path.read_bytes()
    job('render_review.py', 'no-clobber', '--output-dir', project / 'review/r01', '--frames', '1,25', expected=1)
    assert manifest_path.read_bytes() == manifest_before
    job('render_review.py', 'bad-frame', '--output-dir', project / 'review/invalid', '--frames', '0', expected=1)
    assert not (project / 'review/invalid').exists()
    cases = repo / 'test/blender_cases.py'
    case_status = 'not_available'
    if cases.exists():
        host('run_blender.py', *runner, '--script', cases, '--label', 'structural-cases', '--',
             '--skill-dir', skill, '--output', project / 'review/blender-cases.json')
        case_status = 'passed'
    result = {'schema_version': 1, 'technical_smoke': 'passed',
              'source_blend_sha256': source_hash, 'source_unchanged': True,
              'frames': [1, 25], 'dimensions': [640, 400], 'engine': 'CYCLES', 'device': 'CPU',
              'structural_cases': case_status, 'no_clobber': 'passed', 'invalid_frame': 'passed',
              'visual_review': 'not_performed',
              'next_step': 'Open both PNGs, compare with the brief, then write review/review.json.'}
    (project / 'review/smoke.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
