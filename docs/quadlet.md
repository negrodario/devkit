# Phase 4 — Quadlet and PostgreSQL checkpoint

## Decision

**2026-12-16: keep pod-level `UserNS=keep-id`; no fallback is required.**
Rootless Podman 5.7 runs the official PostgreSQL 18 image successfully in this
pod with its default container user. With keep-id, the effective process
UID/GID is 1000:1000. The named volume is writable, and data survives a pod
restart. Do not put `UserNS=` on individual containers in a pod.

The PostgreSQL entrypoint emits a non-fatal chmod warning for `/run/postgresql`
under this mapping. Initialization, health, SQL, and persistence checks pass.
If future image changes cause real permission failures, try the runbook's
`User=postgres`, then explicit keep-id UID/GID mapping, before considering the
per-project-network fallback. Retest the complete checkpoint after any change.

## Reference units

`quadlet/examples/pgtest/` contains four literal reference units:

- `dk-pgtest.pod`: `127.0.0.1:55432:5432`, keep-id on the pod.
- `dk-pgtest-pgdata.volume`: named volume `dk-pgtest-pgdata`.
- `dk-pgtest-db.container`: official PostgreSQL 18; `Notify=healthy`,
  `pg_isready`, and a 120-second startup timeout.
- `dk-pgtest-shell.container`: local devkit-python image, source bind mount
  with `:Z`, and `Requires=`/`After=` the healthy DB service.

The examples expect the factory checkout at `~/Coding/dev`. They become
parameterized project units in Phase 5. No `[Install]` sections are present:
development pods must be started explicitly, not at login.

PostgreSQL 18 stores data in `/var/lib/postgresql/18/docker`; mount the parent
`/var/lib/postgresql`, not the old `/var/lib/postgresql/data` path.

Quadlet defaults `StartWithPod=true` for pod containers. Starting the pod queues
the DB, but does not itself wait for its health notification. An explicit
`systemctl --user start dk-pgtest-db.service` waits for `Notify=healthy`.
After restarting the pod, wait for the DB the same way before querying it.
The development shell's dependencies provide that ordering automatically.

## Repeat the full checkpoint

```sh
podman pull docker.io/library/postgres:18
just check-pgtest
devkit doctor
```

The check requires the local devkit-python image from Phase 3, a free port
55432, and network access for the pinned psycopg binary package used by the
development-container probe. `pgtest` is a public throwaway DB password, not a
personal credential; the port binds only to IPv4 loopback.

`just check-pgtest` refuses to adopt any pre-existing test-named pods, containers,
volumes, units, or ownership-test file. It installs only these example units to
`${XDG_CONFIG_HOME:-~/.config}/containers/systemd/dk-pgtest/`, validates them with
the generator, and checks:

1. Pod and DB active through user systemd; health check passes; PostgreSQL 18.
2. Two containers (infra + DB), then three after adding the development shell.
3. Table row `42` survives a full pod restart.
4. Host-network psql reaches the loopback-published port and returns `1`.
5. The development shell writes a source file with the host's UID/GID and
   connects to PostgreSQL at `localhost:5432` through psycopg.
6. Teardown stops the test services, including the volume's oneshot service;
   removes only installed, unmodified test units and the test volume; reloads
   systemd; and verifies that no test resources remain.

Cleanup also runs on a failed check. Unexpectedly modified installed units are
preserved for manual review. No unrelated containers, images, units, or volumes
are pruned. Do not run other operations against `dk-pgtest` while testing it.

Successful evidence is stored privately at
`${XDG_STATE_HOME:-~/.local/state}/devkit/pgtest.json`, bound to the fixture/script
fingerprint and host UID/GID. Doctor reads it and checks test-resource absence;
it never starts services or containers or removes anything. A missing/stale
receipt requires rerunning `just check-pgtest`.

The optional logout/reboot exercise is a **YOU** step and is not included in
this gate. It has not been performed. With no `[Install]` section, pods do not
start automatically on login.

## Checkpoint record

- [x] PostgreSQL 18.7 healthy under systemd with pod-level keep-id.
- [x] Row `42` survives restart; host published-port query returns `1`.
- [x] Dev container localhost query returns `1`; file UID/GID is 1000:1000.
- [x] Teardown leaves no test pod, containers, volume, installed units, or test file.
- [x] keep-id decision recorded here and in the source plan.
- [ ] Optional logout/reboot test (not required).

After reviewing the changes, create the signed commit and push yourself:

```sh
git add README.md bin/devkit bin/devkit-pgtest justfile quadlet/ tests/test_pgtest.py docs/quadlet.md docs/images.md
git diff --cached --stat
git commit -S -m "quadlet: verify PostgreSQL pod lifecycle and keep-id"
git push origin main
devkit doctor
```
