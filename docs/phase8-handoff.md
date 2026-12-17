# Phase 8 handoff — regression cleanup/factory commit pending

Snapshot: 2026-12-17. **Phase 8 is not complete. Do not start Phase 9.**

User confirmed both browser/HMR and Neovim rust-analyzer checks, including
restored heading edits ("Everything checks out"). Next is the user-controlled
signed Axum commit/private repository/green CI step; do not request the same
manual confirmations again unless source changes invalidate them.

Update: the user signed/pushed Axum and its full workflow completed successfully.
`just complete-rust demo-axum --confirm-web-hmr --confirm-editor` verified
unchanged matrix sources, clean signed Axum HEAD, private matching GitHub main
and latest green push CI, and recorded completion. Next: user-confirmed local
Actix cleanup, earlier evidence refresh, then factory signed commit/push.

Latest update:

- User deleted `demo-actix` and its volumes; read-only Phase 8 verification passes.
  Keep `demo-axum` and `demo-dj`.
- Refreshed Django's automated checkpoint for the final template, retaining
  prior manual attestations only for the unchanged demo.
- Refreshed Phase 5 using fresh `gate8-axum` / `gate8-actix`; DB-only checks pass,
  their pods are stopped and user deletion remains pending.
- Added `bin/devkit-next-regression` / `just refresh-next`: verifies historical
  signed Phase 7 evidence, compares rendered runtime/CI inputs and reruns four
  fresh Next variants. The original Phase 7 receipt is never overwritten.
  Prior user approval can carry only for equivalent runtime inputs; no new
  browser HMR is silently asserted.
- Historical fingerprints included ignored Ruff-cache bytes. The refresh
  reconstructs the exact original digest with temporary cache copies alongside
  signed source, validates it, then removes those copies before rendering.
  Normalizing all gate fingerprints to exclude ignored caches is future
  maintenance; do not remove/alter current user caches to force a gate.
- Next refresh projects are `gate8-nn-node-drizzle`, `gate8-nn-node-prisma`,
  `gate8-nn-bun-drizzle`, `gate8-nn-bun-prisma`; no new signed commits or remotes.
  Refresh log: `/tmp/opencode/phase8-next-regression.log`.
- Next refresh **passed**: all four rendered variants are runtime-equivalent to
  the signed Phase 7 template; migrations, 32 app tests, lint/build, actual
  runtime, origin restrictions and browser hydration pass. Original Phase 7
  evidence is preserved; prior HMR/private CI approvals retained, not newly
  asserted. Supplemental receipt saved; user cleanup of all four refresh
  projects is pending.
- 110 factory tests and the template secret scan pass.

Final pre-commit update:

- User removed all six `gate8-*` regression projects and volumes; read-only
  verification confirms Phase 5/7 cleanup. Only `demo-axum` and `demo-dj` remain.
- Fixed doctor's stale numeric phase cutoff by discovering implemented phase
  functions; added regression coverage for Phase 8 PASS/FAIL versus Phase 9 TODO.
- All 111 factory tests pass. Doctor reports phases 0, 1, 3–8 PASS; Phase 2 fails
  only because factory changes are not yet signed, committed and pushed.
- **Next user step:** review/stage factory changes, sign the Phase 8 commit,
  push main, then run doctor. Do not start Phase 9 until phases 0–8 pass.

The earlier steps below are historical context, superseded by this update.

## State

- Factory `~/Coding/dev`, `main`: Phase 8 work is uncommitted. Preserve it.
- Implemented both Rust framework templates, shared React/Vite frontend,
  migrations, SQLx offline metadata, generated clients, Quadlet/cache units,
  just recipes, language hooks, generated CI and `bin/devkit-rust` gate.
- Seven render variants and 101 factory tests pass; template secret scan clean.
- Full acceptance matrix passes: health, Swagger/OpenAPI, migrations,
  five backend + three frontend tests per variant, lint/build, offline query
  compilation, online SQLx metadata consistency and real browser hydration.
- Warm bacon reload: Axum 1.511s, Actix 1.510s. Temporary source edits restored.
- First matrix caught an unused Actix import; fixed conditionally in the
  template and existing demo. Final log: `/tmp/opencode/phase8-matrix2.log`.
- Exact labelled temporary preparation DB and three caches removed. Generated
  fixture sources remain under `/tmp/opencode/`, not in project repositories.
- Private receipt: `${XDG_STATE_HOME:-~/.local/state}/devkit/rust.json`.
  Never hand-edit receipts to make gates pass.

## Demos

| Project | Web | API | DB |
| --- | --- | --- | --- |
| `demo-axum` | 20010 | 20011 | 20012 |
| `demo-actix` | 20020 | 20021 | 20022 |

All addresses are IPv4 loopback; API paths are `/health`,
`/api-docs/openapi.json`, `/docs/` (plus `/api/health` for the Vite proxy).
Pods are running for user checks. Neither Rust demo has an agent-created commit
or remote. Keep both until `complete-rust` succeeds. Keep existing `demo-dj`.
Never read/print/edit/stage private `.env`; runtime recipes consume it.

## Next steps, in order

1. **USER:** open both web pages; confirm API: ok. Temporarily change a heading
   in each `frontend/src/App.tsx`, verify HMR without browser refresh, restore.
   Open `backend/src/db.rs` from the project shell in nvim and verify host
   rust-analyzer imports and SQLx macros without errors. Obtain confirmation;
   automated hydration/reload does not assert user browser/editor checks.
2. Host rustfmt and offline Clippy hooks **pass in both demos**; Clippy log:
   `/tmp/opencode/phase8-host-hooks.log`. Both host checks use
   normal rustup toolchains, not host bacon/sccache/SQLx CLI installations.
3. **USER:** review/sign Axum's initial commit, create/push `demo-axum` as a
   private GitHub repo, and wait for green generated CI. See `docs/react-rust.md`.
   No unattended signed commits, repo creation or visibility changes.
4. Once manual checks and CI pass:
   `just complete-rust demo-axum --confirm-web-hmr --confirm-editor`.
   This verifies unchanged source, signed clean Axum HEAD, private matching
   GitHub main and latest green push CI, then records completion.
5. **USER:** only after completion, run printed `devkit rm demo-actix --volumes`
   and confirm the exact name. Keep Axum and Django for later acceptance.
6. Refresh earlier gate evidence as needed after final shared-template changes.
   Phase 5 now tests DB-only orchestration in fresh disposable projects using
   explicit pod/DB startup; all stack templates now include applications.
   Prior Phase 7 receipt is stale by fingerprint, not a new Next.js failure;
   do not silently attest new HMR checks or rewrite its old receipt.
   The unchanged Django demo already passed its automated regression, reusing
   prior user attestations, before the last Actix-only template import fix;
   rerun its automated check after the final template state.
7. **USER:** review/sign/push factory changes, then doctor must pass 0–8.

See [React/Rust details](react-rust.md). Node 20 action-runtime warnings for
checkout/setup-node v4 are deferred to Phase 9 CI maintenance, as agreed in
Phase 7; they do not change the app's Node 24 pin.
