# Operations

## Installation over SSH

Clone the repo on the remote host as your own normal account and use the minimal profile. `tmux` survives SSH disconnects; it does not survive host reboots. `dws list` lists live sessions, `dws open /path` reattaches. Do not assume a shell retains access to a revoked cluster credential. Exit an unused session with normal shell/editor exits or explicitly kill it with `tmux -L dws-minimal kill-session -t SESSION`. Never kill a socket with active work unless you intend to terminate it.

## Full profile checks

Inside `dws edit`, run `:LazyHealth`, `:Mason`, `:checkhealth` and open a real YAML, Helm, Go, Python, Terraform, Ansible file to check language integration. A plugin may be installed but a specific language server or debugger may not be usable until its runtime/toolchain is installed. For additional LSP tools choose them in `:Mason`. Kubernetes JSON schema is limited to conventional k8s/manifests paths and version 1.35; adapt the URL or associate CRD schemas locally. Helm templates are not general YAML and still need `helm lint` / `helm template` / schema validation. No automatic application to a cluster.

## Updates and recovery

1. Commit the initial lock using `dws lock /path/to/repo`.
2. Use a separate branch to test changes to `locks/tools.json`, LazyVim/lazy.nvim tags and Lua config. Update `:Lazy update` deliberately and capture the new plugin lock. Review the diff before merging.
3. Run bootstrap from the chosen commit. Tool releases are installed in versioned paths; old payloads are retained. Restore previous repo commit and rerun bootstrap to restore its configuration. A previous captured plugin lock is necessary to restore plugin versions. Existing tmux sessions keep their initial process environment; close them only when safe, then reopen. A reboot loses live sessions.
4. `dws sync` can repair missing plugin files; inspect `:Lazy` for failures. For a corrupt plugin checkout remove only that particular plugin after checking its path, then rerun sync. Do not delete existing default Neovim config.

## Removal (manual, conservative)

Detach and exit DWS sessions, then archive the namespaced config/data and remove `~/.local/bin/dws` if it is the DWS launcher. Neovim may also have dws-nvim-full/minimal entries under XDG_DATA_HOME, XDG_STATE_HOME and XDG_CACHE_HOME. Inspect and archive these separately. OS packages are intentionally not removed: they may be used by other software. Do not remove `~/.config/nvim` or `.tmux.conf`.

## Network policy

Bootstrap reaches distro repositories, PyPI, GitHub and nodejs.org; Lazy/Mason may reach npm, GitHub and other package registries. No credential or telemetry setup is added by DWS. Plugins are third-party code running as the user, and optional TUI tools can perform mutations if manually invoked. Use read-only kubeconfigs where appropriate.
