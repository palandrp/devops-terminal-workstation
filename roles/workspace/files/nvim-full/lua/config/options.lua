vim.opt.number = true
vim.opt.relativenumber = true
vim.opt.tabstop = 2
vim.opt.shiftwidth = 2
vim.opt.expandtab = true
vim.opt.mouse = 'a'
vim.opt.termguicolors = true
-- Do not silently reformat infrastructure manifests on save.
vim.g.autoformat = false
-- Remote sessions may lack a system clipboard; normal Vim registers still work.
vim.opt.clipboard = ''
-- Use ASCII-compatible UI when the client does not have a Nerd Font.
if vim.env.DWS_ASCII == '1' then vim.g.have_nerd_font = false end
