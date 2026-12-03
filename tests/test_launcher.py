import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / 'roles/workspace/files/bin/dws'


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = pathlib.Path(self.temp.name)
        self.config = self.home / '.config'
        self.bin = self.home / '.local/share/dws/bin'
        self.bin.mkdir(parents=True)
        self.path = self.home / 'path'
        self.path.mkdir()
        for name in ('cat', 'readlink', 'dirname', 'sed'):
            (self.path / name).symlink_to(shutil.which(name))
        for name in ('git', 'tmux', 'jq'):
            self.tool(name, self.path)
        self.tool('nvim', self.bin)
        (self.config / 'dws').mkdir(parents=True)
        (self.config / 'dws/tmux.conf').touch()
        for profile in ('minimal', 'full'):
            directory = self.config / f'dws-nvim-{profile}'
            directory.mkdir()
            (directory / 'init.lua').touch()
        self.env = {'HOME': str(self.home), 'PATH': str(self.path), 'LC_ALL': 'C'}

    def tool(self, name, directory, exit_code=0):
        target = directory / name
        target.write_text(f'#!/bin/sh\nexit {exit_code}\n')
        target.chmod(0o755)

    def run_dws(self, profile, *args):
        return subprocess.run(['/bin/bash', str(LAUNCHER), *args],
                              env={**self.env, 'DWS_PROFILE': profile},
                              capture_output=True, text=True)

    def full_tools(self):
        for name in ('rg', 'fd', 'node', 'npm', 'tree-sitter', 'cc', 'make'):
            self.tool(name, self.bin)

    def test_minimal_without_full_tools(self):
        result = self.run_dws('minimal', 'doctor')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('PASS: required paths and tools', result.stdout)
        self.assertNotIn('tree-sitter', result.stdout)

    def test_full_optional_tools_do_not_fail(self):
        self.full_tools()
        result = self.run_dws('full', 'doctor')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r'ABSENT\s+k9s\s+optional')
        self.assertRegex(result.stdout, r'ABSENT\s+kubectl\s+external')

    def test_full_missing_required_tool(self):
        self.full_tools()
        (self.bin / 'node').unlink()
        result = self.run_dws('full', 'doctor')
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stdout, r'MISSING\s+node\s+required')
        self.assertIn('FAIL: 1 required checks failed', result.stderr)

    def test_missing_config_and_editor_reported(self):
        (self.bin / 'nvim').unlink()
        (self.config / 'dws-nvim-minimal/init.lua').unlink()
        result = self.run_dws('minimal', 'doctor')
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stdout, r'MISSING\s+nvim\s+')
        self.assertRegex(result.stdout, r'MISSING\s+init.lua\s+')

    def test_broken_editor_fails_doctor(self):
        self.tool('nvim', self.bin, exit_code=9)
        result = self.run_dws('minimal', 'doctor')
        self.assertEqual(result.returncode, 1)

    def test_sync_propagates_editor_failure(self):
        self.tool('nvim', self.bin, exit_code=7)
        self.assertEqual(self.run_dws('full', 'sync').returncode, 7)

    def test_minimal_rejects_sync(self):
        self.assertEqual(self.run_dws('minimal', 'sync').returncode, 2)


if __name__ == '__main__':
    unittest.main()
