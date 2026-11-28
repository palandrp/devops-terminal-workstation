#!/usr/bin/env python3
"""Install pinned upstream releases without root; require published SHA256."""
import gzip
import hashlib
import json
import pathlib
import platform
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]

def read(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'devops-terminal-workstation/1.0', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=90) as response:
        return response.read()

def download(url, path, digest):
    req = urllib.request.Request(url, headers={'User-Agent': 'devops-terminal-workstation/1.0'})
    with urllib.request.urlopen(req, timeout=90) as source, path.open('wb') as target:
        shutil.copyfileobj(source, target)
    with path.open('rb') as stream:
        actual = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            actual.update(chunk)
    if actual.hexdigest().lower() != digest.lower():
        raise RuntimeError('SHA256 mismatch: ' + path.name)

def github_asset(spec, candidates):
    release = json.loads(read(f"https://api.github.com/repos/{spec['repo']}/releases/tags/{spec['tag']}"))
    assets = {a['name'].lower(): a for a in release['assets']}
    asset = next((assets[x.lower()] for x in candidates if x.lower() in assets), None)
    if asset is None:
        raise RuntimeError('asset missing: ' + ', '.join(candidates))
    digest = asset.get('digest') or ''
    if not digest.startswith('sha256:'):
        # Fail closed rather than install an unverifiable executable.
        raise RuntimeError('upstream API does not publish an asset SHA256')
    return asset['name'], asset['browser_download_url'], digest.split(':', 1)[1]

def safe_tree(archive, dest):
    # Standard-library data filter rejects outside paths, special files and unsafe links.
    with tarfile.open(archive) as tar:
        if not hasattr(tarfile, 'data_filter'):
            raise RuntimeError('Python tarfile security updates required (data_filter missing)')
        tar.extractall(dest, filter='data')

def single_binary(archive, name, dest):
    if archive.name.endswith('.zip'):
        with zipfile.ZipFile(archive) as z:
            matches = [n for n in z.namelist() if pathlib.PurePosixPath(n).name in (name, 'tree-sitter-cli') and not n.endswith('/')]
            if len(matches) != 1:
                raise RuntimeError(f'expected one {name} in zip, found {matches}')
            with z.open(matches[0]) as f, dest.open('wb') as out:
                shutil.copyfileobj(f, out)
    elif archive.name.endswith('.tar.gz'):
        with tarfile.open(archive) as t:
            matches = [m for m in t.getmembers() if m.isfile() and pathlib.PurePosixPath(m.name).name == name]
            if len(matches) != 1:
                raise RuntimeError(f'expected one {name} in tar')
            with t.extractfile(matches[0]) as f, dest.open('wb') as out:
                shutil.copyfileobj(f, out)
    else:
        with gzip.open(archive) as f, dest.open('wb') as out:
            shutil.copyfileobj(f, out)
    dest.chmod(0o755)

def install(name, spec, base, arch):
    cpu = 'x86_64' if arch == 'x86_64' else 'arm64'
    fmt = dict(cpu=cpu, rust='x86_64' if cpu == 'x86_64' else 'aarch64', nodecpu='x64' if cpu == 'x86_64' else 'arm64', go='amd64' if cpu == 'x86_64' else 'arm64', rg_libc='musl' if cpu == 'x86_64' else 'gnu', fd_libc='gnu')
    target = base/'tools'/f"{name}-{spec['tag']}"
    links = spec.get('links', {name: name})
    if spec.get('source') == 'node':
        links = {x: 'bin/'+x for x in ('node','npm','npx')}
    if not all((target/p).is_file() for p in links.values()):
        with tempfile.TemporaryDirectory(dir=base/'tools') as temp:
            tmp = pathlib.Path(temp)
            if spec.get('source') == 'node':
                tree = f"node-{spec['tag']}-linux-{fmt['nodecpu']}"
                filename = tree+'.tar.xz'
                url = f"https://nodejs.org/dist/{spec['tag']}/"
                lines = read(url+'SHASUMS256.txt').decode().splitlines()
                digest = next(l.split()[0] for l in lines if l.split()[-1] == filename)
                download(url+filename, tmp/filename, digest)
                safe_tree(tmp/filename, tmp)
                prepared = tmp/tree
            else:
                candidates = spec['asset'].format(**fmt).split('|')
                filename, url, digest = github_asset(spec, candidates)
                download(url, tmp/filename, digest)
                if 'tree' in spec:
                    safe_tree(tmp/filename, tmp)
                    prepared = tmp/spec['tree'].format(**fmt)
                else:
                    prepared = tmp/'payload'; prepared.mkdir()
                    single_binary(tmp/filename, spec['member'], prepared/name)
            if not all((prepared/p).is_file() for p in links.values()):
                raise RuntimeError('incomplete installation')
            if target.exists():
                shutil.rmtree(target)
            prepared.rename(target)
            print(f"INSTALLED {name} {spec['tag']}", flush=True)
    for command, path in links.items():
        link = base/'bin'/command
        wanted = target/path
        if link.is_symlink() and link.resolve() == wanted.resolve():
            continue
        if link.exists() and not link.is_symlink():
            raise RuntimeError(f'will not replace regular file {link}')
        link.unlink(missing_ok=True)
        link.symlink_to(wanted)
    print(f"OK {name} {spec['tag']}", flush=True)

def main():
    base, profile = pathlib.Path(sys.argv[1]), sys.argv[2]
    specs = json.loads((ROOT/'locks/tools.json').read_text())
    arch = platform.machine()
    if arch not in ('x86_64','aarch64'):
        raise RuntimeError('unsupported architecture '+arch)
    for name, spec in specs.items():
        if profile not in spec['profiles']:
            continue
        # Distro tools are sufficient when already installed; avoid extra downloads.
        if name in ('ripgrep','fd'):
            found = shutil.which('rg' if name == 'ripgrep' else 'fd') or (shutil.which('fdfind') if name == 'fd' else None)
            if found:
                cmd = 'rg' if name == 'ripgrep' else 'fd'
                link = base/'bin'/cmd
                if not link.exists() and not link.is_symlink(): link.symlink_to(found)
                print(f'OK {name} system ({found})', flush=True)
                continue
        try:
            install(name, spec, base, arch)
        except Exception as e:
            if spec['required']:
                raise RuntimeError(f'{name}: {e}') from e
            print(f'WARN optional {name}: {e}', flush=True)

if __name__ == '__main__':
    main()
