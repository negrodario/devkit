# opencode — Phase 10

**Suggestions only** for your personal, global opencode configuration — the
agent does not edit `~/.config/opencode/` directly. This repo's own
[`AGENTS.md`](../AGENTS.md) and every generated project's `AGENTS.md`
(`template/AGENTS.md.jinja`, rendered since Phase 5) are both already
committed and require no further action.

## Correction to the original plan wording

The plan described this step as "global `instructions.md` references devkit
conventions." Current opencode (V2) has no literal `instructions.md`. The
actual mechanism is a global, auto-loaded **`~/.config/opencode/AGENTS.md`**
(or, for additional files/globs/URLs, the `instructions` array in
`~/.config/opencode/opencode.json(c)`). This document uses that real
mechanism; see <https://opencode.ai/docs/instructions> for the authoritative
reference.

## How instructions combine (no action needed — informational)

Working inside e.g. `~/Coding/dev/projects/shop`, opencode loads, in order:

```text
~/.config/opencode/AGENTS.md   (global, if you create one)
~/Coding/dev/projects/shop/AGENTS.md   (per-project, from the template)
```

Working directly in `~/Coding/dev` (the factory), it loads the global file
plus this repo's own root `AGENTS.md`. The two scopes are deliberately
different documents: the factory's `AGENTS.md` is about *building devkit
itself* (images, CI, phase gates); each generated project's `AGENTS.md` is
about *that project's* stack, ports, and `just` recipes. Neither references
the other; a global file is the right place for cross-cutting orientation
that should apply even outside any devkit checkout.

## Suggested global `AGENTS.md` (YOU)

Create `~/.config/opencode/AGENTS.md` (chezmoi-managed, like the rest of
your dotfiles) with something like:

```md
# Global conventions

## devkit

- `~/Coding/dev` is the "devkit" factory repo (Containerfiles, Copier
  template, Quadlet units, the `devkit`/`just` CLI). It has its own
  `AGENTS.md`; defer to it there.
- `~/Coding/dev/projects/<name>` are generated application repos, each with
  its own git history and `AGENTS.md`. They are gitignored from the factory;
  never touch one without being asked, and never run factory-wide commands
  (`git add -A`, etc.) from inside a project.
- Never hand-edit `${XDG_STATE_HOME:-~/.local/state}/devkit/*.json`; those
  are read-only evidence receipts written by `devkit`'s own phase checks.
```

Keep it short — this file loads on every session, in every directory, so
treat it as a budget, not a dumping ground. Project-specific detail belongs
in that project's own `AGENTS.md`, not here.

## Editor integration (cross-reference)

[`docs/neovim.md`](neovim.md) covers `opencode.nvim`, which is already
installed and active in `nvim-negro` (`<leader>oa`/`<leader>os`/`<leader>ot`).
[`docs/kitty.md`](kitty.md) covers the already-implemented `devkit open
<name>`, which opens opencode in its own Kitty tab per project, with
`mise`/`direnv` already activated before it starts.

## Checklist (YOU)

- [ ] Reviewed and optionally created `~/.config/opencode/AGENTS.md`.
- [ ] Confirmed (e.g. via `/agents` or starting a session in a generated
      project) that both the global and per-project `AGENTS.md` files you
      expect are actually loaded.

None of the above gate Phase 10; it only requires this document itself (and
the committed `AGENTS.md` files) to exist, be accurate, and be committed.
See [neovim](neovim.md) and [kitty](kitty.md) for the other two
editor-integration docs.
