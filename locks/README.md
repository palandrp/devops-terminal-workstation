# Version policy

`tools.json` pins the downloaded releases; distro packages intentionally follow the OS repositories. `lazy.nvim` and LazyVim are pinned by release tag. Other plugins resolve on first install, then Lazy records their commits. The first successful full workstation is the lock authority:

```bash
dws lock "$PWD"
git add locks/lazy-lock.json
git commit -m 'Lock resolved Neovim plugins'
```

Subsequent bootstrap runs copy this file and restore commits. Mason packages, parser grammars and distro dependencies have independent lifecycles and are not fully pinned by this lock. Do not claim bit-for-bit reproducibility. Review upstream changes before updating. `dws sync` is install/restore, not an automatic update. Binary digests are obtained from the upstream release API / Node SHASUMS over HTTPS (not independently signed or embedded in this repository).
