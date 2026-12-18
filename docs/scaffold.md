# Phase 9 — scaffold image, GHCR publishing, factory CI

**In progress.** Do not mark the gate complete until the local render, public
GHCR images and green push CI (both factory workflows) all pass.

## Design

- A fifth image, `devkit-scaffold`, bakes in the root `copier.yml` and
  `template/` at `/opt/devkit` plus a pinned Copier (`9.19.1`, matching
  [the host bootstrap pin](chezmoi.md)). Its entrypoint is
  `/usr/local/bin/devkit-scaffold`, not a shell: `podman run image ARGS`
  appends `ARGS` after that fixed entrypoint.
- This implements the plan's zero-host-deps "image route":

  ```sh
  mkdir -p myapp-out && cd myapp-out
  podman run --rm --userns=keep-id -v "$PWD:/out:Z" \
      ghcr.io/negrodario/devkit-scaffold new react-django myapp
  ```

  `--userns=keep-id` is required so rendered files are owned by your host
  user under rootless Podman, same as every other bind mount in this project.
  The image route only renders files: no `.env`, `mise install`,
  `direnv allow`, `git init`, hook installation, or GitHub repository. Finish
  setup from a host checkout, as printed by the command.
- `--port-base` defaults to `20000`; the container cannot see host listeners
  or other devkit projects, so review free ports yourself. `devkit new` (the
  host CLI) remains the recommended route and still auto-allocates ports.
- The shared `images/devkit-images` driver builds/tags/labels scaffold like
  the other four images, but its build context is the repository root (not
  `images/scaffold/`) so the Containerfile can `COPY` the real template.
  The shared input fingerprint now also hashes `copier.yml` and every
  **git-tracked** file under `template/` (via `git ls-files`, not a raw
  filesystem walk); changing either invalidates all five images' Phase 3/9
  evidence, by the same existing all-images fingerprint design. Hashing only
  tracked files keeps the fingerprint identical between a clean CI checkout
  and a local checkout that happens to have gitignored build artifacts
  (`.ruff_cache`, `__pycache__`, ...) sitting under `template/` from earlier
  live phase checks.
- `.github/workflows/images.yml` builds and pushes all five images to GHCR
  on pushes to `main` touching image/template/driver inputs, on a weekly
  schedule (patch-level Debian/Node/Python drift), and on manual dispatch. It
  uses the repository's own `GITHUB_TOKEN` (`packages: write`) to log in; no
  PAT. It runs `devkit-images publish` (build then push in one process) rather
  than two separate `build`/`push` invocations, to remove any possible window
  for the input fingerprint to disagree between them.
- `.github/workflows/ci.yml` is the factory's own regression CI: `just check`
  (unit tests, `just --fmt --check`, `git diff --check`) and
  `just test-templates` (the Phase 5 render matrix; no live pods/DB, so it
  needs only `just`, Copier, pre-commit and Podman's Quadlet generator, not
  mise/direnv/a GitHub token).
- The two new factory workflows use `actions/checkout@v5` (Node 24 runtime),
  avoiding the Node 20 action-runtime deprecation noted at the end of
  Phase 7/8. The **generated project** CI template
  (`template/.github/workflows/ci.yml.jinja`) still pins `@v4` on purpose:
  `template/` is hashed into every downstream phase's (5–8) fingerprint, so
  bumping it here would invalidate their live evidence as a side effect of
  an unrelated image/CI change. Bump those action versions together with a
  deliberate Phase 5–8 evidence refresh in a follow-up change, not silently
  alongside Phase 9.

## One-time GitHub package visibility (YOU)

GHCR packages published via `GITHUB_TOKEN` are not automatically public. After
the **first** successful `images.yml` run, open each package's settings on
GitHub (`github.com/users/negrodario/packages/container/devkit-<name>`,
for `base`, `node`, `python`, `rust`, `scaffold`) and set visibility to
**Public**, then confirm it is linked to the `negrodario/devkit` repository.
This is a one-time step; later pushes reuse the same packages.

## Daily commands

```sh
just build-images              # base → node → python → rust → scaffold
just check-images              # Phase 3/9 runtime, keep-id and scaffold smoke checks
just render-scaffold            # dependency-free smoke render of all three stacks
just check-scaffold             # live Phase 9 checkpoint (needs a pushed, green main)
just push-images                # manual GHCR push fallback (needs `podman login ghcr.io`)
```

`just check-images` now also verifies Copier's pinned version inside the
scaffold image, that `/opt/devkit/copier.yml` and `/opt/devkit/template` are
present, and renders one disposable `react-django` project through the real
entrypoint. `just render-scaffold` is a lighter, three-stack version of the
same idea, runnable without rebuilding images first (it only runs containers).

## Acceptance and user handover

```sh
just check                      # 124+ factory tests, fmt, diff --check
just test-templates             # Phase 5 render matrix (no live pods)
just build-images && just check-images
just render-scaffold
```

**YOU:** review/sign the factory changes and push `main`:

```sh
cd ~/Coding/dev
git add -A
git diff --cached --stat
git commit -S -m "images: add the scaffold image; ci: factory checks and GHCR publishing"
git push origin main
```

Pushing `main` triggers both GitHub Actions workflows. **YOU:** watch them and
set the five packages public on their first successful run (see above):

```sh
gh run watch --repo negrodario/devkit
```

Once both workflows are green on the pushed commit and the five packages are
public:

```sh
cd ~/Coding/dev
just check-scaffold
devkit doctor
```

`just check-scaffold` re-renders all three stacks through the scaffold image,
confirms every GHCR image is publicly inspectable (an unauthenticated
`skopeo inspect` succeeding is itself the public-visibility proof) with a
label fingerprint matching the current template, and confirms the latest
push run of both `ci.yml` and `images.yml` on the current commit is green. It
refuses a dirty working tree before recording evidence. Evidence is private
local state at `${XDG_STATE_HOME:-~/.local/state}/devkit/scaffold.json`.
Doctor's verification re-checks GHCR/CI state read-only every run; it never
builds, pushes, or authenticates.

## Remaining (versioned `copier update` source)

`devkit new`/`devkit-projects` still render from the local checkout
(`--vcs-ref=HEAD`) regardless of the `--local` flag; switching the default to
a tagged public GitHub release (so `copier update` has something real to
diff against) needs an actual release tag and is left for a follow-up change,
not implied by this checkpoint.
