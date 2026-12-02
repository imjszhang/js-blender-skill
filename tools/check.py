#!/usr/bin/env python3
"""Check the portable skill and run host behavior tests. No Blender or network required."""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skill', type=Path, help='Skill source directory; otherwise use bundled skills/js-blender-skill')
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    skill = (args.skill or Path(os.environ.get('JS_BLENDER_SKILL_SOURCE', repo / 'skills' / 'js-blender-skill'))).resolve()
    failures = []
    count = 0
    mainfile = skill / 'SKILL.md'
    if not mainfile.is_file():
        print('Missing SKILL.md:', mainfile, file=sys.stderr)
        return 1
    body = mainfile.read_text(encoding='utf-8')
    if not body.startswith('---\n') or not re.search(r'^name: js-blender-skill$', body, re.M) or not re.search(r'^description: .+', body, re.M):
        failures.append('Invalid skill identity/frontmatter')
    if len(body.splitlines()) > 500:
        failures.append('SKILL.md must remain below 500 lines')
    for path in sorted(skill.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts:
            continue
        count += 1
        try:
            if path.suffix == '.py':
                ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
            if path.suffix == '.json':
                json.loads(path.read_text(encoding='utf-8'))
            if path.suffix == '.md':
                content = path.read_text(encoding='utf-8')
                if '\ufffd' in content:
                    failures.append(f'Encoding replacement character: {path.name}')
                for target in re.findall(r'\]\(([^\s)]+)\)', content):
                    if target.startswith(('http:', 'https:', 'mailto:', '#')):
                        continue
                    reference = target.split('#')[0]
                    if not (path.parent / reference).exists():
                        failures.append(f'Broken relative link: {path.relative_to(skill)} -> {target}')
        except (OSError, ValueError, SyntaxError) as exc:
            failures.append(f'{path.name}: {exc}')
    version = (repo / 'VERSION').read_text(encoding='utf-8').strip()
    runtime = json.loads((skill / 'assets/templates/runtime.json').read_text(encoding='utf-8'))
    if runtime['skill_version'] != version:
        failures.append('VERSION and runtime template disagree')
    if f"'skill_version': '{version}'" not in (skill / 'scripts/init_project.py').read_text(encoding='utf-8'):
        failures.append('VERSION and init_project metadata disagree')
    review = json.loads((skill / 'assets/templates/review.json').read_text(encoding='utf-8'))
    if review.get('visual_status') != 'visual_unverified' or review.get('decision') != 'not_reviewed':
        failures.append('Review template must not start with a successful judgment')
    for path in (repo / 'tools').glob('*.py'):
        try:
            ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
        except SyntaxError as exc:
            failures.append(str(exc))
    if failures:
        print('\n'.join(failures), file=sys.stderr)
        return 1
    print(f'Skill checks passed: {count} files, version {version}', flush=True)
    environment = os.environ.copy()
    environment['JS_BLENDER_SKILL_SOURCE'] = str(skill)
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    result = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', str(repo / 'test'), '-p', 'test_*.py', '-v'],
                            cwd=repo, env=environment, check=False)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
