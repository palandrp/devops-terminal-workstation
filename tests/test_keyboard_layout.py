import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HELPER = ROOT / 'roles/workspace/files/bin/dws-keyboard-layout'


class KeyboardLayoutTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = pathlib.Path(temp.name)
        for name in ('iconv', 'base64', 'timeout'):
            (self.path / name).symlink_to(shutil.which(name))
        self.env = {'PATH': str(self.path), 'HOME': str(self.path)}
        self.tool('uname', '#!/bin/sh\necho 6.8.0-linux\n')

    def tool(self, name, body):
        path = self.path / name
        path.write_text(body)
        path.chmod(0o755)

    def run_helper(self, **env):
        result = subprocess.run(['/bin/bash', str(HELPER)],
                                env={**self.env, **env}, text=True,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        return result.stdout.splitlines()

    def test_headless(self):
        self.assertEqual(self.run_helper(), ['--'])

    def test_ssh_does_not_query_windows(self):
        self.tool('powershell.exe', '#!/bin/sh\necho RU\n')
        self.assertEqual(self.run_helper(WSL_DISTRO_NAME='OL9', SSH_CONNECTION='client'), ['--'])

    def test_wsl_stream_and_encoded_command(self):
        self.tool('powershell.exe', '''#!/usr/bin/python3
import base64, sys
assert sys.argv[1:-1] == ['-NoLogo', '-NoProfile', '-NonInteractive', '-EncodedCommand']
script = base64.b64decode(sys.argv[-1]).decode('utf-16le')
assert 'GetForegroundWindow' in script and 'GetKeyboardLayout($thread)' in script
assert 'GetWindowThreadProcessId($window' in script
assert 'Start-Sleep -Milliseconds 500' in script and '$i -lt 40' in script
sys.stdout.buffer.write(b'EN\\r\\nRU\\r\\nHY\\r\\n#[invalid]\\r\\n')
''')
        self.tool('xkb-switch', '#!/bin/sh\necho us\n')
        self.assertEqual(self.run_helper(WSL_DISTRO_NAME='OL9', DISPLAY=':0'), ['EN', 'RU', 'HY', '--'])

    def test_windows_unavailable(self):
        self.assertEqual(self.run_helper(WSL_DISTRO_NAME='OL9'), ['--'])
        self.tool('powershell.exe', '#!/bin/sh\nexit 1\n')
        self.assertEqual(self.run_helper(WSL_DISTRO_NAME='OL9'), ['--'])

    def test_windows_empty_output(self):
        self.tool('powershell.exe', '#!/bin/sh\nexit 0\n')
        self.assertEqual(self.run_helper(WSL_DISTRO_NAME='OL9'), ['--'])

    def test_wsl_kernel_detection(self):
        self.tool('uname', '#!/bin/sh\necho 6.6.0-microsoft-standard-WSL2\n')
        self.tool('powershell.exe', '#!/bin/sh\necho EN\n')
        self.assertEqual(self.run_helper(), ['EN'])

    def test_x11_layout_variant(self):
        self.tool('xkb-switch', '#!/bin/sh\nprintf "ru(phonetic)\\n"\n')
        self.assertEqual(self.run_helper(DISPLAY=':0'), ['RU'])

    def test_wayland_does_not_use_xwayland_layout(self):
        self.tool('xkb-switch', '#!/bin/sh\necho us\n')
        self.assertEqual(self.run_helper(DISPLAY=':0', WAYLAND_DISPLAY='wayland-0'), ['--'])

    def test_x11_failed_query(self):
        self.tool('xkb-switch', '#!/bin/sh\nexit 1\n')
        self.assertEqual(self.run_helper(DISPLAY=':0'), ['--'])


if __name__ == '__main__':
    unittest.main()
