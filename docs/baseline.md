# Approved baseline replacement

Decision: approved-post-bootstrap-baseline

The user explicitly approved this replacement on 2026-12-15, after Phases 1
and 2. The original Phase 0 pre-change snapshot was not captured and cannot
be reconstructed. In particular, this replacement does **not** prove that the
original broken pnpm state was reproduced or preserve a pre-bootstrap shell
configuration.

## Revised Phase 0 gate

1. Capture a dated **post-bootstrap** inventory and current shell configuration.
2. Record current apt Node/Corepack versions, rootless Podman configuration,
   linger, GitHub account/scopes, and factory/dotfiles commit identifiers.
3. Store the snapshot privately in persistent local state:
   `${XDG_STATE_HOME:-~/.local/state}/devkit/baseline/`.
4. Verify the snapshot manifest and SHA-256 hashes, plus current linger.
5. Report PASS explicitly as an **approved post-bootstrap replacement**, never
   as an original pre-change baseline.

Run `devkit baseline` once to capture it. Capture refuses to overwrite an
existing baseline. `devkit doctor` only reads/verifies it and never creates it.
An incomplete or modified baseline fails verification.

Files are private (directory mode 0700, file mode 0600). GitHub diagnostics
contain only the account name and scope names, not credentials, response bodies,
or raw authentication output. The current `.zshrc` is stored only in local
state; do not commit or upload snapshot files.

The snapshot is a record, not an uninstaller or full machine backup. Future
tool updates do not change it. If the host is rebuilt, preserve the old
snapshot separately and explicitly review a new baseline; never relabel a new
capture as pre-change evidence.

## Verification before Phase 3

On approval, all 10 skeleton tests passed, Phases 1 and 2 passed, user linger
was enabled, and Podman reported rootless operation with overlay and crun.
No apt packages were removed. Apt's Node/Corepack retention remains the
separately approved Phase 1 exception.
