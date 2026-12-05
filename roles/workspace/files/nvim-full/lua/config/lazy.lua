local lazyroot = os.getenv('DWS_LAZY_ROOT')
if not lazyroot or lazyroot == '' then
  local config = os.getenv('XDG_CONFIG_HOME')
  if not config or config == '' then config = vim.env.HOME .. '/.config' end
  local pointer = config .. '/dws/lazy-root'
  if vim.fn.filereadable(pointer) == 1 then
    lazyroot = vim.fn.readfile(pointer)[1]
  end
end
if not lazyroot or lazyroot == '' then
  lazyroot = vim.fn.stdpath('data') .. '/lazy'
end
local lazypath = lazyroot .. '/lazy.nvim'
if not (vim.uv or vim.loop).fs_stat(lazypath) then
  local out = vim.fn.system({'git','clone','--filter=blob:none','--branch=v11.17.5','https://github.com/folke/lazy.nvim.git',lazypath})
  if vim.v.shell_error ~= 0 then error('lazy.nvim bootstrap failed: '..out) end
end
vim.opt.rtp:prepend(lazypath)
require('lazy').setup({
  root = lazyroot,
  spec = {
    {'LazyVim/LazyVim', tag='v16.0.2', import='lazyvim.plugins'},
    {import='lazyvim.plugins.extras.lang.ansible'},
    {import='lazyvim.plugins.extras.lang.docker'},
    {import='lazyvim.plugins.extras.lang.go'},
    {import='lazyvim.plugins.extras.lang.helm'},
    {import='lazyvim.plugins.extras.lang.json'},
    {import='lazyvim.plugins.extras.lang.markdown'},
    {import='lazyvim.plugins.extras.lang.python'},
    {import='lazyvim.plugins.extras.lang.terraform'},
    {import='lazyvim.plugins.extras.lang.yaml'},
    {import='lazyvim.plugins.extras.dap.core'},
    {import='lazyvim.plugins.extras.test.core'},
    {import='plugins'},
  },
  defaults={lazy=false, version=false},
  install={colorscheme={'tokyonight','habamax'}},
  checker={enabled=false},
  change_detection={notify=false},
  performance={rtp={disabled_plugins={'gzip','tarPlugin','tohtml','tutor','zipPlugin'}}},
})
