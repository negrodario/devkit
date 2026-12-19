# Kitty — Phase 10

`devkit open <name>` is already implemented (Phase 5,
`bin/devkit-projects:open_project`/`session_text`) and tested
(`tests/test_projects.py::test_open_session_has_four_tabs_and_explicit_environment_activation`).
This document explains how it works and, like [Neovim](neovim.md), offers
**suggestions only** for your personal, chezmoi-managed
`~/.config/kitty/kitty.conf` — the agent does not edit that file directly.

## What `devkit open <name>` does today

```sh
devkit open shop
```

- Resolves `~/Coding/dev/projects/shop`, confirms its Copier answers exist,
  and requires a user-owned `XDG_RUNTIME_DIR` (fails closed otherwise).
- Writes a one-off Kitty session file under `$XDG_RUNTIME_DIR` (not `/tmp`)
  and runs `kitty --detach --session <file>`, opening four tabs, each `cd`'d
  into the project directory first:

  | Tab | Command |
  | --- | --- |
  | `nvim` | `NVIM_APPNAME=nvim-negro nvim`, after `mise hook-env` + `direnv export` |
  | `opencode` | `opencode`, after `mise hook-env` + `direnv export` |
  | `logs` | `just logs`, after `mise hook-env` + `direnv export` |
  | `shell` | a plain login `zsh`, no extra activation (you may still run `mise`/`direnv` yourself) |

- The `mise hook-env`/`direnv export` sequence before `nvim`/`opencode`/`just
  logs` exists because Kitty's `launch zsh -lic '...'` starts a fresh login
  shell per tab; without it, the tab would see nvm's global Node 26 instead
  of the project's `mise.toml`-pinned Node 24 (see the plan's nvm/mise
  coexistence risk note).
- The temporary session file is intentionally left behind (not deleted after
  `kitty --detach` returns) so you can inspect it; it's an ephemeral
  `$XDG_RUNTIME_DIR` file, not committed or synced anywhere.

No `kitty.conf` setting is required for any of this — `kitty --detach
--session` only needs the `kitty` binary on `PATH`, which `devkit`'s
Phase 1 host-tool check already covers indirectly (it's part of this host's
existing chezmoi-managed Kitty install, predating devkit).

## Current `kitty.conf` (read for context, not changed)

```
font_family JetBrainsMono Nerd Font
bold_font        auto
italic_font      auto
bold_italic_font auto
font_size        16.0
shell_integration enabled
background_opacity 0.75
```

Nothing here conflicts with `devkit open`; it's unrelated to session/tab
launching.

## Suggested additions (YOU)

These are cosmetic/workflow nice-to-haves, not requirements:

- **Scrollback for the `logs` tab.** `just logs` streams `journalctl --user
  -u ... -f`; a larger `scrollback_lines` (e.g. `scrollback_lines 10000`,
  default is `2000`) makes it easier to scroll back through a long dev
  session without relying on `journalctl` flags.
- **A launch keybinding.** If you often reopen the same project, a mapped
  action such as:

  ```
  map ctrl+alt+d launch --type=background devkit open shop
  ```

  is one option, though it hardcodes a project name; a kitten that prompts
  for `<name>` is more flexible but out of scope here.
- **Tab bar styling to tell devkit tabs apart**, e.g. a distinct
  `tab_bar_background` or per-tab title color, since all four tabs currently
  share Kitty's default tab styling.

## Checklist (YOU)

- [ ] Tried `devkit open <name>` against a real project and confirmed all
      four tabs activate the right toolchain (`node -v` shows `v24.x` inside
      `mise`-managed project tabs, not the host's nvm `v26.x`).
- [ ] Reviewed/applied any of the optional `kitty.conf` suggestions above.

None of the above gate Phase 10; it only requires this document itself to
exist, be accurate, and be committed. See [neovim](neovim.md) and
[opencode](opencode.md) for the other two editor-integration docs.
