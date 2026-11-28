local map = vim.keymap.set
map('n', '<leader>Dw', '<cmd>write<cr>', {desc='DWS save'})
map('n', '<leader>Dh', '<cmd>checkhealth<cr>', {desc='DWS health'})
map('n', '<leader>Dm', '<cmd>Mason<cr>', {desc='DWS language tools'})
map('n', '<leader>Dl', '<cmd>Lazy<cr>', {desc='DWS plugins'})
