# Neovim (nvim-negro) — Phase 10

**Suggestions only.** Written for you to review and optionally apply to your
chezmoi-managed `nvim-negro` config (`$(chezmoi source-path)/private_dot_config/nvim-negro`).
The agent does not edit this tree directly — see the plan's decision that
Neovim/Kitty/chezmoi stay suggestions-only, with no direct edits. None of
these are required for devkit's own templates, images, or CLI to work.

Mason remains the only LSP/DAP source. AstroNvim v6 is the base
(`lua/lazy_setup.lua`); `{ import = "community" }` deliberately stays
disabled (`lua/plugins/community.lua` has the `if true then return {} end`
guard) — the AstroCommunity packs below go in the already-active
`lua/plugins/astrocommunity.lua` instead, which currently only imports the
Catppuccin colorscheme pack.

## Already satisfied — no action needed

Checked against the live config on 2026-12-19:

- **vtsls uses the workspace TypeScript**, not the one bundled with vtsls:
  `lsp/vtsls.lua` already sets `settings.vtsls.autoUseWorkspaceTsdk = true`.
  Every generated project pins its own `typescript` in
  `frontend/package.json`/`app/package.json`, so this already matches the
  per-project version with zero further config.
- **basedpyright points at the project venv.** Every `react-django` project's
  `backend/pyproject.toml` already ships `[tool.basedpyright]` with
  `venvPath = "."` and `venv = ".venv"` (Phase 6). Nothing in `nvim-negro`
  needs to change; just run `just host-sync` once per project so
  `backend/.venv` exists for basedpyright to find. See
  [React/Django](react-django.md).
- **opencode.nvim is already installed and active**
  (`lua/plugins/opencode.lua`, not behind a disable guard), with
  `<leader>oa` (ask with context), `<leader>os` (select action), and
  `<leader>ot` (toggle terminal) already mapped. See [opencode](opencode.md)
  for the complementary global/project `AGENTS.md` side of this.

## Suggested additions (YOU)

### 1. AstroCommunity packs

Add to the existing `lua/plugins/astrocommunity.lua` (keep the catppuccin
import, append the new ones):

```lua
return {
  "AstroNvim/astrocommunity",
  { import = "astrocommunity.colorscheme.catppuccin" },
  { import = "astrocommunity.pack.python-ruff" },
  { import = "astrocommunity.pack.typescript" },
  { import = "astrocommunity.pack.rust" },
  { import = "astrocommunity.pack.docker" },
  { import = "astrocommunity.pack.sql" },
  { import = "astrocommunity.pack.toml" },
  { import = "astrocommunity.pack.just" },
}
```

These add filetype-specific niceties (textobjects, better syntax/indent,
some bundle their own Mason-installed tools) for the languages and file
formats devkit projects actually use: Python/Ruff, TypeScript, Rust,
Dockerfiles, SQL migrations, `mise.toml`/`pyproject.toml`'s TOML, and every
project's `justfile`. Review each pack's README in `:Lazy` before enabling if
you want fewer surprises; they can be added one at a time.

### 2. Mason DAP additions

`lua/plugins/mason.lua` already ensures `debugpy` for Python debugging.
Rust and JS/TS have no debugger installed yet. Add both, and make the
already-working `rust-analyzer` explicit (it's on this host today via `:Mason`,
but isn't declared here, so a fresh machine wouldn't reproduce it):

```lua
ensure_installed = {
  -- language servers
  "lua-language-server",
  "vtsls",
  "eslint-lsp",
  "tailwindcss-language-server",
  "basedpyright",
  "rust-analyzer", -- new: make the existing manual install reproducible

  -- formatters
  "stylua",
  "prettier",
  "ruff",

  -- debuggers
  "debugpy",
  "codelldb", -- new: Rust/C/C++ DAP
  "js-debug-adapter", -- new: Node/TS DAP

  -- other
  "tree-sitter-cli",
},
```

AstroNvim v6's core already wires up `nvim-dap`/`nvim-dap-ui`; installing the
adapter through Mason is normally enough for `:DapContinue` to find it. If it
doesn't attach, check `:h astrodap` and AstroNvim's DAP docs for any
language-specific adapter registration (codelldb and js-debug-adapter
sometimes need a short config snippet; copy one from AstroNvim's own
examples rather than guessing the launch configuration).

## Checklist (YOU)

- [ ] Reviewed the AstroCommunity packs above and either added them to
      `lua/plugins/astrocommunity.lua` or deliberately skipped some.
- [ ] Added `rust-analyzer`, `codelldb`, and `js-debug-adapter` to
      `lua/plugins/mason.lua`'s `ensure_installed`, applied with `chezmoi apply`,
      and let Mason install them (`:Mason`, or they install on next start).
- [ ] Confirmed Rust and/or JS/TS debugging attaches in a real project
      (`:DapContinue` on a breakpoint).

None of the above gate Phase 10; it only requires this document itself to
exist, be accurate, and be committed. See [opencode](opencode.md) and
[kitty](kitty.md) for the other two editor-integration docs.
