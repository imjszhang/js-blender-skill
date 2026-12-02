#!/usr/bin/env python3
"""Initialize an empty Blender project directory without touching existing work."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from host_common import now, write_json


def initialize(project: Path, name: str | None, asset_policy: str) -> Path:
    project = project.expanduser().absolute()
    if project.is_symlink():
        raise ValueError('Project destination must not be a symbolic link')
    if project.exists() and (not project.is_dir() or any(project.iterdir())):
        raise ValueError('Destination is not empty. Inspect and continue the existing project instead.')
    templates = Path(__file__).resolve().parent.parent / 'assets' / 'templates'
    for filename in ['brief.md', 'runtime.json', 'review.json', 'studio_scene.py']:
        if not (templates / filename).is_file():
            raise ValueError(f'Skill is incomplete: missing template {filename}')
    project.mkdir(parents=True, exist_ok=True)
    for folder in ['src', 'scenes', 'renders', 'review', 'exports']:
        (project / folder).mkdir()
    for source, destination in [('brief.md', 'brief.md'), ('runtime.json', 'runtime.json'),
                                ('review.json', 'review/review.json'), ('studio_scene.py', 'src/studio_scene.py')]:
        shutil.copyfile(templates / source, project / destination)
    write_json(project / 'js-blender-project.json', {
        'schema_version': 1, 'name': name or project.name, 'created_at': now(),
        'skill_version': '0.1.0', 'asset_policy': asset_policy, 'status': 'initialized_not_executed',
        'source': 'src/', 'scenes': 'scenes/', 'renders': 'renders/', 'review': 'review/', 'exports': 'exports/',
    })
    (project / '.gitignore').write_text('__pycache__/\n*.pyc\n*.blend1\n*.blend2\n.env\n', encoding='utf-8')
    return project


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--name')
    parser.add_argument('--asset-policy', choices=['procedural', 'user-provided', 'mixed'], default='procedural')
    args = parser.parse_args()
    try:
        project = initialize(args.project, args.name, args.asset_policy)
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Project initialization refused: {exc}\n')
    print(f'Initialized {project}; no Blender job has been run.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
