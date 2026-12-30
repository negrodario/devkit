# Phase 3 — local development images

## Build and verify

```sh
just build-images             # base → node → python → rust
just build node               # builds base first, then node
just check-images             # containers, versions, cache paths, compiler, ownership
devkit doctor                 # read-only metadata + saved runtime evidence
```

No registry login, push, host language installation, or global configuration
change is involved. The first Rust build compiles four tools and can take a
while. Compilation is limited to four jobs. Build layers are cached by Podman.
Do not prune unrelated images or containers to free space without reviewing them.

`images/versions.env` is the single list of build pins. The driver parses literal
`KEY=VALUE` entries and passes each as a separate build argument; it never sources
the file as shell. Runtime lines follow the plan (Node 24, Python 3.14, Rust
1.100.1, Bun 1.4.5, uv 0.13.10). Auxiliary tools are pinned to specific releases.
Debian packages and the Node/Python patch releases can advance within their
selected release lines; these builds are version-constrained, not bit-reproducible.

All image names start with `ghcr.io/negrodario/devkit-`. Each build adds:

| Image | Tags |
| --- | --- |
| base | `latest`, UTC `YYYYMMDD`, `trixie` |
| node | `latest`, UTC `YYYYMMDD`, `24` |
| python | `latest`, UTC `YYYYMMDD`, `3.14` |
| rust | `latest`, UTC `YYYYMMDD`, `1.100` |
| scaffold | `latest`, UTC `YYYYMMDD`, Copier version (e.g. `9.19.1`) |

Labels record the public source URL, runtime line, build date, and an input
fingerprint. The scaffold image, public GHCR publishing, and weekly rebuilds
are implemented in [Phase 9](scaffold.md); this document still describes the
Phase 3 local-only checkpoint below.

## Runtime layout

All images inherit `USER dev` (UID/GID 1000), `/workspace`, and `tini --`.
The base includes Git, curl, CA certificates, and a checksum-verified just binary.

| Image | Tools | Writable data / future named-volume paths |
| --- | --- | --- |
| node | Node, Corepack, pinned default pnpm, Bun/bunx | `/home/dev/.cache/corepack`, `/home/dev/.cache/pnpm` |
| python | uv/uvx, managed Python under `/opt/python` | `/home/dev/.cache/uv`, `/opt/venv` |
| rust | rustup minimal + clippy/rustfmt, `wasm32-unknown-unknown` target, bacon, cargo-watch, sccache, sqlx-cli, cargo-leptos, wasm-bindgen-cli, binaryen (`wasm-opt`) | `/home/dev/.cargo`, `/home/dev/.cache/sccache`, `/opt/target` |
| scaffold | Copier (pinned), the root `copier.yml` and `template/` baked in at `/opt/devkit` | `/home/dev/.cache/uv`; `/out` is the expected bind-mount target, not `/workspace` |

pnpm uses the project's `packageManager` field when present. Corepack and pnpm
cache directories are below `/home/dev/.cache`; pnpm's global configuration
selects the store (pnpm 12 no longer uses `npm_config_store_dir`). Python uses `UV_LINK_MODE=copy` and
`UV_PROJECT_ENVIRONMENT=/opt/venv`, never the host editor's `.venv`. Rust uses
`CARGO_TARGET_DIR=/opt/target` and `RUSTC_WRAPPER=sccache`. Its tools compile in a
separate stage; tool build caches are not copied into the final image. sccache
uses local disk caching only; sqlx-cli enables only PostgreSQL and rustls.
The Rust image keeps the C compiler/linker for project builds. wasm-bindgen-cli
is pinned to match the `wasm-bindgen` crate version in
`template/app/Cargo.toml.jinja`, since cargo-leptos requires them to match
exactly; binaryen provides `wasm-opt`, which cargo-leptos's release builds
shell out to for the Leptos client bundle.

Named volumes are attached by project Quadlets in later phases; the images
deliberately do not declare anonymous `VOLUME`s.

## Gate evidence and handover

Checkpoint verified on **2026-12-16**:

- [x] Four local images with `latest`, `20261216`, and runtime tags (12 tags).
- [x] Node 24.24.0, Corepack 0.37.0, pnpm 12.29.0, Bun 1.4.5.
- [x] Python 3.14.10, uv/uvx 0.13.10; writable venv and cache.
- [x] Rust/Cargo 1.100.1, clippy and rustfmt; bacon 3.27.0,
  cargo-watch 8.5.3, sccache 0.21.0, sqlx-cli 0.9.1.
- [x] Rust smoke program compiled through sccache and executed.
- [x] keep-id bind-mounted file UID/GID 1000:1000 matches the host.
- [x] All 30 regression tests and the redacted gitleaks directory scan pass.
- [x] Signed commit and push verified by doctor before starting Phase 4.

`just check-images` verifies all twelve tags, source/input labels, tool versions,
cache settings, a Python venv, and a Rust compilation through sccache. It also
creates a temporary bind-mounted file with `--userns=keep-id` and checks that
its numeric UID/GID match the invoking user. Only its own temporary directory
under `/tmp/opencode` is relabeled and removed.

Successful checks save a private receipt under
`${XDG_STATE_HOME:-~/.local/state}/devkit/images.json`, bound to the image IDs,
input fingerprint, and host UID/GID. Doctor only inspects images and reads this
receipt; it never starts containers or writes evidence. Rebuild and rerun checks
after changing image inputs. After retagging/replacing images, rerun checks.
Historical date tags remain; only the three tags for the current build are
required by the gate. The shared input fingerprint also covers `copier.yml`
and every file under `template/`, since the scaffold image bakes them in;
changing either invalidates all five images' recorded evidence, not only
scaffold's, by the same existing all-images fingerprint design.

The final signed commit/push is a **YOU** step. Review the changes, then run:

```sh
git add images/ bin/devkit bin/devkit-images justfile tests/test_images.py README.md docs/images.md
git diff --cached --stat
git commit -m "images: add base, node, python and rust development images"
git push origin main
devkit doctor
```

Phase 2 intentionally fails while factory changes are uncommitted or unpushed;
Phase 3's runtime check alone does not claim the signed/pushed gate is complete.
Do not proceed to Phase 4 until both pass.
