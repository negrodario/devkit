# Phase 5 — project skeletons and CLI

Phase 5 originally created **PostgreSQL-only** skeletons. React/Django and
Next.js now include application code from [Phase 6](react-django.md) and
[Phase 7](next-node.md); [Phase 8](react-rust.md) adds Rust application code too.
The Phase 5 live checkpoint now explicitly starts only the pod and DB for its
fresh disposable projects, independently of application dependencies.
Valkey/Caddy remain disabled; enabling an unimplemented extra is rejected.

## Create a project

```sh
devkit new react-django myapp --no-github
devkit new next-node mynext --runtime bun --orm prisma --no-github
devkit new react-rust myrust --backend actix --no-github
```

Names use 2–31 lowercase letters, digits, or dashes, starting with a letter.
The CLI refuses existing project paths, symlinks, units, pods, containers, and
same-named DB volumes. An existing preserved volume must be reviewed/recovered
manually; a new random password must not silently be paired with old DB data.

During development, the source is the local factory checkout (`--local` is
accepted but already the default). Copier uses `--vcs-ref=HEAD`, including local
draft changes. Copier may make an internal temporary draft snapshot; it does
not commit to the factory or project repositories. Phase 9 adds a zero-host-deps
image route through `ghcr.io/negrodario/devkit-scaffold`
(see [scaffold.md](scaffold.md)); switching `devkit new`'s own default source to
a tagged public GitHub release is a later follow-up, not part of that checkpoint.
Draft snapshot commit IDs are temporary: use disposable projects while the
factory is dirty. Create real, updateable projects from a clean committed
factory checkout; a draft snapshot is not a published template version.

The CLI:

1. Locks allocation and checks existing `.copier-answers.yml` files and
   `ss -ltnH` listeners. It reserves the first unused ten-port block starting at
   20000. Web=base, API=base+1, DB=base+2. All ten ports are checked for listeners.
2. Renders Copier in default safe mode with tasks skipped; there are no
   automatic template tasks. Copier 9 does **not** accept `--trust=false`.
3. Creates only the ignored `.env` with a random 128-bit password and mode
   `0600`; no credential is printed. `.env.example` remains a placeholder.
4. Runs `mise install`, `direnv allow`, and `git init -b main`.
5. Installs the project hook and its pinned pre-commit environments.
6. Prints **YOU** instructions for the signed initial commit. Unless
   `--no-github` was requested, it also prints `gh repo create --private`
   (`--public` opts into public visibility).

It never creates a signed commit or GitHub repository unattended. Interrupted
or failed scaffolds are preserved for manual review, not automatically deleted.
The CLI reads only the simple project/stack/port answer scalars; malformed or
unknown directories fail allocation rather than silently freeing reserved ports.

## Project operations

```sh
cd projects/myapp
just up
just db-check                  # 1
just db-shell                  # interactive psql; use \q to leave
just restart db
just down
```

`just up` copies managed units to the user's Quadlet directory and waits for
the DB's health notification. All three stacks start their application services.
The installer resolves `.env` to the actual
project path, refuses unrelated unit directories/pods, and records ownership
markers/labels. The raw DB unit's `%h/Coding/dev/projects/...` path is the
reference factory layout; always install with `just up` to resolve other paths.

`just test`, `just lint` and `just migrate` use stack-specific runtime tools.
Generated CI runs application tests, generic hooks and gitleaks.
Use `copier update` only after committing the project and template changes;
versioned release/update testing remains a follow-up after Phase 9
(see [scaffold.md](scaffold.md)).

```sh
devkit list
devkit open myapp
devkit rm myapp                 # preserves named DB data
devkit rm another --volumes     # deletes that project's named DB data
```

`open` writes a mode-0600 session in the user runtime directory and launches
kitty tabs for nvim (`NVIM_APPNAME=nvim-negro`), opencode, logs, and a shell.
Login/interactive zsh plus explicit mise/direnv activation makes the environment
correct even for commands launched before the first prompt. GUI launch is not
part of the automated checkpoint; session generation has regression coverage.

`rm` validates ownership and asks for the exact project name **before** stopping
services or deleting anything. It removes only that local project, its units,
and (with `--volumes`) its declared DB/cache volumes. It never deletes the GitHub repository.
Default-preserved volumes outlive the project; review/manage them explicitly
with Podman if they are no longer wanted.

## Hook-chain correction

The current chezmoi global hook uses
`git rev-parse --git-path hooks/pre-commit` to locate a project hook. With global
`core.hooksPath` set, Git resolves that path back to the global hook, not to
`.git/hooks/pre-commit`; the self-check skips project pre-commit.

Devkit leaves the global configuration and hook unchanged. Each generated
repository sets its **local** `core.hooksPath` to its own `.git/hooks`.
Its wrapper runs the global hook using
`git -c core.hooksPath="$global_hooks" hook run pre-commit` first, so the
global hook sees itself and does not recurse. On success the wrapper runs
project pre-commit. Without a configured global executable, it requires and runs
gitleaks directly. Do not replace the wrapper with `pre-commit install`, which
can refuse the inherited hooksPath or lose the global scan.

The live checkpoint demonstrates that a synthetic fake access-key fixture is
blocked by gitleaks, and that a separate nonsecret trailing-whitespace fixture
reaches and is blocked by project pre-commit. Both fixtures are unstaged and
removed afterward. No commit or real credential is used.

## Checkpoint and remaining handover

```sh
just test-templates
devkit new react-rust skel --backend axum --no-github
devkit new react-rust skel-two --backend actix --no-github
just check-skeletons skel skel-two
```

The matrix renders all seven question variants (three stack families), validates
answers including hidden runtime pins, conditional paths, justfile formatting,
generic pre-commit checks, and Quadlet generation; it also exercises pretend
mode without writing a project. Hidden pins are explicitly included in the
answers template because Copier normally omits `when: false` questions.

The live check requires two **fresh disposable** repositories with no index
entries; never use it on a real project. It verifies allocation, ignored/private
environment files (without reading their contents), mise/direnv, the hook chain,
and two healthy DB pods. It stops its pods but deliberately leaves local
directories and DB volumes for **your** removal confirmations.

Results on **2026-12-16**:

- [x] Seven render variants plus pretend mode pass.
- [x] `skel` and `skel-two` reserve 20000–20009 and 20010–20019.
- [x] Private ignored env files, Node 24/Python 3.14 through mise/direnv.
- [x] Global gitleaks and project pre-commit both block their intended probes.
- [x] Both pods/DBs active and healthy; `just db-check` returns `1`.
- [x] Pods stopped; cancellation of `devkit rm` leaves the project untouched.
- [x] All 59 factory regression tests and the public-source secret scan pass.
- [ ] User confirms removal of the two disposable projects and volumes.
- [ ] Signed factory commit and push.

The private checkpoint receipt lives at
`${XDG_STATE_HOME:-~/.local/state}/devkit/skeletons.json`.
Doctor verifies the script/template fingerprint, recorded checks, and absence
of the checkpoint projects/units/containers/volumes. It intentionally fails
Phase 5 until cleanup is confirmed and observed; Phase 2 also fails until
factory changes are signed, committed, and pushed.

Finish the handover:

```sh
devkit rm skel --volumes         # type skel
devkit rm skel-two --volumes     # type skel-two
git add .gitignore README.md bin/devkit bin/devkit-projects bin/devkit-skeletons copier.yml justfile template/ tests/test_cli.py tests/test_projects.py tests/test_skeletons.py docs/scaffolding.md
git diff --cached --stat
git commit -S -m "scaffold: add Copier skeletons and project lifecycle commands"
git push origin main
devkit doctor
```
