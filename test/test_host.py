"""Host helper regressions; no Blender, MCP, network or credentials required.

Set JS_BLENDER_SKILL_SOURCE to test an installed/working skill directory.
The default source is this repository's skills/js-blender-skill directory.
Real bpy/render acceptance is a separate test and is not simulated here.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock


REPO = Path(__file__).resolve().parents[1]
SKILL = Path(os.environ.get('JS_BLENDER_SKILL_SOURCE', str(REPO / 'skills' / 'js-blender-skill'))).resolve()
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
doctor = importlib.import_module('doctor')
runner = importlib.import_module('run_blender')
host_common = importlib.import_module('host_common')


def invoke(name: str, *args: str | Path, env: dict | None = None) -> subprocess.CompletedProcess:
    """Invoke exactly one helper with argv, without a shell or environment probing."""
    task_env = os.environ.copy()
    task_env.pop('JS_BLENDER_BINARY', None)
    if env:
        task_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *(str(a) for a in args)],
        capture_output=True, text=True, encoding='utf-8', timeout=20,
        env=task_env, shell=False,
    )


class TemporaryProject(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='js-blender-host-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.project = self.root / 'project 空格 $ dollars'


class InitializeTests(TemporaryProject):
    def test_initializes_templates_and_records_not_executed(self):
        result = invoke('init_project.py', '--project', self.project, '--name', '测试项目', '--asset-policy', 'procedural')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.project / 'src' / 'studio_scene.py').read_bytes(), (SKILL / 'assets/templates/studio_scene.py').read_bytes())
        for relative in ('brief.md', 'runtime.json', 'review/review.json', 'js-blender-project.json'):
            self.assertTrue((self.project / relative).is_file(), relative)
        for folder in ('src', 'scenes', 'renders', 'review', 'exports'):
            self.assertTrue((self.project / folder).is_dir(), folder)
        marker = json.loads((self.project / 'js-blender-project.json').read_text(encoding='utf-8'))
        self.assertEqual(marker['name'], '测试项目')
        self.assertEqual(marker['asset_policy'], 'procedural')
        self.assertEqual(marker['status'], 'initialized_not_executed')
        self.assertFalse(list((self.project / 'renders').iterdir()))

    def test_existing_empty_directory_is_accepted(self):
        self.project.mkdir()
        result = invoke('init_project.py', '--project', self.project)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_nonempty_directory_is_preserved(self):
        self.project.mkdir()
        sentinel = self.project / 'notes.txt'
        sentinel.write_text('Keep the original project.', encoding='utf-8')
        result = invoke('init_project.py', '--project', self.project)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sentinel.read_text(encoding='utf-8'), 'Keep the original project.')
        self.assertEqual(list(self.project.iterdir()), [sentinel])

    def test_repeated_initialization_refuses_and_preserves_every_byte(self):
        first = invoke('init_project.py', '--project', self.project)
        self.assertEqual(first.returncode, 0, first.stderr)
        (self.project / 'brief.md').write_text('User edited this brief.', encoding='utf-8')
        before = {str(p.relative_to(self.project)): p.read_bytes() for p in self.project.rglob('*') if p.is_file()}
        second = invoke('init_project.py', '--project', self.project, '--asset-policy', 'mixed')
        self.assertNotEqual(second.returncode, 0)
        after = {str(p.relative_to(self.project)): p.read_bytes() for p in self.project.rglob('*') if p.is_file()}
        self.assertEqual(after, before)

    def test_regular_file_destination_is_not_replaced(self):
        self.project.write_text('original', encoding='utf-8')
        result = invoke('init_project.py', '--project', self.project)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.project.read_text(encoding='utf-8'), 'original')

    def test_symbolic_link_destination_is_rejected(self):
        external = self.root / 'external'
        external.mkdir()
        try:
            self.project.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f'Platform does not permit symlink creation: {exc}')
        result = invoke('init_project.py', '--project', self.project)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(list(external.iterdir()))


class DoctorTests(TemporaryProject):
    def test_invalid_explicit_blender_never_falls_back(self):
        missing = self.root / 'missing blender'
        # A real Blender on PATH must not rescue an explicitly invalid selection.
        with mock.patch.object(doctor.shutil, 'which', side_effect=lambda name: sys.executable if name == 'blender' else None):
            self.assertIsNone(doctor.find_blender(str(missing)))

    def test_cli_missing_blender_reports_missing_not_ready(self):
        result = invoke('doctor.py', '--blender', self.root / 'missing blender', '--project', self.project, '--probe')
        self.assertNotEqual(result.returncode, 0)
        report = json.loads(result.stdout)
        self.assertIsNone(report['blender']['path'])
        self.assertEqual(report['readiness']['executable'], 'missing')
        for key in ('bpy', 'mcp', 'render', 'visual_review'):
            self.assertEqual(report['readiness'][key], 'not_tested')
        self.assertFalse(self.project.exists())

    def test_output_is_written_but_existing_report_requires_opt_in(self):
        report_path = self.root / 'report.json'
        result = invoke('doctor.py', '--blender', self.root / 'missing', '--output', report_path)
        self.assertTrue(report_path.is_file(), result.stderr)
        self.assertEqual(json.loads(report_path.read_text())['readiness']['executable'], 'missing')
        report_path.write_text('preserve user report', encoding='utf-8')
        again = invoke('doctor.py', '--blender', self.root / 'missing', '--output', report_path)
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual(report_path.read_text(encoding='utf-8'), 'preserve user report')

    def test_bad_timeout_is_rejected_before_probe(self):
        result = invoke('doctor.py', '--timeout', '0', '--blender', sys.executable, '--probe')
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.project.exists())


class RunnerTests(TemporaryProject):
    def setUp(self):
        super().setUp()
        self.project.mkdir()
        self.script = self.project / 'script 空格 $.py'
        self.script.write_text('# Script identity only; the fake process does not execute bpy.\n', encoding='utf-8')
        self.blend = self.project / 'input 空格 $.blend'
        self.blend.write_bytes(b'fixture input identity only')
        self.fake = self.root / 'fake blender.py'
        self.fake.write_text(textwrap.dedent('''\
            import json
            import sys
            import time
            argv = sys.argv[1:]
            tail = argv[argv.index('--') + 1:] if '--' in argv else []
            print('FAKE_BLENDER_ARGV=' + json.dumps(argv, ensure_ascii=False), flush=True)
            print('fake process stderr', file=sys.stderr, flush=True)
            if tail and tail[0] == 'timeout':
                time.sleep(30)
            if tail and tail[0] == 'failure':
                raise SystemExit(7)
        '''), encoding='utf-8')

    def launch_fake(self, argv, **kwargs):
        # A Python fake runs through the interpreter on every OS; no executable
        # wrapper, .bat launcher, shell, Blender install or network is required.
        self.assertIsInstance(argv, list)
        self.assertEqual(Path(argv[0]), self.fake.resolve())
        return host_common.popen_group([sys.executable, str(self.fake), *argv[1:]], **kwargs)

    def run_fake(self, *tail: str, timeout: float = 5, label: str = 'smoke'):
        with mock.patch.object(runner, 'popen_group', side_effect=self.launch_fake):
            return runner.run_job(self.project, self.script, self.blend, self.fake, list(tail), timeout, label)

    def assert_run_record(self, record, directory, status):
        saved = json.loads((directory / 'run.json').read_text(encoding='utf-8'))
        self.assertEqual(saved, record)
        self.assertEqual(saved['status'], status)
        self.assertEqual(saved['visual_review'], 'not_performed')
        self.assertIsNotNone(saved['finished_at'])
        self.assertEqual(saved['script_sha256'], hashlib.sha256(self.script.read_bytes()).hexdigest())
        self.assertEqual(saved['source_blend_sha256'], hashlib.sha256(self.blend.read_bytes()).hexdigest())
        self.assertTrue((directory / 'stdout.log').is_file())
        self.assertTrue((directory / 'stderr.log').is_file())
        self.assertTrue(directory.resolve().is_relative_to(self.project.resolve()))
        return saved

    def test_build_command_preserves_argument_boundaries_and_file_order(self):
        arguments = ['--label', '中文 value $HOME', '$(touch should-not-exist)', '`echo NO`', '--another=x y']
        command = runner.build_command(self.fake, self.script, self.blend, arguments)
        self.assertIsInstance(command, list)
        self.assertEqual(command[command.index('--') + 1:], arguments)
        self.assertIn(str(self.script), command)
        self.assertIn(str(self.blend), command)
        self.assertLess(command.index('--disable-autoexec'), command.index(str(self.blend)))
        self.assertLess(command.index(str(self.blend)), command.index('--python'))
        self.assertEqual(command[command.index('--python-exit-code') + 1], '1')

    def test_real_fake_process_success_keeps_literals_and_logs(self):
        injection_marker = self.project / 'unexpected-shell-file'
        payload = f'$(touch "{injection_marker}")'
        args = ['success', '空间和 dollars $HOME', payload, '`touch unexpected-shell-file`']
        record, directory = self.run_fake(*args)
        saved = self.assert_run_record(record, directory, 'succeeded')
        self.assertEqual(saved['returncode'], 0)
        line = next(line for line in (directory / 'stdout.log').read_text(encoding='utf-8').splitlines() if line.startswith('FAKE_BLENDER_ARGV='))
        observed = json.loads(line.split('=', 1)[1])
        self.assertEqual(observed[observed.index('--') + 1:], args)
        self.assertIn('fake process stderr', (directory / 'stderr.log').read_text(encoding='utf-8'))
        self.assertFalse(injection_marker.exists())

    def test_real_fake_process_failure_preserves_returncode_and_logs(self):
        record, directory = self.run_fake('failure')
        saved = self.assert_run_record(record, directory, 'failed')
        self.assertEqual(saved['returncode'], 7)
        self.assertGreater((directory / 'stdout.log').stat().st_size, 0)

    def test_real_fake_process_timeout_preserves_partial_log_and_status(self):
        record, directory = self.run_fake('timeout', timeout=0.3)
        saved = self.assert_run_record(record, directory, 'timed_out')
        self.assertNotEqual(saved['returncode'], 0)
        self.assertIn('FAKE_BLENDER_ARGV=', (directory / 'stdout.log').read_text(encoding='utf-8'))

    def test_repeated_label_creates_distinct_runs_and_preserves_prior_logs(self):
        first, first_dir = self.run_fake('success', label='repeat')
        before = (first_dir / 'run.json').read_bytes()
        second, second_dir = self.run_fake('failure', label='repeat')
        self.assertNotEqual(first_dir, second_dir)
        self.assertEqual((first_dir / 'run.json').read_bytes(), before)
        self.assertEqual(first['status'], 'succeeded')
        self.assertEqual(second['status'], 'failed')

    def test_invalid_label_is_rejected_without_running_or_creating_logs(self):
        for label in ('../escape', '', 'a/b', 'a' * 41, '空格'):
            with self.subTest(label=label), mock.patch.object(runner, 'popen_group') as spawn:
                with self.assertRaises(ValueError):
                    runner.run_job(self.project, self.script, None, self.fake, [], 3, label)
                spawn.assert_not_called()
        self.assertFalse((self.project / 'review').exists())

    def test_missing_script_is_rejected_without_running(self):
        with mock.patch.object(runner, 'popen_group') as spawn:
            with self.assertRaises(ValueError):
                runner.run_job(self.project, self.project / 'absent.py', None, self.fake, [], 3, 'missing')
            spawn.assert_not_called()
        self.assertFalse((self.project / 'review').exists())

    def test_missing_blend_is_rejected_without_running(self):
        with mock.patch.object(runner, 'popen_group') as spawn:
            with self.assertRaises(ValueError):
                runner.run_job(self.project, self.script, self.project / 'absent.blend', self.fake, [], 3, 'missing')
            spawn.assert_not_called()
        self.assertFalse((self.project / 'review').exists())

    def test_escaped_run_directory_is_rejected_without_external_mutation(self):
        external = self.root / 'external'
        external.mkdir()
        try:
            (self.project / 'review').symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f'Platform does not permit symlink creation: {exc}')
        with mock.patch.object(runner, 'popen_group') as spawn:
            with self.assertRaises(ValueError):
                runner.run_job(self.project, self.script, None, self.fake, [], 3, 'escape')
            spawn.assert_not_called()
        self.assertEqual(list(external.iterdir()), [])

    def test_cli_invalid_label_reports_failure_before_launch(self):
        result = invoke('run_blender.py', '--project', self.project, '--script', self.script, '--blender', sys.executable, '--label', '../escape')
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.project / 'review').exists())


if __name__ == '__main__':
    unittest.main()
