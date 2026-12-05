# DevOps Terminal Workstation

Neovim, LazyVim and tmux provisioned with Ansible for Linux and WSL2.

## Installation

Target platforms: Ubuntu 22.04/24.04, Debian 12/13, Oracle Linux and RHEL-compatible 9; x86_64/ARM64. Requires a non-root user with sudo, updated system packages and internet access. OL9 requires Python 3.11 packages. Fedora, older distributions, musl and air-gapped environments are not validated. Keep the repository on the Linux filesystem under WSL2.

```sh
./bootstrap.sh --profile full   # workstation
# ./bootstrap.sh --profile minimal  # remote host
export PATH="$HOME/.local/bin:$PATH"
dws doctor
cd ~/your-project
dws
```

Full installation initializes plugins; `--no-warmup` defers this step to `dws sync`. Use a UTF-8 terminal with a Nerd Font for the Full UI. Add the PATH export to your shell configuration if needed.

| Component | Full | Minimal |
|---|---|---|
| Neovim, tmux, Git, jq, syntax highlighting | Yes | Yes |
| LazyVim, LSP, completion, Git UI, DAP, tests | Yes | No |
| Node.js, Tree-sitter CLI, rg, fd | Yes | No new installs |
| Lazygit, K9s, Lazydocker, btop | Optional | No new installs |

Both profiles use independent Neovim namespaces and tmux sockets. `DWS_PROFILE=minimal dws edit file.yaml` overrides the active profile. Reinstalling either profile retains existing sessions and packages.

## Usage

| Command | Action |
|---|---|
| `dws [open [directory]]` | Create or attach project session |
| `dws open --new [directory]` | Create another session for the project |
| `dws update` | Fetch and install upstream updates |
| `dws edit [files]` | Open Neovim directly |
| `dws shell` | Shell with DWS environment |
| `dws list` | List sessions in the active profile |
| `dws doctor` | Check required paths/tools; exit 1 on failure |
| `dws sync` | Install/restore Full plugins |
| `dws lock REPO` | Copy resolved plugin lock into repository |
| `dws startup list` | Show configured startup commands |

Sessions are keyed by project path and contain `dev`, `git`, `k8s`, `infra`, `logs`, `ssh` and `tests` windows. The `dev` window opens Neovim on the left and a 50-column terminal on the right (half-width on terminals narrower than 72 columns). Detach preserves running processes across SSH disconnects, not host reboots. Terminate a session with `tmux -L dws-full kill-session -t SESSION` (use `dws-minimal` for Minimal; add the server epoch suffix for later generations).

| tmux (`Ctrl-a`, then) | LazyVim (`Space` = leader) |
|---|---|
| `d` detach; `w` list windows | `Space Space` find files; `Space e` explorer |
| `1..7` switch windows; `c` new window | `Space /` search; `Space ,` buffers |
| `\|` split right; `-` split below | `gd` definition; `gr` references; `K` hover |
| `h/j/k/l` select pane; `r` reload config | `Space c f` format; `Space D h` health |

Full supports cross-pane `Ctrl-h/j/k/l`, `Space D m` (Mason), `Space D l` (Lazy). Minimal: `Space e/w/q/t/ff` for explorer/save/quit/terminal/find.

## Keyboard layout

The tmux status line displays the input language next to the clock. Under local WSL2, Windows PowerShell queries the foreground window's keyboard layout (e.g. `EN`, `RU`, `HY`); Windows interop must be enabled. Updates are sampled every 500 ms and rendered at most once per second. When focus moves to another Windows application, its input language is reported instead. On native X11, an optional `xkb-switch` reports XKB layout codes (`US`, `RU`, etc.). Remote tmux servers cannot determine the SSH client’s layout; unsupported local environments and failed detectors report `--`. The indicator is intended for local sessions. No keyboard hooks or keystroke capture are used. For an existing session, reload the tmux configuration with `Ctrl-a r` after installation.

## Terminal startup commands

```sh
dws startup set dev "$HOME/hermes-agent-platform" 'make tui'
dws startup list
dws startup set logs . 'journalctl -f'
dws startup unset logs
```

Targets: `dev` (right pane), `git`, `k8s`, `infra`, `logs`, `ssh`, `tests`. Each accepts one Bash command string and a working directory. Absolute paths and `~/` are supported; relative paths resolve from the project root on session creation. Use `.` for the project root. Commands run as the current user with the inherited environment, then leave an interactive shell in the working directory. A failed command or missing directory leaves the pane open with a diagnostic.

Configuration: `$XDG_CONFIG_HOME/dws/startup-<profile>.json` (default `~/.config/dws/`); per-user, per-profile, shared by all projects, retained by bootstrap. Only configure commands trusted to run automatically. No commands are configured by default. New sessions use the saved configuration; reattaching does not rerun it. `dws startup run dev` executes the configured command manually (without changing the calling shell's directory).

To change an existing two-pane `dev` layout without stopping either process, switch to that window and run `tmux select-layout even-horizontal && tmux resize-pane -t 2 -x 50`. tmux can adjust pane widths when the client is resized.

## Toolchain

Full enables language integrations for Ansible, Docker, Go, Helm, JSON, Markdown, Python, Terraform, YAML and Bash. YAML schema associations cover Kubernetes 1.35 manifests under `k8s/` and `manifests/`, GitHub Actions and GitLab CI. Add CRD schemas as needed; validate Helm templates with `helm lint` / `helm template`. Format on save is disabled.

Infrastructure CLIs, credentials, language runtimes and debug adapters may require separate installation. Check `:LazyHealth`, `:Mason`, `:checkhealth vim.lsp` and the relevant filetypes. `dws doctor` checks paths and CLI availability, not LSP or debugger readiness. Infrastructure commands run automatically only if explicitly configured via `dws startup`.

## Managed paths

| Path (default XDG locations) | Contents |
|---|---|
| `~/.config/dws/` | Active profile, tmux config/epoch, startup commands, plugin root |
| `~/.config/dws-nvim-{full,minimal}/` | Neovim configuration |
| `~/.local/share/dws/` | Versioned tools, symlinks, Ansible venv, updater state and plugin generations |
| `~/.local/bin/dws`, `~/.local/bin/dws-keyboard-layout`, `~/.local/bin/dws-update` | Launcher and helpers |

Existing default Vim, Neovim, tmux, shell, Git, SSH and Kubernetes configuration is not modified. Managed files are backed up on replacement, including a pre-existing launcher. Put local editor overrides in the profile's `local.lua` or version them in this repository. XDG config/data overrides are supported.

Bootstrap uses sudo for system packages. Upstream binaries and plugins run as the installing user. Network access: distro repositories, PyPI, GitHub, nodejs.org and language package registries. Use approved dependencies and read-only kubeconfigs on sensitive systems.

## Updates and rollback

```sh
dws update
dws open --new .  # optional: start another session for the same project
```

The updater fetches `main` from `https://github.com/palandrp/devops-terminal-workstation.git` into `$XDG_DATA_HOME/dws/update/source.git` (default `~/.local/share/`). The working checkout is not changed. It tracks the installed commit, rejects non-fast-forward updates, serializes concurrent runs and skips unchanged revisions. Workspace-only changes reuse the installed Ansible controller without sudo; provisioning or toolchain changes run the full playbook and may prompt for sudo. The first update establishes the baseline. To use an existing external sudo password file, set `DWS_BECOME_PASSWORD_FILE` to its absolute path; never commit it. `DWS_UPDATE_REPOSITORY` optionally selects a trusted mirror with a `main` branch.

Both installed profiles are updated; the active profile and startup JSON are retained. tmux configuration is reloaded on the active DWS servers without terminating sessions, respawning panes or replaying startup commands. For a release requiring a new server (e.g. immutable settings), increment `locks/tmux-server-epoch`. The updater selects new sockets (`dws-full-N`, `dws-minimal-N`); they start on the next `dws`. Older servers remain running; detach from the old server before opening a new one. Access old sessions with `tmux -L dws-full attach` (epoch 1) or `tmux -L dws-full-N attach` (later epochs). `dws list` lists the active server. New sessions use the updated launcher. Existing editors are not restarted; when a plugin refresh is required, the updater initializes a separate Lazy plugin tree and selects it for new editors. Prior trees are retained. Mason data, editor configuration and tool symlinks remain shared; this is not full release isolation. A failed deployment does not advance the installed commit; retry `dws update` after fixing the error. The update is not a transactional rollback of all files. System tmux upgrades are managed by the OS; DWS never restarts an existing server.


`locks/tools.json` pins upstream release versions. Downloaded archives are checked against SHA256 from GitHub release metadata or Node SHASUMS; digests are not independently pinned in the repository. System rg/fd may take precedence. System packages, Mason tools and parser grammars are not locked. LazyVim and lazy.nvim use release tags.

After a successful Full installation, capture the plugin commits:

```sh
DWS_PROFILE=full dws lock "$PWD"
git add locks/lazy-lock.json
git commit -m 'Lock Neovim plugins'
```

Bootstrap restores a committed plugin lock. Test updates on a branch; use `:Lazy update` and recapture the lock. To roll back, check out the previous repository commit and rerun bootstrap; retain its plugin lock. Versioned binary payloads remain on disk. Existing panes retain their process environment. Open a new session to use the updated environment. Manual rollback changes the installation outside the updater; its next run will reconcile against the recorded upstream baseline only after removing `$XDG_DATA_HOME/dws/update/installed` (default `~/.local/share/`).

## Validation

CI: `.github/workflows/smoke.yml`. Run `python3 -m unittest discover -s tests -v` locally. Before deployment standardization, verify both profiles on each target OS/architecture: repeat bootstrap, start Neovim, check Full language integrations, detach/reattach tmux, and confirm existing configuration remains unchanged. Live installation and plugin integration are not yet confirmed.

## Removal

Exit DWS sessions, then archive/remove the managed paths above and the `dws-nvim-full` / `dws-nvim-minimal` directories under XDG data, state and cache. System packages are retained; remove them separately if unused.

License: Apache-2.0.
