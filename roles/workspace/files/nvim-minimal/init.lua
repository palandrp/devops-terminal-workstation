vim.g.mapleader = ' '
vim.g.maplocalleader = '\\'
local o = vim.opt
o.number = true
o.relativenumber = true
o.expandtab = true
o.shiftwidth = 2
o.tabstop = 2
o.smartindent = true
o.ignorecase = true
o.smartcase = true
o.splitright = true
o.splitbelow = true
o.mouse = 'a'
o.termguicolors = true
o.undofile = true
o.signcolumn = 'yes'
o.clipboard = '' -- works without a GUI or local clipboard provider
vim.cmd('syntax enable')
vim.cmd('filetype plugin indent on')
vim.cmd('colorscheme habamax')
local map = vim.keymap.set
map('n', '<leader>e', '<cmd>Explore<cr>', {desc='File explorer'})
map('n', '<leader>w', '<cmd>write<cr>', {desc='Save'})
map('n', '<leader>q', '<cmd>quit<cr>', {desc='Quit'})
map('n', '<leader>t', '<cmd>botright split | terminal<cr>', {desc='Terminal'})
map('n', '<leader>ff', ':find ', {desc='Find file'})
map('n', '<leader>/', ':vimgrep /', {desc='Search files (finish with / **/*)'})
map('n', '<leader>bd', '<cmd>bdelete<cr>', {desc='Close buffer'})
map('n', '[b', '<cmd>bprevious<cr>')
map('n', ']b', '<cmd>bnext<cr>')
map('n', '<leader>g', '<cmd>botright split | terminal git status<cr>', {desc='Git status'})
for key, direction in pairs({h='h',j='j',k='k',l='l'}) do
  map('n', '<C-'..key..'>', '<C-w>'..direction)
end
vim.opt.path:append('**')
local local_config = vim.fn.stdpath('config')..'/local.lua'
if vim.fn.filereadable(local_config) == 1 then dofile(local_config) end
