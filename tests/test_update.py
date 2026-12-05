import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
UPDATER = ROOT / 'scripts/update.sh'


@unittest.skipIf(os.geteuid() == 0, 'updater requires a non-root user')
class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = pathlib.Path(self.temp.name)
        self.repo = self.home / 'repo'
        self.repo.mkdir()
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.email', 'dws@test.invalid')
        self.git('config', 'user.name', 'DWS test')
        self.config = self.home / '.config'
        self.data = self.home / '.local/share/dws'
        self.state = self.data / 'update'
        (self.config / 'dws').mkdir(parents=True)
        (self.config / 'dws/profile').write_text('minimal\n')
        (self.config / 'dws/tmux.conf').write_text('set -g status on\n')
        (self.config / 'dws/startup-minimal.json').write_text('{"dev": {"command": "true"}}')
        (self.config / 'dws-nvim-minimal').mkdir()
        (self.config / 'dws-nvim-minimal/init.lua').touch()
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.executable(self.bin / 'ansible-playbook', '#!/bin/sh\nexit 0\n')
        self.executable(self.bin / 'tmux', '#!/bin/sh\nprintf "%s\\n" "$*" >> "$TMUX_LOG"\nexit 0\n')
        self.env = {**os.environ, 'HOME': str(self.home), 'PATH': str(self.bin) + ':' + os.environ['PATH'],
                    'XDG_CONFIG_HOME': str(self.config), 'XDG_DATA_HOME': str(self.data.parent),
                    'DWS_UPDATE_REPOSITORY': str(self.repo), 'BOOT_LOG': str(self.home / 'bootstrap.log'),
                    'TMUX_LOG': str(self.home / 'tmux.log')}
        self.env.pop('DWS_LAZY_ROOT', None)
        self.write('VERSION', '0.1.4\n')
        self.write('scripts/update.sh', '# updater protocol\n')
        self.write('locks/tmux-server-epoch', '1\n')
        self.write('bootstrap.sh', '#!/bin/sh\nprintf "%s\\n" "$*" >> "$BOOT_LOG"\nif [ -n "$DWS_LAZY_ROOT" ]; then touch "$DWS_LAZY_ROOT/new-plugin"; fi\nexit ${FAIL_BOOT:-0}\n')
        self.write('roles/workspace/files/bin/dws', 'initial\n')
        self.commit('initial')

    def executable(self, path, content):
        path.write_text(content)
        path.chmod(0o755)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True).strip()

    def write(self, path, content):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-qm', message)
        return self.git('rev-parse', 'HEAD')

    def update(self, **env):
        return subprocess.run(['/bin/bash', str(UPDATER)], cwd=self.repo,
                              env={**self.env, **env}, capture_output=True, text=True, timeout=20)

    def success(self, **env):
        result = self.update(**env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def logs(self, name):
        path = self.home / name
        return path.read_text().splitlines() if path.exists() else []

    def test_initial_then_noop_and_workspace_update(self):
        first = self.git('rev-parse', 'HEAD')
        self.success()
        self.assertEqual((self.state / 'installed').read_text(), first + ' minimal\n')
        self.assertEqual(self.logs('bootstrap.log'), ['--profile minimal --no-activate --no-warmup'])
        self.assertIn('up to date', self.success().stdout)
        self.write('roles/workspace/files/bin/dws', 'changed\n')
        target = self.commit('workspace')
        self.write('roles/workspace/files/bin/dws', 'uncommitted user edit\n')
        self.success()
        self.assertEqual(self.logs('bootstrap.log')[-1], '--profile minimal --no-activate --workspace-only --no-warmup')
        self.assertEqual((self.state / 'installed').read_text(), target + ' minimal\n')
        self.assertEqual((self.repo / 'roles/workspace/files/bin/dws').read_text(), 'uncommitted user edit\n')
        self.assertEqual(self.git('rev-parse', 'HEAD'), target)
        self.assertEqual((self.config / 'dws/profile').read_text(), 'minimal\n')
        self.assertEqual((self.config / 'dws/startup-minimal.json').read_text(), '{"dev": {"command": "true"}}')
        self.assertEqual(self.logs('tmux.log'), [
            f'-L dws-{profile} {command}' for _ in range(2) for profile in ('full', 'minimal')
            for command in ('list-sessions', f'source-file {self.config}/dws/tmux.conf')])

    def test_documentation_only_advances_revision_without_deploy(self):
        self.success()
        self.write('README.md', 'docs\n')
        target = self.commit('docs')
        self.success()
        self.assertEqual(len(self.logs('bootstrap.log')), 1)
        self.assertEqual((self.state / 'installed').read_text(), target + ' minimal\n')

    def test_epoch_change_keeps_old_servers_and_selects_new(self):
        self.success()
        before = self.logs('tmux.log')
        self.write('locks/tmux-server-epoch', '2\n')
        self.commit('server generation')
        self.success()
        self.assertEqual(self.logs('tmux.log'), before)
        self.assertEqual((self.config / 'dws/tmux-epoch').read_text(), '2\n')
        self.write('roles/workspace/files/bin/dws', 'changed\n')
        self.commit('workspace on new server')
        self.success()
        self.assertIn('-L dws-full-2 list-sessions', self.logs('tmux.log'))
        self.assertIn('-L dws-minimal-2 list-sessions', self.logs('tmux.log'))

    def test_dependency_change_runs_full_bootstrap(self):
        self.success()
        self.write('locks/tools.json', '{}\n')
        self.commit('tools')
        self.success()
        self.assertNotIn('--workspace-only', self.logs('bootstrap.log')[-1])

    def test_failure_keeps_old_state_and_retry(self):
        self.success()
        previous = (self.state / 'installed').read_text()
        self.write('roles/workspace/files/bin/dws', 'changed\n')
        target = self.commit('update')
        self.assertNotEqual(self.update(FAIL_BOOT='9').returncode, 0)
        self.assertEqual((self.state / 'installed').read_text(), previous)
        self.assertEqual(len(self.logs('tmux.log')), 4)
        self.success()
        self.assertEqual((self.state / 'installed').read_text(), target + ' minimal\n')

    def test_full_stages_plugins_and_preserves_old_tree_and_active_profile(self):
        (self.config / 'dws-nvim-full').mkdir()
        (self.config / 'dws-nvim-full/init.lua').touch()
        old = self.data.parent / 'dws-nvim-full/lazy'
        old.mkdir(parents=True)
        (old / 'old-plugin').write_text('unchanged')
        self.success()
        pointer = self.config / 'dws/lazy-root'
        first = pathlib.Path(pointer.read_text().strip())
        self.assertEqual((first / 'old-plugin').read_text(), 'unchanged')
        self.assertTrue((first / 'new-plugin').is_file())
        self.assertFalse((old / 'new-plugin').exists())
        self.assertEqual((self.config / 'dws/profile').read_text(), 'minimal\n')
        self.write('roles/workspace/files/nvim-full/init.lua', 'new\n')
        self.commit('plugin config')
        self.success()
        second = pathlib.Path(pointer.read_text().strip())
        self.assertNotEqual(first, second)
        self.assertTrue(first.is_dir())
        self.assertTrue(second.is_dir())
        self.assertEqual(self.logs('bootstrap.log')[-1], '--profile full --no-activate --workspace-only')

    def test_non_fast_forward_is_refused(self):
        initial = self.git('rev-parse', 'HEAD')
        self.success()
        self.write('README.md', 'next\n')
        self.commit('next')
        self.success()
        self.git('reset', '--hard', initial)
        result = self.update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('not a fast-forward', result.stderr)

    @unittest.skipUnless(shutil.which('tmux'), 'tmux not installed')
    def test_live_tmux_preserves_server_and_pane(self):
        (self.bin / 'tmux').unlink()
        socket_dir = self.home / 'sockets'
        socket_dir.mkdir(mode=0o700)
        self.env['TMUX_TMPDIR'] = str(socket_dir)
        self.env.pop('TMUX', None)
        self.env.pop('TMUX_PANE', None)
        tmux = ['tmux', '-L', 'dws-minimal', '-f', '/dev/null']
        def call(*args):
            return subprocess.check_output(tmux + list(args), env=self.env, text=True).strip()
        call('new-session', '-d', '-s', 'sentinel', 'sleep 600')
        self.addCleanup(lambda: subprocess.run(tmux + ['kill-server'], env=self.env, capture_output=True))
        before = call('display-message', '-p', '-t', 'sentinel', '#{pid}:#{pane_pid}')
        (self.config / 'dws/tmux.conf').write_text('set -g status-right "updated"\n')
        self.success()
        self.assertEqual(call('display-message', '-p', '-t', 'sentinel', '#{pid}:#{pane_pid}'), before)
        self.assertEqual(call('show-options', '-gv', 'status-right'), 'updated')
        call('new-session', '-d', '-s', 'new', 'sleep 600')
        self.assertEqual(call('show-options', '-Av', '-t', 'new', 'status-right'), 'updated')

    def test_concurrent_update_refused(self):
        import fcntl
        self.state.mkdir(parents=True)
        with (self.state / 'lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.update()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Another DWS update', result.stderr)


if __name__ == '__main__':
    unittest.main()
