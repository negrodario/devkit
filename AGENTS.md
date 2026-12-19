# devkit (factory)

This is the devkit **factory** repo: Containerfiles, the root Copier
template, Quadlet unit templates, and the `devkit`/`just` CLI that scaffolds
and manages generated projects. It is not a generated project; each one
under `projects/<name>` has its own independent `AGENTS.md`
(`template/AGENTS.md.jinja`) that applies there instead.

## Scope and boundaries

- `projects/` is gitignored. Never touch a project under it unless asked,
  never run factory-wide commands (`git add -A`, etc.) from inside one, and
  never delete a project's git history or GitHub repository without explicit
  confirmation — `devkit rm` only deletes the local checkout and its pod.
- Treat `docs/*.md` consistently with their own heading: most say
  **suggestions only** (host bootstrap, Neovim, Kitty, opencode) — those
  propose edits to your personal, chezmoi-managed configuration
  (`~/.local/share/chezmoi`, `nvim-negro`, Kitty, global opencode). Never
  edit that tree or those configs directly; write the doc, let the user
  apply it, and only record their own confirmation.
- Everything else under this repo (images, template, quadlet, bin, tests,
  docs, `justfile`) is normal factory source: edit it directly like any
  other codebase, following the conventions below.

## Before claiming a phase is done

- `devkit doctor` (or `just doctor`) is the source of truth for phase
  status. Each implemented phase has a `phase_N` check in `bin/devkit`, most
  delegating to a `bin/devkit-<name> verify` (read-only) paired with a
  `bin/devkit-<name> check` (live, saves evidence). Never hand-edit a
  receipt under `${XDG_STATE_HOME:-~/.local/state}/devkit/*.json` to make a
  gate pass; always rerun the real check.
- Run `just check` (unit tests, `just --fmt --check --unstable`, `git diff
  --check`) before considering any change finished.
- CI (`.github/workflows/ci.yml`, `.github/workflows/images.yml`) and the
  live `check-*` commands are the real gates, not a plausible-sounding
  summary. When a live check requires something only the user can do
  (GitHub UI package settings, personal editor config, browser/HMR
  confirmation), say so explicitly and wait for them, the same way earlier
  phases' handoff docs do.
- When a CI run fails, fetch the real log (`gh run view --log-failed`)
  before proposing a fix. Every bug found and fixed in Phase 9 was found
  this way, never by guessing from the error string alone.

## Images and publishing

- Build images only through `bin/devkit-images`/`just build-images`; never
  hand-craft a `podman build`/`tag` outside that script, since it owns the
  `io.devkit.inputs` fingerprint (hashed from `images/versions.env`, the
  five Containerfiles, `images/scaffold/entrypoint.sh`, `copier.yml`, and
  every **git-tracked** file under `template/`) that every phase gate checks
  against.
- GHCR publishing happens via CI (`images.yml`, using the repo's own
  `GITHUB_TOKEN`) or the `just push-images`/`python3 bin/devkit-images
  publish` fallback; it never pushes a tag outside the image's own
  `ghcr.io/negrodario/devkit-<name>:` namespace (see the Phase 9 handoff for
  why that distinction matters: a local-only `FROM` alias tag must never be
  pushed).
- A package first created by a local push is **not** automatically usable by
  that repo's `GITHUB_TOKEN`; it also needs "Manage Actions access → Add
  repository" granted once in the package's own GitHub settings, separate
  from "Connect repository". This is a manual, one-time, per-package GitHub
  UI step with no API equivalent — hand it to the user, don't try to script
  around it.

## Commits

- Commits use the existing SSH signing configuration and the global
  `core.hooksPath` gitleaks hook (both already set up outside this repo);
  never disable or bypass either.
- Keep unrelated work out of a commit; prefer targeted `git add` over
  `git add -A` when other uncommitted work might be present.
