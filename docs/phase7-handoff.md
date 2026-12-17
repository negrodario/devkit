# Phase 7 handoff — resumed, user gates pending

Snapshot: **2026-12-17 UTC / 2026-12-16 local**.
User requested a state record and a pause until tomorrow.
**Phase 7 is not complete. Do not start Phase 8 yet.**

## Resume update — 2026-12-17

- Preserved all existing Phase 7 work and the four acceptance projects.
- Added permanent checks to `bin/devkit-next`: probe a real development asset
  with allowed/denied `Origin` and no-cors `Referer` headers, then require
  **API: ok** in the hydrated DOM using an isolated Chrome/Chromium profile.
  Browser failures prevent a successful matrix receipt. No sandbox bypass.
- Added five regression tests for these checks, including rejected loopback,
  accidentally allowed unrelated origins, missing browsers and misleading
  script payloads. `just check` passes **87 tests**.
- `just test-templates` passes all seven variants, including restricted loopback
  origin configuration. Live origin and hydrated DOM checks pass all four demos.
- Full acceptance matrix refresh **passed**: all four variants passed migrations,
  32 app tests total, lint, production build, actual runtime, restricted dev
  origins and hydrated browser status. The private matrix receipt is current.
  Log: `/tmp/opencode/phase7-matrix-resume.log`.
- User confirmed the API display and browser Fast Refresh checks for all four
  demos on 2026-12-17 ("Everything checks out"), including restored test edits.
- User signed/pushed the default demo and reported green CI.
  `just complete-next demo-nn-node-drizzle --confirm-hmr` verified the unchanged
  matrix sources, clean signed default commit, private repo, matching remote
  main and latest green push CI; completion is recorded.
- CI has a non-blocking Node 20 action-runtime warning for checkout/setup-node
  v4. Upgrade these during Phase 9 CI maintenance; this is not the app runtime.
- User deleted all four local Next.js demos and volumes. Read-only Phase 7
  verification confirms cleanup and remote CI; doctor reports Phase 7 PASS.
- Refreshed Phase 5 using fresh `gate7-axum` / `gate7-actix` DB-only skeletons.
  All checks pass; user deleted both skeletons and their volumes. Read-only
  verification confirms cleanup; Phase 5 PASS.
- Refreshed Phase 6 automated tests, lint/build, API/client, host dependencies,
  signed unchanged HEAD and private CI successfully. Retained the previously
  recorded user manual attestations for unchanged `demo-dj`; no new manual
  browser/editor checks claimed.
- Current doctor: phases 0, 1, 3–7 PASS; Phase 2 awaits factory signed
  commit/push; phases 8–11 TODO.
- No signed commit, repository creation or deletion performed by the agent.

The original snapshot below is historical; the resume update supersedes its
statements about missing permanent regressions.

## Repository state

- Factory: `~/Coding/dev`, branch `main`. Phase 7 changes are **uncommitted**.
  Do not reset, discard, regenerate over, or delete this work.
- Phase 6 was completed before Phase 7 began. `projects/demo-dj` is clean,
  on `main`, with signed commit `9b20921` and its existing private GitHub remote.
- Four Phase 7 acceptance projects exist. Each has an initialized `main`
  repository, **no commits and no remote**. No Next.js GitHub repository was
  created by the agent. All four must be kept until the completion step below.
- Agents must not read, print, stage, or edit private `.env` files. Existing
  credentials are already generated; do not recreate them.

## Running services

All five project pods were **Running** at the pause; nothing was stopped.
Ports are IPv4 loopback only:

| Project | Web / API | Host PostgreSQL |
| --- | --- | --- |
| `demo-dj` | web 20000; API 20001 | 20002 |
| `demo-nn-node-drizzle` | http://127.0.0.1:20010 | 20012 |
| `demo-nn-node-prisma` | http://127.0.0.1:20020 | 20022 |
| `demo-nn-bun-drizzle` | http://127.0.0.1:20030 | 20032 |
| `demo-nn-bun-prisma` | http://127.0.0.1:20040 | 20042 |

For Next.js, `/api/health` shares the web port; base+1 is unused.
Use generated `just` recipes for project operations. Pods intentionally do not
autostart after a reboot; use `just up` if needed. Do not delete `demo-dj`.

## Implemented

See [Next.js details](next-node.md) for design and handover commands.

- Full Next.js App Router template for Node/Bun × Drizzle/Prisma.
- PostgreSQL-backed health, a client health display, committed migrations,
  separate frozen pnpm/Bun lockfiles, eight app tests per variant.
- Quadlet app/cache units, project commands, language pre-commit hook, generated
  CI with a built-server health/runtime probe.
- `bin/devkit-next`: matrix evidence, explicit user HMR confirmation, signed
  private default CI verification, and read-only cleanup verification.
- Factory recipes: `check-next` and `complete-next`; doctor now includes Phase 7.
- Next's own CLI generated `app/AGENTS.md` in the demos. Read its instructions,
  including installed Next documentation, before editing app code. Do not
  blindly delete these generated instruction files.

## Verification already performed

Before the latest loopback-origin fix:

- All seven Copier variants rendered, passed shared hooks, and generated
  valid Quadlets.
- All **82 factory tests** passed; template secret scan passed.
- All four disposable integration variants passed frozen install, DB-backed
  health, migrations, eight tests each (**32 app tests**), lint, production
  compilation, source changes observed through fresh HTTP responses, and a
  whole-pod restart.
- Smoke runtime resources were cleaned. Debug/test sources remain under
  `/tmp/opencode/`; they are not required permanent project files.
- The four real acceptance projects passed `just check-next`, saving a matrix
  receipt and leaving their pods running. This receipt is **now stale** because
  the origin fix changed template inputs and demo configurations afterward.
- Django's automated checkpoint was rerun successfully during Phase 7, reusing
  the user's earlier confirmations for its unchanged demo. That receipt is
  also **now stale** after subsequent shared-template changes.

**Important:** HTTP health, compilation and a page fetched over HTTP did not
prove successful browser hydration. The user found this gap; do not call the
browser/HMR checks passed on the strength of those earlier tests.

## Two compatibility fixes

### 1. Bun + Prisma + Turbopack — fixed and integration-tested

Prisma's hashed external module aliases failed to resolve under Bun.
Only Bun/Prisma now emits:

```ts
transpilePackages: ["@prisma/client", "@prisma/adapter-pg", "pg"],
```

The full Bun/Prisma integration test passed afterward, including the actual
request-handler runtime being Bun. No silent Node fallback was used.
Related report: <https://github.com/prisma/prisma/issues/29025>.

### 2. All four browsers stuck at `API: loading` — latest fix

The user reported all four pages staying on **API: loading**.
Investigation reproduced that state in an isolated headless Chrome profile.
All direct health endpoints were healthy, but Next 16.5.2 logged blocked
dev-resource/HMR requests from `127.0.0.1`.

The installed Next guide
`node_modules/next/dist/docs/app/api-reference/config/next-config-js/allowedDevOrigins.md`
documents the hostname-only development allowlist. A browser-style request
with a loopback `Origin` reproduced HTTP 403 before the fix.

Added this to **both the template and all four existing demo configs**:

```ts
// The host uses loopback while the container binds to 0.0.0.0.
allowedDevOrigins: ["127.0.0.1", "localhost"],
```

Files:

- `template/{% if stack == 'next-node' %}app{% endif %}/next.config.ts.jinja`
- `projects/demo-nn-*/app/next.config.ts` (four configs; no unrelated edits)

After the change, isolated **headless Google Chrome rendered `API: ok` on all
four URLs**. This was an actual hydrated DOM check, not just an endpoint probe.
Only loopback origins were allowed; no wildcard or blanket CORS bypass was added.

**Not done after this latest fix:** refreshed matrix receipt, another complete
lint/build/regression run, permanent automated origin/hydration regression,
or user re-verification of the pages and Fast Refresh. No manual HMR
confirmations have been recorded.

## Doctor at pause

| Phase | Status | Reason |
| --- | --- | --- |
| 0, 1, 3, 4 | PASS | Existing evidence still valid |
| 2 | FAIL | Factory changes uncommitted/unpushed |
| 5 | FAIL | Shared-template fingerprint stale |
| 6 | FAIL | Shared-template fingerprint stale; not a newly observed Django failure |
| 7 | FAIL | Matrix fingerprint stale; browser/HMR/CI/cleanup not completed |
| 8–11 | TODO | Not implemented |

Private receipts live under `${XDG_STATE_HOME:-~/.local/state}/devkit/`.
Do not edit receipts by hand to make gates pass.

## Resume in this order

1. Read this handoff, `docs/next-node.md`, current Git status, and applicable
   project `AGENTS.md` files. Preserve any new user work.
2. Recheck all four pages in a real browser after the origin fix. Add a
   permanent regression that catches development requests with browser
   `Origin`/`Referer` headers being rejected; preferably also exercise actual
   hydration. Keep untrusted origins blocked.
3. Run `just check`, `just test-templates`, and refresh the acceptance matrix:

   ```sh
   cd ~/Coding/dev
   just check-next demo-nn-node-drizzle demo-nn-node-prisma demo-nn-bun-drizzle demo-nn-bun-prisma
   ```

4. **USER:** hard-refresh the four URLs, verify **API: ok**, change each
   `app/src/app/page.tsx` heading, verify it updates without a browser refresh,
   and restore the edit. Obtain explicit confirmation; the previous report
   was a failure, not a confirmation.
5. **USER:** review/sign the default `demo-nn-node-drizzle` initial commit,
   create/push its **private** GitHub repository, and check generated CI.
   Only the default variant needs this GitHub round-trip. Never create a
   signed commit/repository unattended.
6. Once all four manual HMR checks and default CI really pass:

   ```sh
   cd ~/Coding/dev
   just complete-next demo-nn-node-drizzle --confirm-hmr
   ```

   This requires restored/unchanged matrix source, a clean signed default
   commit, private visibility, matching GitHub main, and latest green push CI.
7. **USER:** only after completion is recorded, run the four printed
   `devkit rm NAME --volumes` commands and type each exact name to confirm.
   This removes local demos/data, not GitHub repositories. Keep `demo-dj`.
8. Refresh Phase 5 using two **fresh disposable Rust skeletons** (Axum/Actix
   choices; still DB-only), run `just check-skeletons FIRST SECOND`, and hand
   their deletion confirmations to the user. Refresh Phase 6's automated
   checkpoint on the existing, unchanged `demo-dj`; distinguish retained
   earlier user attestations from any new tests.
9. **USER:** review, sign, commit and push the factory changes. Run doctor;
   phases 0–7 should then pass. Update the gate record with actual results.

Do not mark the phase complete early, schedule work automatically, or begin
Phase 8 without the user's next instruction.
