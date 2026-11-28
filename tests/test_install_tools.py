import importlib.util
import io
import pathlib
import tarfile
import tempfile
import unittest
from unittest.mock import patch

PATH = pathlib.Path(__file__).resolve().parents[1]/'scripts/install_tools.py'
spec = importlib.util.spec_from_file_location('install_tools', PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class InstallerTests(unittest.TestCase):
    def test_github_asset_digest(self):
        payload = b'{"assets":[{"name":"File.tar.gz","digest":"sha256:abc","browser_download_url":"https://example.org/file"}]}'
        with patch.object(m, 'read', return_value=payload):
            self.assertEqual(m.github_asset({'repo':'a/b','tag':'v1'}, ['file.tar.gz']), ('File.tar.gz','https://example.org/file','abc'))
    def test_missing_digest_fails_closed(self):
        payload = b'{"assets":[{"name":"file","digest":null}]}'
        with patch.object(m, 'read', return_value=payload), self.assertRaises(RuntimeError):
            m.github_asset({'repo':'a/b','tag':'v1'}, ['file'])
    def test_single_binary(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d); archive=p/'a.tar.gz'
            with tarfile.open(archive,'w:gz') as tar:
                item=tarfile.TarInfo('folder/rg'); item.size=4; tar.addfile(item,io.BytesIO(b'test'))
            m.single_binary(archive,'rg',p/'rg')
            self.assertEqual((p/'rg').read_bytes(),b'test')
            self.assertTrue((p/'rg').stat().st_mode & 0o111)
    @unittest.skipUnless(hasattr(tarfile,'data_filter'),'tar security filter unavailable')
    def test_archive_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d); archive=p/'a.tar.gz'; out=p/'out'; out.mkdir()
            with tarfile.open(archive,'w:gz') as tar:
                item=tarfile.TarInfo('../escaped'); item.size=1; tar.addfile(item,io.BytesIO(b'x'))
            with self.assertRaises(tarfile.FilterError): m.safe_tree(archive,out)
            self.assertFalse((p/'escaped').exists())

if __name__=='__main__': unittest.main()
