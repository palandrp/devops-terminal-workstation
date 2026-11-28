return {
  {
    'neovim/nvim-lspconfig',
    opts = {
      servers = {
        bashls = {},
        yamlls = {settings={yaml={schemaStore={enable=false,url=''}, schemas={
          ['https://raw.githubusercontent.com/yannh/kubernetes-json-schema/master/v1.35.0-standalone-strict/all.json'] = {'**/k8s/**/*.yaml','**/k8s/**/*.yml','**/manifests/**/*.yaml','**/manifests/**/*.yml'},
          ['https://json.schemastore.org/github-workflow.json'] = '/.github/workflows/*',
          ['https://json.schemastore.org/gitlab-ci.json'] = '/.gitlab-ci.yml',
        }}}},
      },
    },
  },
  {'stevearc/conform.nvim', opts={formatters_by_ft={sh={'shfmt'},bash={'shfmt'}}}},
  {'christoomey/vim-tmux-navigator', lazy=false},
}
