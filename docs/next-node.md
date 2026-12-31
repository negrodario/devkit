# Phase 7 — Next.js (Node/Bun × Drizzle/Prisma)

**Implemented and checkpointed:** see [the original handoff](phase7-handoff.md)
for design history. The loopback-origin fix has permanent origin and
browser-hydration checks; user browser/HMR confirmation and the private
default CI round-trip have passed — see the [Gate status](#gate-status)
section and its refresh notes below. Phase 11's full acceptance/cleanup gate
retires each checkpoint's demos afterward by design — `just check-next`
reproduces this checkpoint on demand.

The root Copier template now emits a complete `next-node` application in `app/`.
The four combinations are independent projects with distinct ten-port blocks.
React/Django remains implemented; Rust remains a DB-only skeleton until Phase 8.

## Design

- Next.js **16.5.2**, App Router, React **19.3.1**, TypeScript **5.9.3**.
- Node **24** with pnpm **12.29.0**, or Bun **1.4.5** with `bun --bun run`
  so Next runs on Bun, not an accidental Node fallback.
- Drizzle **0.45.4** + postgres.js **4.3.0**, generated SQL and metadata in
  `app/drizzle/`; or Prisma **7.10.1** + the PostgreSQL driver adapter, schema
  and SQL migrations in `app/prisma/`. Prisma's client is generated at startup
  and in CI, not committed. The registry's `latest` Prisma CLI was an 8.0 RC,
  so the stable CLI/client/adapter versions are deliberately aligned.
- Each runtime/ORM combination has its own committed frozen lockfile:
  `pnpm-lock.yaml` for Node, text `bun.lock` for Bun. No mixed-manager lockfiles.
- `GET /api/health` executes SELECT 1 using the chosen ORM. It returns
  `{"status":"ok","db":true}` or HTTP 503 without driver/credential details.
  It is explicitly dynamic and sends `Cache-Control: no-store`.
  `X-Devkit-Runtime` reports the **actual request-handler runtime** for matrix
verification; it does not expose a version or environment variables.
- The minimal page displays the health result. There are no external font
  downloads or optional application services.

**Bun/Prisma compatibility:** Next's Turbopack externalization produced hashed
Prisma module aliases that Bun could not resolve. Only that combination sets
`transpilePackages: ["@prisma/client", "@prisma/adapter-pg", "pg"]` in next.config.ts.
Bundling those packages fixed the observed startup failure without reverting to
Node, changing Prisma's generator, or disabling Turbopack. Its health, migrations,
eight tests, build, source reload and pod restart then passed. Related upstream
report: [Prisma #29025](https://github.com/prisma/prisma/issues/29025).

The image includes both runtimes. Next's API and UI share container port 3000,
published only on `127.0.0.1:port_base`. `port_base+1` is reserved but unused;
PostgreSQL is on `port_base+2` on the host, localhost:5432 inside the pod.
`DEVKIT_CONTAINER=1` selects DATABASE_URL_CONTAINER; host/CI use DATABASE_URL.
Agents never read or print private `.env` contents.

Source and node_modules are bind-mounted for the host LSP. A project-specific
named volume caches JS packages. `pnpm-workspace.yaml` explicitly approves the
required dependency builds and disables auto-reinstall **before scripts**:
host pre-commit must not relink the container-installed modules to a host-only
store. Actual installs still use `--frozen-lockfile`. Bun's lifecycle script
trust list is explicit as well.

ESLint **9.39.2** is pinned for compatibility with the peer ranges of Next's
current React/import/accessibility plugins. It is deprecated upstream; moving
to ESLint 10 should wait for those plugin peer ranges and checks to support it.
Do not suppress peer checks or silently upgrade pins. Drizzle Kit also currently
has deprecated transitive esbuild-kit dependencies; they are not app runtime
dependencies.

## Project commands

```sh
just up                  # starts the DB and app, waits for DB-backed health
just migrate             # applies committed migrations
just test                # 8 tests, including PostgreSQL and migrated table probes
just lint                # generated Next route types, ESLint, tsc, Prettier
just build               # production compile/type check
just db-generate         # Drizzle SQL metadata or Prisma client generation
just restart api
just down                # preserves DB and package cache
```

Edit `app/src/app/page.tsx` to check Next Fast Refresh. For schema changes:

- **Drizzle:** edit `app/src/lib/schema.ts`, run `just db-generate`, review and
  commit the generated SQL/metadata, then `just migrate`.
- **Prisma:** edit `app/prisma/schema.prisma`; use `prisma migrate dev --name …`
  in the API container with the selected runner to create a migration, review
  and commit its SQL, and regenerate the client. `just migrate` intentionally
  uses non-interactive `prisma migrate deploy`.

Next's generated `next-env.d.ts`, `.next/`, TypeScript build info and generated
Prisma client are ignored. Keep lockfiles and migration source committed.
These are development servers, not production deployment instructions.

## Checkpoint and handover

```sh
devkit new next-node demo-nn-node-drizzle --runtime node --orm drizzle --no-github
devkit new next-node demo-nn-node-prisma --runtime node --orm prisma --no-github
devkit new next-node demo-nn-bun-drizzle --runtime bun --orm drizzle --no-github
devkit new next-node demo-nn-bun-prisma --runtime bun --orm prisma --no-github
just check-next demo-nn-node-drizzle demo-nn-node-prisma demo-nn-bun-drizzle demo-nn-bun-prisma
```

Do not rerun `devkit new` for an existing destination. These are disposable
acceptance projects; **only node+drizzle** needs a signed initial commit and
private GitHub repository. `--no-github` above suppresses repo-creation hints;
it does not prevent the later user-controlled GitHub round-trip.

`check-next` validates that all four combinations and port blocks are distinct,
then runs up/migrate/test/lint/build, checks health and the actual handler runtime,
and fingerprints Git-listed source (excluding ignored private/generated files).
It also probes a real dev asset with both `Origin` and no-cors `Referer` headers:
loopback origins must return 200 and an unrelated origin must return 403.
A fresh isolated headless Chrome/Chromium profile must then hydrate the page to
an actual `role="status"` element showing **API: ok**. Chrome or Chromium must be
on the checkpoint host's PATH; a missing browser fails rather than skipping.
It leaves the pods running for the browser checks. It never signs, creates repos,
asserts user-observed Fast Refresh, or deletes the demos.

**YOU:** in each project's web page, confirm **API: ok**, temporarily change a
visible heading in `app/src/app/page.tsx`, observe it update without refreshing
the browser, and restore the change.

**YOU:** sign and create/push the private default repository:

```sh
cd ~/Coding/dev/projects/demo-nn-node-drizzle
git add -A
git diff --cached --stat
git commit -S -m "Initial Next.js application"
gh repo create negrodario/demo-nn-node-drizzle --private --source . --push
gh run watch
```

Generated CI starts PostgreSQL 18, installs the chosen frozen lockfile, generates
Prisma's client when applicable, migrates, generates Next types, and runs
lint/test/build, then probes the built server's health and actual runtime.
A separate job runs generic hooks and gitleaks.

After **all four** browser checks and green private default CI:

```sh
cd ~/Coding/dev
just complete-next demo-nn-node-drizzle --confirm-hmr
```

This verifies unchanged matrix sources, the default's clean signed commit,
private visibility, GitHub main matching the commit, and its latest green push CI.
`--confirm-hmr` is a user attestation, not an automated browser test.
Only then does it print the **YOU** deletion commands for all four local demos
and their volumes. No GitHub repo is deleted. After you confirm those deletions,
doctor can report Phase 7 PASS from the saved checks, remote CI, and observed
absence of the exact project resources. Do not delete `demo-dj`.

Evidence is private local state:
`${XDG_STATE_HOME:-~/.local/state}/devkit/next.json`. The doctor verifier is
read-only; it never restarts containers or edits projects.

## Gate status

Local verification passed for all four variants:

- [x] Frozen install, rootless Quadlet startup, real ORM-backed health, and the
  selected actual request-handler runtime.
- [x] Committed migrations, eight tests per variant (32 app tests total), lint
  and production compilation.
- [x] Source edits observed via fresh HTTP responses, restored afterward; whole
  pod restart recovered health in every variant.
- [x] Disposable smoke-test runtime resources cleaned; test source retained
  only under `/tmp/opencode/`.
- [x] All seven Copier variants render and generate valid Quadlets; 87 factory
  regression tests and template secret scan pass.
- [x] Acceptance-project matrix passed before the latest origin fix:
  `demo-nn-node-drizzle` (20010),
  `demo-nn-node-prisma` (20020), `demo-nn-bun-drizzle` (20030), and
  `demo-nn-bun-prisma` (20040); pods left running for browser checks.
- [x] Fixed rejected loopback dev origins in the template and four demos;
  headless Chrome now renders **API: ok** in every variant.
- [x] Permanent regression probes allowed/denied Origin and Referer requests,
  requires hydrated browser status, and blocks matrix receipts on failure.
- [x] Refreshed the matrix and regression checks after the origin fix: all four
  variants pass migrate/test/lint/build, actual runtime, restricted dev origins
  and browser hydration (2026-12-17); current matrix receipt saved.
- [x] User confirmed API display and browser Fast Refresh in all four acceptance
  demos (2026-12-17), with temporary heading edits restored.
- [x] Signed default commit, private repository, green GitHub CI verified by
  `just complete-next demo-nn-node-drizzle --confirm-hmr` (2026-12-17).
  CI reports a non-blocking Node 20 action-runtime deprecation for
  `actions/checkout@v4` and `actions/setup-node@v4`; upgrade action versions
  during Phase 9 CI maintenance, separately from the app's Node 24 pin.
- [x] Completion recorded before user-confirmed deletion of all four local demos.
- [x] User deleted the four disposable local demos and their volumes; read-only
  Phase 7 verification confirms all exact local resources are absent.
- [x] Factory signed commit/push.

### Refresh (2026-12-30)

The `leptos-rust` template addition invalidated this phase's evidence by
design (see [scaffold.md](scaffold.md)). All four variants were rescaffolded
(`demo-nn-node-drizzle`, `demo-nn-node-prisma`, `demo-nn-bun-drizzle`,
`demo-nn-bun-prisma`), rerun through the full matrix including browser
hydration, and the user re-confirmed Fast Refresh in all four. The default
(`node`+`drizzle`) was signed and pushed to a new private
`negrodario/demo-nn-node-drizzle` with green CI, then all four local demos
were removed per the normal flow. Phase 11's full acceptance checkpoint later
deleted that GitHub repo too during its end-to-end cleanup gate, so Phase 7
now shows `FAIL` again until another checkpoint is needed — the expected
resting state after a full acceptance+cleanup cycle.

Changing shared template inputs invalidates older Phase 5/6 evidence by design.
Refresh Phase 5 with two disposable Rust skeletons (both remain DB-only), and
rerun the existing `demo-dj` automated checkpoint. Its automated checks were
rerun successfully during this phase; your prior manual confirmations were
retained for the unchanged demo, not presented as newly performed tests.
Another template change requires another automated refresh.

Latest refresh (2026-12-17): Phase 6 automated checks and private CI verification
pass for unchanged `demo-dj`, retaining its previously recorded user attestations.
Phase 5 checks pass using fresh DB-only skeletons `gate7-axum` and `gate7-actix`;
their user-confirmed deletion and resource cleanup are verified; Phase 5 PASS.
Doctor reports Phase 7 PASS; factory commit/push is tracked separately by Phase 2.

## Later-phase regression refresh

Phase 8 changes shared factory inputs without changing Next's application.
`just refresh-next FIRST SECOND THIRD FOURTH` uses four **fresh disposable**
Next.js projects (one per runtime/ORM). It verifies the original Phase 7
receipt using the signed historical template, compares historical/current
rendered files, then reruns the complete automated matrix.

The comparison fails on any runtime, dependency, script, config or CI change.
Only README/AGENTS text, Copier source metadata and the specific addition of
Rust-only hook IDs to the generic CI skip list are exempt. A changed runtime
requires fresh user approval instead of silently carrying the old approval.
The historical fingerprint also included ignored Ruff-cache bytes; exact
temporary copies reconstruct that digest before verification. They are neither
executed nor treated as signed source, and are excluded from rendering.

Supplemental evidence is stored separately in `next-regression.json`, beside
the unchanged original `next.json`. It records new automated checks and retained
historical user approval, **not newly performed user HMR checks**. The existing
private default CI is reverified. User-confirmed deletion of all four new
regression projects/data is required before doctor accepts this supplement.
No new signed demo commit or GitHub repository is required for byte-equivalent
runtime inputs. Missing/changed historical evidence fails closed.
