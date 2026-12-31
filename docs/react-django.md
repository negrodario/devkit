# Phase 6 — React/Django

The PDF's Phase 6 is React/Django (the source plan's shorter build-order list
numbers it differently). Next.js and Rust remain PostgreSQL-only skeletons.

## Implemented

- Django **5.2.20 LTS**, with Python 3.14 support, django-ninja, psycopg 3,
  django-environ, gunicorn, pytest-django and ruff; committed `uv.lock`.
- `/api/health` executes SELECT 1 and returns `{"status":"ok","db":true}`;
  a database error returns HTTP 503. OpenAPI: `/api/openapi.json`;
  Swagger UI: `/api/docs`.
- React/TypeScript/Vite, pnpm **12.29.0** (matches the Node image), flat ESLint,
  Prettier and Vitest; committed `pnpm-lock.yaml`.
- A generated OpenAPI declaration used by the health UI. `just gen-api`
  regenerates it against the running API. Vite proxies `/api` over pod localhost.
- Django and Vite containers, pod-level keep-id, IPv4 loopback ports, named
  venv/uv/pnpm cache volumes. Python's container venv is `/opt/venv`;
  `just host-sync` explicitly creates `backend/.venv` for basedpyright.
- Generated CI: PostgreSQL 18, locked dependencies, migrations, backend tests
  and lint, frontend lint/test/build, OpenAPI client drift check, gitleaks.
  Application pre-commit hooks lint both languages; the global gitleaks-first
  chain is unchanged.

These are development settings and dev servers, not a production deployment.
Only the API receives the private environment file; Vite does not.
The API selects `DATABASE_URL_CONTAINER` only with `DEVKIT_CONTAINER=1`;
host tooling uses `DATABASE_URL` and its published database port.

## Agent verification

A disposable rootless Quadlet stack passed:

- `just up`, API health directly and through Vite, OpenAPI client regeneration
  with byte-identical output to the committed declaration.
- `just migrate`, four PostgreSQL-backed/backend tests, three frontend tests.
- `just lint`, `just build`, `just host-sync`, host `manage.py check`.
- A temporary health implementation change was observed through Django's
  autoreloader, then restored; `just restart pod` recovered the entire stack.
- All disposable pods, installed unit directories, and four named volumes
  were removed. Rendered smoke-test files remain under `/tmp/opencode/` only.
- All seven Copier variants render, pass shared pre-commit checks and generate
  valid Quadlets. Other stacks do not get Django application files or units.

Integration testing caught and fixed raw Quadlet `Volume=` quoting, connection
resets during startup, and the template engine needed by Ninja's Swagger UI.
pnpm 12 emits multi-document YAML, so check-yaml allows multiple documents.
TypeScript stays at 5.9.3 to satisfy openapi-typescript's peer requirement.

## Gate status — 2026-12-17 UTC

- [x] Signed, clean `demo-dj` HEAD matches its private GitHub main; latest push CI green.
- [x] Live health directly and through Vite, OpenAPI/client generation, migrations,
  seven application tests, lint, build, and host dependency sync pass.
- [x] User verified the page, Django autoreload, browser HMR, and Neovim
  basedpyright/import navigation; temporary edits restored.
- [x] `just check-django demo-dj --confirm-api-reload --confirm-web-hmr --confirm-editor`
  recorded the checkpoint; Phase 6 verification passes.
- [x] Phase 5 checkpoint refreshed with `phase6-gate-nn` and `phase6-gate-rs`;
  user removed both projects and volumes, and cleanup verification passes.
- [x] Factory template changes reviewed, signed, committed, and pushed.

### Refresh (2026-12-30)

The `leptos-rust` template addition changed the shared `template/` fingerprint,
invalidating this phase's evidence by design (see [scaffold.md](scaffold.md)).
A fresh `demo-dj` was scaffolded, fully re-run (health, OpenAPI client, migrate,
seven tests, lint, build, host-sync), signed, pushed to a new private
`negrodario/demo-dj`, and its generated CI confirmed green; the user re-confirmed
the page, Django autoreload, browser HMR, and Neovim basedpyright navigation.
Phase 11's full acceptance checkpoint then deleted this `demo-dj` (local and
GitHub) as part of its end-to-end cleanup gate, so Phase 6 now shows `FAIL`
again until another checkpoint is needed — this is the expected resting state
once the platform's full acceptance+cleanup cycle has run, not a regression.

## User handover

The agent scaffolds `demo-dj` with `devkit new react-django demo-dj` and stops
before signing or creating a repository. Before the initial commit, install the
dependencies needed by the new language hooks:

```sh
cd ~/Coding/dev/projects/demo-dj
just up
just migrate
just gen-api
just test
just lint
just host-sync
git add -A
git diff --cached --stat
git commit -S -m "Initial React Django application"
gh repo create negrodario/demo-dj --private --source . --push
```

Review the staged files first: `.env`, `.venv`, `node_modules` and build output
must not be staged. Never paste private `.env` contents or credentials.

Then check:

1. The web URL printed in the generated README shows **API: ok**.
2. Change a visible label in `frontend/src/App.tsx`: it updates in the browser
   without refresh. Restore the change afterward.
3. Change the healthy status response in `backend/core/api.py` temporarily
   (keep it within the declared `"ok" | "error"` schema), observe the API response
   update automatically, then restore it.
4. Open `backend/config/wsgi.py` in Neovim, confirm basedpyright attaches
   with `backend/.venv`, and navigate to the definition of `get_wsgi_application`.
5. `gh run watch` shows the private project's generated CI succeeding.

Record the checkpoint only after performing those manual checks:

```sh
cd ~/Coding/dev
just check-django demo-dj --confirm-api-reload --confirm-web-hmr --confirm-editor
devkit doctor
```

The confirmation flags are explicit **user attestations**, not automated editor
or browser tests. Without them, doctor cannot report Phase 6 PASS.
The checker reruns the application commands, verifies a clean signed demo HEAD
matches private GitHub main, and requires its latest push CI run to be green.
Evidence is private local state at `${XDG_STATE_HOME:-~/.local/state}/devkit/django.json`,
bound to template inputs and the demo commit. Doctor's verification is read-only;
the demo pod need not stay running.

Factory Phase 2 remains FAIL until you review, sign, and push the factory changes.
Phase 5's full-template fingerprint intentionally becomes stale when shared
templates change. Its two-disposable-project checkpoint and confirmed cleanup
have been refreshed for these inputs. Future template changes require another
checkpoint; use `next-node` and `react-rust` for DB-only test skeletons.
See [scaffolding](scaffolding.md).
