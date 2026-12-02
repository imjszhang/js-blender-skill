#!/usr/bin/env python3
"""Create deterministic source and skill ZIPs with SHA-256 checksums."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

EXCLUDED = {'.git', '__pycache__', '.DS_Store', '.env', 'dist', 'smoke-output', 'SOURCE_MANIFEST.json'}


def files_under(root: Path, output: Path):
    items = []
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if any(part in EXCLUDED for part in relative.parts) or path.suffix in {'.pyc', '.blend1', '.blend2'}:
            continue
        if path.is_symlink():
            raise ValueError(f'Refusing symlink in release: {relative}')
        if path.is_file() and not path.resolve().is_relative_to(output):
            items.append((relative.as_posix(), path.read_bytes()))
    return items


def write_zip(path: Path, prefix: str, items: list):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in items:
            info = zipfile.ZipInfo(prefix + '/' + name, date_time=(2026, 12, 2, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(set(archive.namelist())):
            raise RuntimeError('Archive integrity check failed')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    output = args.output_dir.expanduser().resolve()
    if output == repo or repo.is_relative_to(output):
        parser.error('Output must not be the source directory or its ancestor')
    version = (repo / 'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        parser.error('VERSION must be a three-part numeric release')
    subprocess.run([sys.executable, str(repo / 'tools/check.py')], check=True)
    output.mkdir(parents=True, exist_ok=True)
    archive_names = [f'js-blender-skill-v{version}.zip', f'js-blender-skill-v{version}-skill-only.zip']
    if any((output / name).exists() for name in archive_names + ['SHA256SUMS']):
        parser.error('Release output exists; use a new directory to preserve earlier packages')
    source_files = files_under(repo, output)
    manifest = {'version': version, 'files': [{'path': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()} for name, data in source_files]}
    source_files.append(('SOURCE_MANIFEST.json', (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')))
    skill_files = files_under(repo / 'skills/js-blender-skill', output)
    write_zip(output / archive_names[0], f'js-blender-skill-v{version}', source_files)
    write_zip(output / archive_names[1], 'js-blender-skill', skill_files)
    sums = ''.join(f'{hashlib.sha256((output / name).read_bytes()).hexdigest()}  {name}\n' for name in archive_names)
    (output / 'SHA256SUMS').write_text(sums, encoding='utf-8')
    print(sums, end='')
    for name in archive_names:
        print(f'{name}: {(output / name).stat().st_size} bytes')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
