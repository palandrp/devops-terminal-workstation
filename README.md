# DevOps Terminal Workstation — v0.1.0

Portable Linux terminal workspace: Neovim + LazyVim + tmux, provisioned with Ansible. Full workstation and plugin-free minimal profiles. Designed for normal, sudo-capable users on trusted Linux machines (including WSL2), not production cluster nodes by default.

## Quick start

Extract this repository into the **Linux filesystem**, not `/mnt/c` under WSL:

```bash
cd ~/devops-terminal-workstation
./bootstrap.sh --profile full
export PATH="$HOME/.local/bin:$PATH"
dws doctor
cd ~/your-project
dws
```

Or use `~/.local/bin/dws` directly. For repeated use, add `export PATH="$HOME/.local/bin:$PATH"` to your own shell startup file. The installer deliberately does not edit shell startup files. For Bash this is typically `~/.bashrc`.

Remote server / low-resource VM:

```bash
./bootstrap.sh --profile minimal
dws open /path/to/project
```

Use `--no-warmup` to postpone plugin initialization (Full only). `dws sync` retries plugin installation. On a first launch, wait for Lazy/Mason to finish downloads; use `:LazyHealth` and `:Mason` to see issues. Open representative files and verify language servers with `:LspInfo` or `:checkhealth vim.lsp`. Language tools can require Go, Python venv, Java or other language-specific prerequisites. For Go debugging, install Go separately; Docker/AWS/Kubernetes/Terraform CLIs and credentials are deliberately not provisioned.

## Profiles

| Feature | Full | Minimal |
|---|---|---|
| Neovim, tmux, git, jq | yes | yes |
| LazyVim, syntax, LSP, autocomplete, Git UI | yes | no |
| Language extras: YAML, Helm, Ansible, Terraform, Docker, Go, Python, JSON, Markdown | yes | no |
| DAP/testing framework | yes; adapters/toolchains vary | no |
| Node, Tree-sitter CLI, rg/fd | yes | no new installs |
| K9s, Lazygit, Lazydocker | best effort | no new installs |
| Existing configs untouched | yes | yes |

Use `DWS_PROFILE=minimal dws edit file.yaml` on a Full host. Reinstalling another profile does not uninstall packages or kill sessions. Full and Minimal have independent Neovim data/config and separate tmux sockets. `dws open` creates or reattaches a session identified by the project path, with editor, shell and separate Git/K8s/infra/logs/SSH/tests windows. Operational commands are never run automatically against a cluster.

## Daily usage

```bash
dws                      # current project workspace
dws open ~/src/my-app    # specific project
dws edit values.yaml    # direct editor, no new tmux session
dws doctor              # installed tool paths and basic health
dws list                # sessions for active profile
dws sync                # install/restore full plugins
```

| Key | Action |
|---|---|
| Ctrl-a d | detach tmux (processes keep running while host survives) |
| Ctrl-a 1..7 | switch project windows |
| Ctrl-a w | choose window |
| Ctrl-a \| / Ctrl-a - | split right / below |
| Ctrl-a h/j/k/l | select pane |
| Ctrl-a r | reload private tmux config |
| Space Space | LazyVim search files |
| Space e | LazyVim file explorer |
| Space / | LazyVim search text |
| gd / gr / K | definition / references / hover, where LSP supports |
| Space D h | Neovim health |
| Space D m | Mason UI |
| Space D l | Lazy UI |
| Space c f | format explicitly (if supported) |

Minimal supports `Space e` explorer, `Space w` save, `Space q` quit, `Space t` terminal, `Space ff` Vim find. Smart Ctrl-h/j/k/l pane integration is for Full; use prefix h/j/k/l in Minimal for tmux.

## Supported environment and constraints

Design targets: Ubuntu 22.04/24.04, Debian 12/13, Oracle Linux / RHEL-compatible 9, x86_64 and aarch64, with sudo, current system updates, GitHub/Node/PyPI/npm access. Fedora may work but is not tested. Not universal Linux support: Alpine/musl, older glibc, air-gapped hosts, non-sudo accounts and root are not supported. Oracle Linux 9 needs available Python 3.11 packages for the Ansible controller; if unavailable update the host or use a supported distro. Old tmux or compiler versions may limit Full. Use a UTF-8 terminal with Nerd Font installed on the client for correct icon rendering. WSL clipboard integration is deliberately not forced. No Microsoft editor is installed; some third-party language tools may be Microsoft-origin, e.g. JSON LSP or debugger adapters.

## Ownership and changes

- Bootstrap installs OS packages via sudo; Ansible roles manage dependencies and user files. No `curl | bash`, no root-run editor, no modification of current Kubernetes config, SSH credentials, Git settings, shell config, or existing Vim/Neovim/tmux namespaces.
- Namespaced config: `~/.config/dws`, `~/.config/dws-nvim-full`, `~/.config/dws-nvim-minimal`. Data/tools: `~/.local/share/dws`. XDG overrides honored. Launcher: `~/.local/bin/dws`. The launcher and managed config are backed up on replacement; keep custom edits in profile `local.lua` or the repository.
- Do not run on a machine with a pre-existing unrelated `dws` command without reviewing collision risk. The installer may replace the launcher, retaining a backup.
- Full installs and executes upstream plugins and downloads binaries. Trust the selected upstream projects; use Minimal on sensitive hosts or use policy-approved packages instead.
- See [version policy](locks/README.md), [operations](docs/OPERATIONS.md) and [validation](docs/VALIDATION.md).

## After first successful installation

Create your own private Git repository, push this project, and capture the plugin lock:

```bash
dws lock "$PWD" # execute from this repo, Full profile
git add locks/lazy-lock.json
git commit -m 'Lock full workstation plugins'
```

On subsequent hosts: clone your repository and execute `./bootstrap.sh --profile full` or `--profile minimal`. There is no remote URL preconfigured; you own the repository. See `docs/OPERATIONS.md` for update and rollback notes.

Optional `btop` is attempted via distro packages, without enabling extra RPM repositories. Yazi, Atuin, tmux-resurrect/continuum and AI assistants are deferred from v0.1.0; the initial release favors a small working base. tmux session persistence is live-process persistence, not reboot restoration.
