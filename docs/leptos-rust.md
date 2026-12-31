# Phase 12 — Leptos (Axum/Actix)

**Implemented and checkpointed.** The local matrix, user browser/editor checks,
signed private Axum CI, Actix cleanup and factory push have all passed; see the
[Gate](#gate) section and its refresh note below. Phase 11's full
acceptance/cleanup gate retires each checkpoint's demo afterward by design —
`just check-leptos` reproduces this checkpoint on demand.

## Design

- Rust 1.100.1, Leptos 0.8.23 with Axum 0.8.9 or Actix-web 4.24.1, SQLx 0.9.1.
- One isomorphic crate, not a frontend/backend split: `src/app.rs` holds the
  shared `shell`/`App`/`HomePage` components and the `#[server]` `get_health`
  function; only `src/main.rs` and the `ssr` feature's framework dependencies
  vary with `backend_framework`.
- The crate compiles twice, selected by Cargo feature, not by directory:
  `ssr` (native, `leptos_axum`/`leptos_actix`, SQLx, `src/main.rs`'s binary)
  and `hydrate` (wasm32-unknown-unknown, `wasm-bindgen`, `src/lib.rs`'s
  `hydrate()`). `cargo-leptos` drives both builds from one `cargo leptos
  watch`/`build` invocation; `[package.metadata.leptos]` in `app/Cargo.toml`
  wires `bin-features`/`lib-features` to them.
- `GET /health` is a plain Axum/Actix route in `src/health_route.rs`,
  independent of Leptos server functions, returning the same
  `{"status":"ok","db":true}`/HTTP 503 contract as the other Rust stack. The
  page itself calls the isomorphic `get_health` server function directly
  during SSR and over the network after hydration, rendering `API: ok` in a
  `role="status"` element once Suspense resolves.
- Startup applies embedded migrations through a single `OnceLock<PgPool>`,
  read by both the route and the server function, avoiding framework-specific
  request-context plumbing for the DB handle.
- Runtime compilation uses committed `app/.sqlx/` with `SQLX_OFFLINE=true`.
  Tests still use a real PostgreSQL DB. CI also compiles the `ssr` feature with
  no `DATABASE_URL`, then verifies metadata online with the pinned SQLx CLI.
- No separate typed frontend client or OpenAPI/Swagger: there is no frontend
  process to generate a client for, and the server function boundary is
  Leptos's own, not a hand-maintained HTTP API.

## Daily commands

```sh
just up
just migrate
just test
just lint
just build
just sqlx-prepare       # update query metadata after schema/query changes
just sqlx-check         # compare offline metadata to live DB
just sccache-stats
just down
```

The pod publishes the app at `port_base` (API port `port_base + 1` is reserved
but unpublished, like `next-node`); PostgreSQL is at `port_base + 2`, on IPv4
loopback. Do not edit/read private `.env`; the CLI creates it and direnv loads
the host URL. `DEVKIT_CONTAINER=1` selects the pod-local URL in the app.
Migration/prepare recipes select it explicitly for the SQLx CLI.

`just test` runs `cargo leptos test --cargo-locked`, and `just lint` checks
`cargo fmt`, then Clippy separately for each feature/target pair:
`--no-default-features --features ssr --lib --bins` natively, and
`--no-default-features --features hydrate --target wasm32-unknown-unknown
--lib` for the wasm client, mirroring cargo-leptos's own feature split.

Edit `app/src/health_route.rs` to exercise `cargo leptos watch`, which
recompiles and restarts the server on change (the single `Exec=` of
`dk-{name}-app.container`; there is no separate bacon/cargo-watch process like
`react-rust`). Registry, `/opt/target` and sccache caches are project-specific
volumes, matching `react-rust`; there is no pnpm cache volume since there is no
separate frontend. Keep `UserNS=keep-id` only on the pod.

Host rust-analyzer uses the root toolchain pin, a separate local target and
direnv's host DATABASE_URL. Launch nvim from the project shell. cargo-leptos,
sccache, wasm-bindgen-cli, binaryen (`wasm-opt`) and the SQLx CLI stay in the
image; do not install them on the host. Mason remains the rust-analyzer source.

## Acceptance and user handover

```sh
devkit new leptos-rust demo-lep-axum --backend axum
devkit new leptos-rust demo-lep-actix --backend actix --no-github
just check-leptos demo-lep-axum demo-lep-actix
```

The matrix runs both applications, migrations, SQL metadata preparation/check,
DB-backed tests, lint/build, offline `ssr` compilation, and browser hydration
(the same headless-Chrome `role="status"` check used by `next-node` and
`react-rust`, since the rendered markup is the same shape). It temporarily
edits only the expected generated health route, observes an HTTP response
change, measures a warm `cargo leptos watch` reload, restores the source and
waits for normal health. Concurrent source changes are never overwritten.
Leave both demos intact afterward.

**YOU:** confirm web **API: ok** and browser hydration/HMR in both demos.
Restore edits. Open Rust sources in nvim: rust-analyzer must resolve imports
and SQL macros without errors, using the running DB/host URL. No new editor
configuration is applied by the agent.

**YOU:** review/sign the Axum initial commit and create/push its private repo.
Wait for generated CI to pass:

```sh
cd ~/Coding/dev/projects/demo-lep-axum
git add -A
git diff --cached --stat
git commit -S -m "Initial Leptos Axum application"
gh repo create negrodario/demo-lep-axum --private --source . --push
gh run watch
```

Then, only after the manual checks and CI:

```sh
cd ~/Coding/dev
just complete-leptos demo-lep-axum --confirm-web-hmr --confirm-editor
```

This verifies unchanged matrix source, the signed clean Axum commit, private
repo, matching remote main and green latest push CI before recording completion.
It prints the user-confirmed Actix cleanup command. Keep Axum for later
editor/acceptance checks; no GitHub repository is deleted.

Evidence is private local state at
`${XDG_STATE_HOME:-~/.local/state}/devkit/leptos.json`. Doctor verification is
read-only and never starts services, edits source or deletes resources.
Shared-template changes invalidate earlier receipts until their checks are
refreshed; stale evidence is not a newly observed application failure.

## Implementation checkpoint (2026-12-30)

- Fixed four real bugs found by actually building/running both variants
  (never by inspection alone):
  - `hydrate` was missing `dep:wasm-bindgen`, matching every official Leptos
    starter template; `#[wasm_bindgen]` in `src/lib.rs` could not have linked
    without it. Confirmed fixed by compiling the `hydrate`/wasm32 target for
    both frameworks with `--locked` (no Cargo.lock changes needed).
  - `sqlx-prepare`/`sqlx-check` used `--lib --bins`, so running the documented
    `just sqlx-prepare` silently pruned the `#[cfg(test)]` query's offline
    metadata (present and correct in the committed template), breaking
    `cargo leptos test` immediately after. Changed to `--all-targets`
    (matching `react-rust`) in the justfile, CI and the Phase 12 script's own
    offline-compile proof.
  - `src/health_route.rs.jinja`, `src/server/db.rs` and the Actix branch of
    `src/main.rs.jinja` didn't match the pinned rustfmt's actual output
    (import order placing `crate::` paths before external crates, and two
    width-based wrapping differences); caught by `just lint`, not by reading
    the source.
  - The Phase 12 reload probe assigned a `&str` literal to `Health.status`,
    which is `String` here (unlike `react-rust`'s `&'static str`, since this
    type also round-trips over the isomorphic server function); fixed to
    append `.to_string()`.
- Rebuilt the local `rust` image with `cargo-leptos` 0.3.14, `wasm-bindgen-cli`
  0.2.131, binaryen and the `wasm32-unknown-unknown` target; confirmed all
  four present and working inside the image before running anything else.
- All nine Copier template variants (including both Leptos backends) render
  cleanly through `bin/devkit-skeletons render`, with no backend/frontend
  leakage into the Leptos layout.
- Full acceptance matrix **passed** on `demo-lep-axum`/`demo-lep-actix`:
  migrations, SQLx online prepare/check, two backend tests per variant,
  `cargo leptos build --release` (including `wasm-opt`), Clippy for both the
  `ssr` and `hydrate`/wasm32 feature/target pairs, and actual headless-Chrome
  hydration (`API: ok`) for both frameworks.
- Warm `cargo leptos watch` reload measured **3.794s Axum**, **4.553s Actix**;
  both health-route probes restored and normal health recovered, including
  after the probe's own compile failure during debugging (the finally-block
  restore-and-recover path was exercised for real, not just in unit tests).
- All 157 factory regression tests pass, including a new `tests/test_leptos.py`
  mirroring `test_rust.py`'s coverage.
- User browser hydration/HMR and host rust-analyzer confirmation, and the
  signed/private Axum demo with green CI, are still pending (see Gate below).

## Gate

- [x] Both variants healthy, SSR and hydration.
- [x] Migrations, DB/error/HTTP tests, lint and build in both.
- [x] SQLx offline compilation and online metadata consistency.
- [x] Measured `cargo leptos watch` reload and source restored in both.
- [x] User browser hydration/HMR and host rust-analyzer confirmation.
- [x] Signed/private Axum repo, latest push CI green, verified by
  `just complete-leptos demo-lep-axum --confirm-web-hmr --confirm-editor`.
- [x] Completion recorded, Actix local demo/data removed by user and verified.
- [x] Earlier gate receipts refreshed as needed; factory signed commit/push.

### Refresh (2026-12-30)

`demo-lep-axum` was kept locally after the checkpoint above for later
editor/acceptance checks, as planned. Phase 11's full acceptance checkpoint
later deleted it (local and its private GitHub repo) during its end-to-end
cleanup gate, so Phase 12 now shows `FAIL` again until another checkpoint is
needed — the expected resting state after a full acceptance+cleanup cycle,
matching the same pattern already documented for Phases 6–8.
