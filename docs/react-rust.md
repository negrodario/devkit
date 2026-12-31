# Phase 8 — React + Rust (Axum/Actix)

**Implemented and checkpointed.** The local matrix, user browser/editor checks,
signed private Axum CI, Actix cleanup and factory push have all passed; see the
[Gate](#gate) section and its refresh notes below. Phase 11's full
acceptance/cleanup gate retires each checkpoint's demo afterward by design —
`just check-rust` reproduces this checkpoint on demand.

## Design

- Rust 1.100.1, Axum 0.8.9 or Actix-web 4.24.1, SQLx 0.9.1.
- Shared configuration, DB pool/migrations, health result and errors. Only the
  Cargo framework dependencies, `main.rs` and `routes/` vary.
- `GET /health` runs compile-time-checked SQL SELECT 1 and returns
  `{"status":"ok","db":true}`; unavailable DB returns HTTP 503 without driver
  details. `/api/health` is an alias for the shared Vite frontend proxy.
- Utoipa 6 and vendored Swagger UI 10: `/api-docs/openapi.json`, `/docs/`.
  No CDN or build-time Swagger zip download required.
  The binary's `--openapi` mode exports the schema without connecting to a DB.
- React/Vite/TypeScript frontend is shared with Django; Rust's schema is
  generated separately from its OpenAPI. Keep generated clients committed.
- Startup applies embedded migrations. The initial migration creates a probe
  table; tests verify its seeded value as well as the live health query.
- Runtime compilation uses committed `backend/.sqlx/` with `SQLX_OFFLINE=true`.
  Tests still use a real PostgreSQL DB. CI also compiles with no DATABASE_URL,
  then verifies metadata online with the pinned SQLx CLI.

## Daily commands

```sh
just up
just migrate
just gen-api
just test
just lint
just build
just sqlx-prepare       # update query metadata after schema/query changes
just sqlx-check         # compare offline metadata to live DB
just sccache-stats
just down
```

The pod publishes web at port_base, API at base+1 and PostgreSQL at base+2,
all on IPv4 loopback. Do not edit/read private `.env`; the CLI creates it and
direnv loads the host URL. `DEVKIT_CONTAINER=1` selects the pod-local URL in the
Rust app. Migration/prepare recipes select it explicitly for the SQLx CLI.

Edit `backend/src/routes/health.rs` to exercise bacon. The headless run-long job
kills/restarts the server on changes. Registry, `/opt/target`, sccache and pnpm
caches are project-specific volumes. Keep `UserNS=keep-id` only on the pod.

Host rust-analyzer uses the root toolchain pin, a separate local target and
direnv's host DATABASE_URL. Launch nvim from the project shell. Bacon,
cargo-watch, sccache and the SQLx CLI stay in the image; do not install them on
the host. Mason remains the rust-analyzer source.

## Acceptance and user handover

```sh
devkit new react-rust demo-axum --backend axum
devkit new react-rust demo-actix --backend actix --no-github
just check-rust demo-axum demo-actix
```

The matrix runs both applications, migrations, typed-client generation,
SQL metadata preparation/check, DB-backed tests, lint/build, offline compilation,
OpenAPI/Swagger and browser hydration. It temporarily edits only the expected
generated route, observes an HTTP response change, measures warm bacon reload
(target <15s), restores the source and waits for normal health. Concurrent
source changes are never overwritten. Leave both demos intact afterward.

**YOU:** confirm web **API: ok** and browser HMR in both demos. Restore edits.
Open Rust sources in nvim: rust-analyzer must resolve imports and SQL macros
without errors, using the running DB/host URL. No new editor configuration is
applied by the agent.

**YOU:** review/sign the Axum initial commit and create/push its private repo.
Wait for generated CI to pass:

```sh
cd ~/Coding/dev/projects/demo-axum
git add -A
git diff --cached --stat
git commit -S -m "Initial React Axum application"
gh repo create negrodario/demo-axum --private --source . --push
gh run watch
```

Then, only after the manual checks and CI:

```sh
cd ~/Coding/dev
just complete-rust demo-axum --confirm-web-hmr --confirm-editor
```

This verifies unchanged matrix source, the signed clean Axum commit, private
repo, matching remote main and green latest push CI before recording completion.
It prints the user-confirmed Actix cleanup command. Keep Axum and Django for
later editor/acceptance checks; no GitHub repository is deleted.

Evidence is private local state at
`${XDG_STATE_HOME:-~/.local/state}/devkit/rust.json`. Doctor verification is
read-only and never starts services, edits source or deletes resources.
Shared-template changes invalidate earlier receipts until their checks are
refreshed; stale evidence is not a newly observed application failure.

## Implementation checkpoint (2026-12-17)

- Initial disposable preparation compiled both framework variants and passed
  five backend tests in each against PostgreSQL 18.
- Generated separate pinned Cargo.lock files and SQLx metadata for both
  production/test queries; both frameworks produce identical frontend API types.
- Fresh fixtures pass rustfmt and compile offline to export OpenAPI.
- All seven template variants pass generic hooks and Quadlet generation.
- All 101 factory regression tests pass; template secret scan is clean.
- The existing unchanged Django demo passes its automated regression checkpoint,
  including private CI verification, retaining earlier user manual attestations.
- Full acceptance matrix **passed** on `demo-axum` / `demo-actix`: five backend
  and three frontend tests per variant (16 total), migrations, lint/build,
  online metadata consistency, offline compilation, OpenAPI/Swagger and actual
  browser hydration. Log: `/tmp/opencode/phase8-matrix2.log`.
- Warm bacon reload measured **1.511s Axum**, **1.510s Actix**; both source
  probes restored and normal health recovered.
- Initial matrix caught an Actix-only unused pool import under strict Clippy.
  Its template import is now conditional, the existing Actix demo was corrected,
  and the complete matrix passed afterward; no warnings were suppressed.
- Host rustfmt and offline Clippy pre-commit hooks pass in both demos.
  User separately confirmed browser/HMR and Neovim rust-analyzer imports/SQLx
  macros in both demos (2026-12-17); hook compilation alone was not treated as
  an editor attachment/import-resolution test.
- Preparation DB and all three exact labelled cache volumes were removed.
  Source fixtures remain under `/tmp/opencode/`; no private `.env` was read.
- Final earlier-gate refresh passed: Phase 5 DB-only orchestration, unchanged
  Django regression/private CI, and all four runtime-equivalent Next variants.
  Next's original user approval/evidence is preserved with separate supplemental
  regression evidence. User removed all six fresh regression projects and
  volumes; read-only verification confirms cleanup. Factory signed commit/push
  remains pending.
- Doctor now discovers implemented phase functions instead of using a numeric
  phase cutoff; regression coverage prevents Phase 8 being mislabeled TODO.
  All 111 factory tests pass.

## Gate

- [x] Both variants healthy, OpenAPI/Swagger and typed clients.
- [x] Migrations, DB/error/HTTP tests, lint and build in both.
- [x] SQLx offline compilation and online metadata consistency.
- [x] Measured bacon reload and source restored in both.
- [x] User browser HMR and host rust-analyzer confirmation (2026-12-17).
- [x] Signed/private Axum repo, latest push CI green, verified by
  `just complete-rust demo-axum --confirm-web-hmr --confirm-editor`.
- [x] Completion recorded, Actix local demo/data removed by user and verified.
- [x] Earlier gate receipts refreshed as needed; factory signed commit/push.

### Refresh (2026-12-30)

The `leptos-rust` template addition invalidated this phase's evidence by
design (see [scaffold.md](scaffold.md)). Fresh `demo-axum`/`demo-actix`
projects were re-run through the full matrix (migrations, typed-client
generation, SQLx offline/online checks, DB-backed tests, lint/build, OpenAPI,
measured bacon reload 1.761s); the user re-confirmed browser HMR and
rust-analyzer import/SQL-macro resolution in both. `demo-axum` was signed and
pushed to a new private `negrodario/demo-axum` with green CI; `demo-actix` was
removed immediately afterward per the normal flow. Phase 11's full acceptance
checkpoint later deleted `demo-axum` (local and GitHub) during its end-to-end
cleanup gate, so Phase 8 now shows `FAIL` again until another checkpoint is
needed — the expected resting state after a full acceptance+cleanup cycle.
