# Phase 9 handoff — publish-path debugging, fix ready but uncommitted

Snapshot: 2026-12-18. **Phase 9 is not complete. Do not start Phase 10.**

Doctor: phases 0, 1, 3–8 PASS. Phase 2 FAILs only because the factory has
uncommitted changes (expected; see below). Phase 9 FAILs: `just check-scaffold`
has not succeeded against a pushed, green, publish-matching commit yet.

## What's implemented (all merged to `main`, commit `8624563`)

- `images/scaffold/Containerfile` + `images/scaffold/entrypoint.sh`: a fifth
  image, `devkit-scaffold`, baking in `copier.yml` + `template/` and a pinned
  Copier (`9.19.1`). Implements the plan's zero-host-deps image route:
  `podman run --rm --userns=keep-id -v "$PWD:/out:Z" ghcr.io/negrodario/devkit-scaffold new react-django myapp`.
  Verified end-to-end locally (ownership, rendered files, all three stacks).
- `bin/devkit-images`: builds/tags/labels/verifies all 5 images; `push` and
  (new) `publish` subcommands; scaffold smoke-check wired into `check-images`.
- `bin/devkit-scaffold` + `phase_9` in `bin/devkit`: the Phase 9 doctor gate —
  local smoke render, public-GHCR-image verification (unauthenticated
  `skopeo inspect` succeeding *is* the public-visibility proof), and
  green-push-CI verification for both `ci.yml` and `images.yml`.
- `.github/workflows/ci.yml`: factory regression CI (`just check` +
  `just test-templates`) on every push/PR.
- `.github/workflows/images.yml`: builds + publishes all 5 images to GHCR on
  push to `main`, weekly schedule, and manual dispatch.
- `.containerignore`: keeps the scaffold image's build context (repo root)
  from including `.git/`, `projects/`, caches, etc.
- `tests/test_scaffold.py` (11 tests) + extended `tests/test_images.py`/
  `tests/test_cli.py`. **128 factory tests pass.**
- Reverted an initial `actions/checkout@v4→v5` bump in the **generated
  project** CI template (`template/.github/workflows/ci.yml.jinja`):
  that file is hashed into Phases 5–8's fingerprints, so bumping it would
  invalidate their live evidence as a side effect of unrelated Phase 9 work.
  Still pending as a deliberate, separate follow-up (see react-rust/next-node
  gate notes on the Node 20 action-runtime warning).

## Debugging session: three real CI failures found and fixed, in order

1. **`ci.yml` failed**: `just check` crashed because the test suite hardcodes
   `/tmp/opencode` (this sandbox's convention), which a fresh GitHub runner
   doesn't have. **Fixed**: `mkdir -p /tmp/opencode` step added. Committed and
   pushed (`326cd8c`); `ci.yml` has been green since.
2. **`images.yml` failed** (`base: inputs changed`): `fingerprint()` did a raw
   filesystem walk under `template/`, which on this machine picks up
   gitignored leftovers (`.ruff_cache`, `__pycache__`) from earlier live
   phase checks, so the local hash never matched a clean checkout's.
   **Fixed**: hash only `git ls-files`-tracked content. Also discovered the
   fix didn't retrigger `images.yml` at all on the next push, because
   `bin/devkit-images` wasn't in its path filter — only `ci.yml` re-ran.
   **Fixed**: added `bin/devkit-images`, `bin/devkit-scaffold`,
   `.containerignore` to the `images.yml` path filter. Committed and pushed
   (`326cd8c`, `8624563`).
3. **`images.yml` failed again**, same symptom, after the path-filter fix
   actually triggered a real rebuild: `base: inputs changed`. Root-caused by
   **reproducing it locally three times in a row**: the four non-base
   Containerfiles' `FROM ${BASE_IMAGE}` used the registry-shaped name
   `ghcr.io/negrodario/devkit-base:latest`. Podman's resolution of that
   reference during `node`/`python`/`rust`/`scaffold` builds can silently
   re-sync against the *real remote* GHCR package (which already had stale
   content published there from an earlier, unrelated push — see below) even
   with `--pull=missing`, clobbering the just-built local `:latest` tag. Only
   `:latest` was affected; the date/version tags were always correct.
   **Fixed, not yet pushed** (see below):
   - `BASE_IMAGE` now points at `localhost/devkit-build-base:latest`, a
     purely local tag that is never looked up remotely.
   - `build()` explicitly force-retags `:latest` onto the image just built
     after every build, with a hard verification check, instead of trusting
     `podman build --tag` alone.
   - `build`+`push` combined into one `publish` subcommand/process (used by
     `images.yml`) so there is no window between separate invocations.
   - Verified by **reproducing and then fixing** the bug locally: 5 full
     rebuild cycles with `base:latest` staying stable throughout, full
     `just check` / `just test-templates` / `just check-images` /
     `just render-scaffold` all passing, gitleaks clean.

## Current repository state — IMPORTANT

- Factory `~/Coding/dev`, `main`, HEAD `8624563` (pushed, matches
  `origin/main`). **The fix for failure #3 above is implemented and verified
  locally but is NOT yet committed.** `git status --short`:
  ```
   M .github/workflows/images.yml
   M bin/devkit-images
   M docs/scaffold.md
   M tests/test_images.py
  ```
- `demo-axum` and `demo-dj` are untouched, pods running. Do not delete them;
  unrelated to Phase 9.
- All 5 local images are freshly built and mutually consistent (same
  `io.devkit.inputs` fingerprint, `4eb181d2ee62d09...`).
- **The real public GHCR packages currently have stale content**: all 5
  (`devkit-base/node/python/rust/scaffold:latest`) are labeled with
  `io.devkit.inputs: 35d6b04efdbb92c262bdde6079aa8d7983b02309574336db5ed482cbbba25355`,
  which does not match the current checkout. Exactly how all 5 ended up
  published with that content was not conclusively traced (neither of the
  two failed `images.yml` runs reached an actual `podman push` in their
  logs); it does not block anything — the next successful `publish` will
  correctly overwrite it.

## Next steps, in order

1. **Review and sign the fix-up commit**, then push:
   ```sh
   cd ~/Coding/dev
   git add .github/workflows/images.yml bin/devkit-images docs/scaffold.md tests/test_images.py
   git diff --cached --stat
   git commit -S -m "images: fix Podman FROM resolution clobbering :latest with stale remote content"
   git push origin main
   ```
2. Watch both workflows:
   ```sh
   gh run watch --repo negrodario/devkit
   ```
3. **One-time only** (if not already done): once `images.yml` succeeds, open
   each package's GitHub settings page and set visibility to **Public**,
   confirming it's linked to `negrodario/devkit`:
   - `https://github.com/users/negrodario/packages/container/package/devkit-base`
   - `.../devkit-node`, `.../devkit-python`, `.../devkit-rust`, `.../devkit-scaffold`
4. Once both workflows are green on the pushed commit and packages are public:
   ```sh
   cd ~/Coding/dev
   just check-scaffold
   devkit doctor
   ```
   This should finally record Phase 9 as PASS (and Phase 2 as PASS, since
   main will then be signed/clean/pushed).
5. If it fails again, fetch the real logs before guessing:
   ```sh
   gh run list --repo negrodario/devkit --commit "$(git rev-parse HEAD)" --json databaseId,workflowName,conclusion
   gh run view <id> --repo negrodario/devkit --log-failed
   ```
   Prefer reproducing locally (`python3 bin/devkit-images build all` then
   inspect `:latest` labels) over further speculation — that's what found
   all three bugs above.

## Update 2026-12-18b: fix-up commit pushed, found and fixed a second real bug

Committed and pushed the fix-up described above (`5361200`,
`images: fix Podman FROM resolution clobbering :latest with stale remote
content`). `just check` (129 tests, after this update) passed locally first.

- `.github/workflows/ci.yml` ("Factory checks") went green on `5361200`.
- `.github/workflows/images.yml` ("Build and publish images") **failed** on
  `5361200`. Fetched the real log (`gh run view --log-failed`) instead of
  guessing, per the prior debugging session's own advice. Root cause, a
  **second, different** bug from the same change: `build()` now also tags
  `LOCAL_BASE` (`localhost/devkit-build-base:latest`) onto the `base` image
  so other Containerfiles' `FROM` never hits the network. But `push()` just
  pushes every `RepoTags` entry it finds on each image, and `base`'s
  `RepoTags` now include that local-only alias too. Podman tried `podman
  push localhost/devkit-build-base:latest`, which resolves `localhost` as a
  registry host and fails (`dial tcp [::1]:443: connect: connection
  refused`). CI error: `Image check/build failed: Command ['podman', 'push',
  'localhost/devkit-build-base:latest'] returned non-zero exit status 125.`
- **Fixed**: `push()` now only pushes tags that start with
  `{REGISTRY}/devkit-{name}:` for the image it's processing, skipping any
  other alias. Added a regression test
  (`test_push_skips_the_local_only_base_alias`) that reproduces the exact
  shape (a `base` `RepoTags` list containing both the GHCR tags and
  `LOCAL_BASE`) and asserts `["podman", "push", LOCAL_BASE]` is never run.
- **Verified by reproducing locally**: before the fix, the local `base`
  image genuinely carried both tags on the same ID; `python3
  bin/devkit-images push` reproduced the identical `dial tcp [::1]:443`
  failure locally. After the fix (and a full `build all` rebuild, since
  editing `bin/devkit-images` changes the fingerprint), `python3
  bin/devkit-images push` succeeded for real against GHCR: `PASS: pushed 15
  tags across 5 images to ghcr.io/negrodario.` `just check` (129 tests) is
  green again.
- Not yet committed/pushed at the time of this note: `bin/devkit-images`,
  `tests/test_images.py`, this doc.

### Next steps, revised

1. Commit and push this second fix (same commit message pattern, e.g.
   `images: push only each image's own GHCR tags, not the local base alias`).
2. Watch both workflows again (`gh run watch --repo negrodario/devkit`, or
   poll `gh run list --json workflowName,status,conclusion`). If
   `images.yml` fails again, fetch the real log first — do not guess a third
   time without it.
3. **One-time only** (if not already done): once `images.yml` is green, set
   each of the 5 packages' GitHub visibility to **Public**, confirming each
   is linked to `negrodario/devkit` (URLs listed in the original notes
   above).
4. Once both workflows are green on the pushed commit and packages are
   public: `just check-scaffold` then `devkit doctor`. This should record
   Phase 9 PASS (and Phase 2 PASS, since `main` will be signed/clean/pushed).

## Private evidence / do-not-touch

- `${XDG_STATE_HOME:-~/.local/state}/devkit/images.json` (Phase 3) and
  `.../scaffold.json` (Phase 9, not yet created — `just check-scaffold`
  hasn't succeeded). Never hand-edit receipts to make gates pass.
- Do not delete `demo-axum`/`demo-dj`, and do not touch `projects/` beyond
  what's already there.
