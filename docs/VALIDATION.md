# Validation status

Local artifact build runs shell syntax, Python compilation/unit tests, YAML/JSON parsing, expected paths and executable mode checks. The build environment has no network access and no Ansible, Neovim or tmux; therefore no live end-to-end install or Lua/plugin runtime tests were performed. GitHub Actions workflow is provided for a real Linux smoke test, not presented as a passed result. Test Oracle Linux / WSL2 and ARM64 separately before standardizing them.

Manual acceptance:

1. On a fresh VM, run bootstrap Minimal twice and confirm successful Neovim startup without plugins; check the original configs remain unchanged.
2. Run Full on a fresh Ubuntu VM; `dws doctor`, `dws sync`, `:LazyHealth`, `:Mason` and `:checkhealth vim.lsp`. Check all enabled extras actually load. Optional tools can be absent; inspect Ansible output.
3. Create a project, open a DWS session, test pane/window navigation, detach/reattach and verify persistent shell process.
4. Open sample manifests and source files; validate LSP, diagnostics, format-on-demand, Git and DAP (install target toolchains separately).
5. Capture lock, repeat on a second host and compare plugin lock. Verify original Git, kubeconfig, Vim and tmux files were not modified.
