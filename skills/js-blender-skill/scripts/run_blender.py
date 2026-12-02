#!/usr/bin/env python3
"""Run one bounded, isolated Blender job and keep its command, logs and status."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from doctor import find_blender
from host_common import now, popen_group, stop_owned_process, write_json


def digest(path: Path | None) -> str | None:
    if path is None:
        return None
    hasher = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            hasher.update(block)
    return hasher.hexdigest()


def build_command(blender: Path, script: Path, blend: Path | None, script_args: list[str]) -> list[str]:
    command = [str(blender), '--background', '--factory-startup', '--disable-autoexec']
    if blend:
        command.append(str(blend))
    return command + ['--python-exit-code', '1', '--python', str(script), '--', *script_args]


def run_job(project: Path, script: Path, blend: Path | None, blender: Path,
            script_args: list[str], timeout: float, label: str) -> tuple[dict, Path]:
    project, script, blender = [p.expanduser().resolve() for p in [project, script, blender]]
    blend = blend.expanduser().resolve() if blend else None
    if not project.is_dir():
        raise ValueError('Project directory must already exist')
    if not script.is_file() or script.suffix.lower() != '.py':
        raise ValueError('Script must be an existing .py file')
    if blend and (not blend.is_file() or blend.suffix.lower() != '.blend'):
        raise ValueError('Input must be an existing .blend file')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,39}', label):
        raise ValueError('Label must contain 1–40 ASCII letters, digits, underscores or hyphens')
    if not 0.1 <= timeout <= 86400:
        raise ValueError('Timeout must be between 0.1 and 86400 seconds')
    runs = project / 'review' / 'runs'
    if not runs.resolve().is_relative_to(project):
        raise ValueError('Run log directory must stay inside the project')
    runs.mkdir(parents=True, exist_ok=True)
    if not runs.resolve().is_relative_to(project):
        raise ValueError('Run log directory must stay inside the project')
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + label + '-' + uuid.uuid4().hex[:8]
    run_dir = runs / run_id
    run_dir.mkdir()
    command = build_command(blender, script, blend, script_args)
    record = {
        'schema_version': 1, 'run_id': run_id, 'label': label, 'started_at': now(), 'finished_at': None,
        'status': 'running', 'command': command, 'working_directory': str(project),
        'script_sha256': digest(script), 'source_blend_sha256': digest(blend),
        'timeout_seconds': timeout, 'returncode': None, 'stdout': 'stdout.log', 'stderr': 'stderr.log',
        'visual_review': 'not_performed',
    }
    write_json(run_dir / 'run.json', record)
    proc = None
    try:
        with (run_dir / 'stdout.log').open('wb') as stdout, (run_dir / 'stderr.log').open('wb') as stderr:
            proc = popen_group(command, cwd=str(project), stdout=stdout, stderr=stderr)
            record['pid'] = proc.pid
            write_json(run_dir / 'run.json', record, overwrite=True)
            try:
                proc.wait(timeout=timeout)
                record['status'] = 'succeeded' if proc.returncode == 0 else 'failed'
            except subprocess.TimeoutExpired:
                stop_owned_process(proc)
                record['status'] = 'timed_out'
                record['note'] = 'Inspect partial output before retrying; timeout does not roll back writes.'
            record['returncode'] = proc.returncode
    except KeyboardInterrupt:
        if proc:
            stop_owned_process(proc)
            record['returncode'] = proc.returncode
        record['status'] = 'interrupted'
    except OSError as exc:
        record['status'] = 'launch_failed'
        record['error'] = str(exc)
    finally:
        record['finished_at'] = now()
        write_json(run_dir / 'run.json', record, overwrite=True)
    return record, run_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog='All arguments after -- go to Blender Python. This runner is not a sandbox for untrusted Python.')
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--script', type=Path, required=True)
    parser.add_argument('--blend', type=Path)
    parser.add_argument('--blender')
    parser.add_argument('--timeout', type=float, default=120)
    parser.add_argument('--label', default='job')
    parser.add_argument('script_args', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    selected = find_blender(args.blender)
    if not selected:
        parser.exit(2, 'Blender executable not found; pass --blender with its exact path.\n')
    tail = args.script_args[1:] if args.script_args[:1] == ['--'] else args.script_args
    try:
        record, directory = run_job(args.project, args.script, args.blend, selected, tail, args.timeout, args.label)
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Cannot run job: {exc}\n')
    print(json.dumps({'status': record['status'], 'run_directory': str(directory),
                      'returncode': record['returncode'], 'visual_review': 'not_performed'}, ensure_ascii=False))
    return 0 if record['status'] == 'succeeded' else (124 if record['status'] == 'timed_out' else 1)


if __name__ == '__main__':
    raise SystemExit(main())
