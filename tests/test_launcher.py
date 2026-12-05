import os
import json
import stat
import socket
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


    def enable_startup(self):
        (self.path / 'jq').unlink()
        (self.path / 'jq').symlink_to(shutil.which('jq'))
        for name in ('mkdir', 'mktemp', 'mv', 'rm'):
            (self.path / name).symlink_to(shutil.which(name))

    def test_startup_set_list_unset_and_profiles(self):
        self.enable_startup()
        self.assertEqual(self.run_dws('full', 'startup', 'list').stdout.strip(), '{}')
        for target, wd, cmd in [('dev', '~/hermes agent', 'make tui'),
                                ('logs', '.', 'printf "hello; world"')]:
            result = self.run_dws('full', 'startup', 'set', target, wd, cmd)
            self.assertEqual(result.returncode, 0, result.stderr)
        config = self.config / 'dws/startup-full.json'
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o600)
        saved = json.loads(self.run_dws('full', 'startup', 'list').stdout)
        self.assertEqual(saved['dev'], {'working_directory': '~/hermes agent', 'command': 'make tui'})
        self.assertIn('logs', saved)
        self.assertEqual(self.run_dws('minimal', 'startup', 'list').stdout.strip(), '{}')
        self.assertEqual(self.run_dws('full', 'startup', 'unset', 'dev').returncode, 0)
        self.assertEqual(list(json.loads(config.read_text())), ['logs'])

    def test_startup_runs_command_in_working_directory(self):
        self.enable_startup()
        wd = self.home / 'hermes agent'
        wd.mkdir()
        result = self.run_dws('full', 'startup', 'set', 'dev', '~/hermes agent', 'pwd; printf "%s\\n" "hello world"')
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.run_dws('full', 'startup', 'run', 'dev')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(wd), result.stdout)
        self.assertIn('hello world', result.stdout)

    def test_startup_propagates_failure_and_keeps_pane(self):
        self.enable_startup()
        shell = self.home / 'test-shell'
        shell.write_text('#!/bin/sh\nprintf "shell: %s\\n" "$PWD"\n')
        shell.chmod(0o755)
        self.env['SHELL'] = str(shell)
        wd = self.home / 'agent'
        wd.mkdir()
        self.assertEqual(self.run_dws('full', 'startup', 'set', 'dev', str(wd), 'exit 17').returncode, 0)
        self.assertEqual(self.run_dws('full', 'startup', 'run', 'dev').returncode, 17)
        result = self.run_dws('full', 'startup', 'pane', 'dev')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('exit 17', result.stderr)
        self.assertIn(f'shell: {wd}', result.stdout)

    def test_startup_missing_directory_does_not_run_command(self):
        self.enable_startup()
        shell = self.home / 'test-shell'
        shell.write_text('#!/bin/sh\necho shell-started\n')
        shell.chmod(0o755)
        self.env['SHELL'] = str(shell)
        marker = self.home / 'ran'
        self.assertEqual(self.run_dws('full', 'startup', 'set', 'dev', '~/absent', f': > "{marker}"').returncode, 0)
        result = self.run_dws('full', 'startup', 'pane', 'dev')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('cannot enter', result.stderr)
        self.assertIn('shell-started', result.stdout)
        self.assertFalse(marker.exists())

    def test_startup_rejects_invalid_config_and_target(self):
        self.enable_startup()
        self.assertEqual(self.run_dws('full', 'startup', 'set', 'unknown', '.', 'pwd').returncode, 2)
        config = self.config / 'dws/startup-full.json'
        config.write_text('{"dev": {"command": 17}}')
        result = self.run_dws('full', 'startup', 'set', 'git', '.', 'pwd')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(config.read_text(), '{"dev": {"command": 17}}')

    def fake_tmux(self, existing=False, size='40 160'):
        for name in ('basename', 'tr', 'sha256sum'):
            (self.path / name).symlink_to(shutil.which(name))
        self.env['TMUX'] = '/tmp/tmux-test/dws-full,1,0'
        self.env['TMUX_LOG'] = str(self.home / 'tmux-log')
        tmux = self.path / 'tmux'
        tmux.write_text('#!/usr/bin/python3\n'
                        'import json, os, sys\n'
                        'args = sys.argv[1:]\n'
                        'with open(os.environ["TMUX_LOG"], "a") as f: f.write(json.dumps(args) + "\\n")\n'
                        f'if "has-session" in args: sys.exit({0 if existing else 1})\n'
                        f'if "display-message" in args: print({size!r})\n')
        tmux.chmod(0o755)

    def tmux_calls(self):
        return [json.loads(line)[4:] for line in (self.home / 'tmux-log').read_text().splitlines()]

    def test_new_session_horizontal_split_and_startup_targets(self):
        self.fake_tmux()
        result = self.run_dws('full', 'open', str(self.home))
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.tmux_calls()
        new = next(c for c in calls if c[0] == 'new-session')
        self.assertEqual(new[2:6], ['-x', '160', '-y', '40'])
        split = next(c for c in calls if c[0] == 'split-window')
        self.assertEqual(split[1:4], ['-h', '-l', '50'])
        self.assertEqual(split[-1], 'exec dws startup pane dev')
        self.assertEqual([c[-1] for c in calls if c[0] == 'new-window'],
                         [f'exec dws startup pane {w}' for w in ('git', 'k8s', 'infra', 'logs', 'ssh', 'tests')])

    def test_narrow_terminal_uses_half_width(self):
        self.fake_tmux(size='24 60')
        result = self.run_dws('full', 'open', str(self.home))
        self.assertEqual(result.returncode, 0, result.stderr)
        split = next(c for c in self.tmux_calls() if c[0] == 'split-window')
        self.assertEqual(split[1:4], ['-h', '-l', '30'])

    def test_reattach_refreshes_wsl_interop_socket(self):
        self.fake_tmux(existing=True)
        sock = socket.socket(socket.AF_UNIX)
        self.addCleanup(sock.close)
        path = str(self.home / 'interop')
        sock.bind(path)
        self.env['WSL_INTEROP'] = path
        result = self.run_dws('full', 'open', str(self.home))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(['set-environment', '-g', 'WSL_INTEROP', path], self.tmux_calls())

    def test_new_epoch_uses_new_socket_and_refuses_nesting_old_server(self):
        self.fake_tmux()
        (self.config / 'dws/tmux-epoch').write_text('2\n')
        result = self.run_dws('full', 'open', '--new', str(self.home))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('new sessions use dws-full-2', result.stderr)
        self.env['TMUX'] = '/tmp/tmux-test/dws-full-2,1,0'
        result = self.run_dws('full', 'open', '--new', str(self.home))
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(line) for line in (self.home / 'tmux-log').read_text().splitlines()]
        self.assertTrue(all(call[:2] == ['-L', 'dws-full-2'] for call in calls))

    def test_open_new_creates_distinct_session(self):
        self.fake_tmux()
        result = self.run_dws('full', 'open', '--new', str(self.home))
        self.assertEqual(result.returncode, 0, result.stderr)
        new = next(c for c in self.tmux_calls() if c[0] == 'new-session')
        self.assertRegex(new[new.index('-s') + 1], r'-[0-9a-f]{8}-[0-9]+-[0-9]+$')

    def test_update_dispatches_without_editor(self):
        (self.config / 'dws-nvim-minimal/init.lua').unlink()
        helper = self.home / '.local/bin/dws-update'
        helper.parent.mkdir(parents=True)
        helper.write_text('#!/bin/sh\nprintf "update-dispatched\\n"\n')
        helper.chmod(0o755)
        result = self.run_dws('minimal', 'update')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'update-dispatched')
        self.assertEqual(self.run_dws('minimal', 'update', 'unexpected').returncode, 2)

    def test_reattach_does_not_restart_panes(self):
        self.fake_tmux(existing=True)
        result = self.run_dws('full', 'open', str(self.home))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([c[0] for c in self.tmux_calls()], ['has-session', 'switch-client'])


if __name__ == '__main__':
    unittest.main()
