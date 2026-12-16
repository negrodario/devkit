# Host bootstrap with chezmoi — Phase 1

These are proposals for you to review and apply. The agent does not edit the
chezmoi source tree, apply dotfiles, authenticate, or commit/push on your behalf.
Repository scaffolding belongs to Phase 2.

## Current state

Checked against the live host on 2026-12-15:

- The chezmoi source tree is clean and synchronized with `origin/main`.
- `just`, `mise`, `copier`, and `pre-commit` are missing from PATH.
- nvm's Node is `26.13.0`; its Corepack is already `0.37.0`, and `pnpm
  --version` succeeds with `12.21.0`.
- GitHub authentication already includes `write:packages` and `workflow`.
  `write:packages` includes package read access; no refresh is currently needed.
- The managed `.zshrc` ends with the `DOCKER_HOST` block and has no mise activation.
- There is no global mise config yet.
- No Phase 0 snapshot exists at `/tmp/opencode/devkit-baseline`; these checks
  are not a substitute for a recorded Phase 0 gate.

### Step 1.2: do not remove apt Corepack on this host

`apt-cache depends nodejs` shows a hard dependency on `node-corepack`.
`apt-get --simulate remove node-corepack` proposes removing **17 packages**,
including `nodejs`, `libnode127`, `libnode-dev`, and `node-gyp`.

**Do not run `sudo apt remove node-corepack`, `autoremove`, or forced dependency
removal.** Retain the apt packages. The working nvm shims must resolve first;
apt entries later in `which -a` are expected under this exception. This differs
from the PDF's “no /usr/bin entries” checkpoint. You approved retaining both
apt packages and using nvm's shims first.

## Step 1.1: resolved stable pins

| Variable | Pin | Source |
| --- | --- | --- |
| `JUST_VERSION` | `1.59.0` | [GitHub release](https://github.com/casey/just/releases/tag/1.59.0) |
| `MISE_VERSION` | `v2026.12.9` | [GitHub release](https://github.com/jdx/mise/releases/tag/v2026.12.9) |
| `COPIER_VERSION` | `9.19.1` | [PyPI](https://pypi.org/project/copier/9.19.1/) |
| `PRECOMMIT_VERSION` | `4.7.0` | [PyPI](https://pypi.org/project/pre-commit/4.7.0/) |
| `COREPACK_VERSION` | `0.37.0` | [npm](https://www.npmjs.com/package/corepack/v/0.37.0) |

Resolved using `gh release view`, the PyPI JSON API, and `npm view corepack
version`. Release asset names below were checked against GitHub. These pins
apply to missing tools, following the existing `have`/skip convention; they do
not upgrade existing installations automatically.

## Step 1.3: extend the bootstrap script (YOU)

Edit the source script directly:

```sh
"${EDITOR:-vi}" "$(chezmoi source-path)/.chezmoiscripts/run_once_before_10-install-tools.sh"
```

This is a source-only script, not a managed destination file; do not pass its
source path to `chezmoi edit`. Continue using `chezmoi edit ~/.zshrc` for the
managed shell configuration.

Add these alongside the existing version variables:

```bash
JUST_VERSION=1.59.0
MISE_VERSION=v2026.12.9
COPIER_VERSION=9.19.1
PRECOMMIT_VERSION=4.7.0
COREPACK_VERSION=0.37.0
```

Insert the following before `log "bootstrap complete"`. The existing script
already creates `$BIN`, checks for x86_64, defines `have`, `log`, and `skip`,
installs uv, and activates `nvm use --silent "$NODE_VERSION"`.

The binaries come directly from versioned release URLs rather than unpinned
installer scripts. Neither installation edits shell profiles.

```bash
# --------------------------------------------------------------------------
# just -- pinned x86_64 release binary
# --------------------------------------------------------------------------
if have just; then
    skip "just $(just --version | awk '{print $2}')"
else
    log "just $JUST_VERSION -> $BIN"
    (
        tmp="$(mktemp -d)"
        trap 'rm -rf -- "$tmp"' EXIT
        curl --proto '=https' --tlsv1.2 -fsSL \
            "https://github.com/casey/just/releases/download/${JUST_VERSION}/just-${JUST_VERSION}-x86_64-unknown-linux-musl.tar.gz" \
            -o "$tmp/just.tar.gz"
        tar -C "$tmp" -xzf "$tmp/just.tar.gz" just
        install -m 0755 "$tmp/just" "$BIN/just"
    )
fi

# --------------------------------------------------------------------------
# mise -- pinned binary only; activation follows nvm in managed .zshrc
# --------------------------------------------------------------------------
if have mise; then
    skip "mise $(mise --version | awk '{print $1}')"
else
    log "mise $MISE_VERSION -> $BIN"
    (
        tmp="$(mktemp -d)"
        trap 'rm -rf -- "$tmp"' EXIT
        curl --proto '=https' --tlsv1.2 -fsSL \
            "https://github.com/jdx/mise/releases/download/${MISE_VERSION}/mise-${MISE_VERSION}-linux-x64" \
            -o "$tmp/mise"
        install -m 0755 "$tmp/mise" "$BIN/mise"
    )
fi

# --------------------------------------------------------------------------
# copier + pre-commit -- pinned, isolated uv tools
# --------------------------------------------------------------------------
for spec in "copier==$COPIER_VERSION" "pre-commit==$PRECOMMIT_VERSION"; do
    name="${spec%%==*}"
    if uv tool list 2>/dev/null | grep -q "^$name "; then
        skip "$name"
    else
        log "$spec via uv tool"
        uv tool install "$spec"
    fi
done

# --------------------------------------------------------------------------
# corepack -- Node >= 25 no longer bundles it; never use apt's executable
# --------------------------------------------------------------------------
nvm use --silent "$NODE_VERSION"
nvm_node_bin="$(dirname "$(nvm which "$NODE_VERSION")")"
if [[ -x "$nvm_node_bin/corepack" ]]; then
    skip "corepack (nvm node $NODE_VERSION)"
else
    log "corepack $COREPACK_VERSION into nvm node $NODE_VERSION"
    "$nvm_node_bin/npm" install -g "corepack@${COREPACK_VERSION}"
fi
"$nvm_node_bin/corepack" enable --install-directory "$nvm_node_bin"
```

Keep apt's Node/Corepack packages and the unrelated devcontainer tooling
unchanged. Do not run this entire bootstrap script merely to syntax-check it:

```sh
bash -n "$(chezmoi source-path)/.chezmoiscripts/run_once_before_10-install-tools.sh"
```

## Step 1.4: create the global mise config (YOU)

Create `~/.config/mise/config.toml` with:

```toml
[settings]
# nvm remains the global Node; mise acts on per-directory tool declarations.
idiomatic_version_file_enable_tools = []
node.corepack = true
python.uv_venv_auto = true
trusted_config_paths = ["~/Coding/dev"]

# Deliberately no [tools] section.
```

Then track it:

```sh
chezmoi add ~/.config/mise/config.toml
```

The trusted path approves mise configs throughout the factory tree, including
projects. Review configs before putting untrusted code there. For narrower
trust, omit `trusted_config_paths` and explicitly run `mise trust` per project.
`python.uv_venv_auto` concerns Python virtual environments, not toolchain pins;
project `mise.toml` files select the Python version.

## Steps 1.5–1.6: activate and apply (YOU)

Run `chezmoi edit ~/.zshrc` and append this after the nvm, Bun, and `DOCKER_HOST`
blocks:

```zsh
# Per-project toolchains; nvm stays the default outside mise projects.
if command -v mise >/dev/null 2>&1; then
    eval "$(mise activate zsh)"
fi
```

Review locally, then apply; KeePassXC and possibly sudo may prompt. Do not paste
secret-bearing diffs into a chat.

```sh
chezmoi diff
chezmoi apply
exec zsh
```

The changed content causes the `run_once_before_` script to run again. Existing
tools are skipped. Do not disable signing, secret rendering, or security hooks.

## Step 1.7: GitHub scopes (already satisfied)

No browser authorization is needed with the scopes observed above. If the
checkpoint later shows missing scopes, run this yourself:

```sh
gh auth refresh -h github.com -s write:packages,read:packages,workflow
```

Do not request `delete_repo` or print/export the token.

## Step 1.8: review, sign, and push dotfiles (YOU)

```sh
chezmoi cd
git status --short
git diff
```

Stage only the intended bootstrap, zshrc, and mise config source files after
reviewing them; avoid `git add -A` if unrelated work exists. Then:

```sh
git diff --cached --stat
git commit -m "bootstrap: add just, mise, copier, pre-commit, corepack; mise after nvm"
git push
exit
```

The existing signing configuration and global gitleaks hook remain enabled.
Handle passphrases in your own terminal.

## Checkpoint 1 (new interactive terminal)

```sh
just --version
mise --version
copier --version
pre-commit --version
which -a corepack pnpm
cd ~
command -v node corepack pnpm
node -v
pnpm -v
mise doctor
```

Expected: four tools available; Node `v26.13.0`; Corepack/pnpm resolve first
inside nvm's Node directory; pnpm succeeds; mise is activated without errors.
Later `/usr/bin` or `/bin` entries are permitted by the apt-retention exception.

For the directory-switch test, use a fresh scratch directory so an existing
config is never overwritten:

```sh
mkdir -p /tmp/opencode
misetest="$(mktemp -d /tmp/opencode/misetest.XXXXXX)"
cd "$misetest"
mise use node@24 python@3.14
# If asked, review and approve only this scratch config.
mise trust
```

Wait for the next prompt before checking; activation is prompt-driven:

```sh
node -v
python -V
mise current
```

Expected: Node `v24.x`, Python `3.14.x`. Then:

```sh
cd ~
```

At the next prompt:

```sh
node -v
gh auth status
git -C ~/.local/share/chezmoi status --short --branch
git -C ~/.local/share/chezmoi log --show-signature -1
```

Expected: Node `v26.13.0`; `write:packages` and `workflow`; clean dotfiles tree
synchronized with its upstream; a good signature on the bootstrap commit.
Scratch tool downloads may require network access. Leave cleanup for review.

## Phase 1 gate

- [x] Four host tools are on PATH (verified after application).
- [x] pnpm works with nvm Node 26 (checked before changes).
- [x] mise switches Node 24 ↔ 26 by directory in an interactive shell (user verified Python 3.14 and Node 24 in the scratch directory, then Node 26.13.0 at home).
- [x] GitHub has `write:packages` and `workflow` (checked before changes).
- [x] Signed chezmoi bootstrap commit pushed (`52972b3`; good SSH signature, clean tree, HEAD matches upstream).
- [x] `docs/chezmoi.md` drafted; commit it in Phase 2.
- [x] User approves retaining apt Corepack and the adjusted PATH checkpoint.

After application, a fresh interactive zsh invocation verified all four pinned
tools, nvm-first Node/Corepack/pnpm resolution, and `mise doctor` reporting
`activated: yes` and no problems. GitHub scopes remain satisfied.

The user also confirmed Node 24 and Python 3.14 in the scratch directory, with
Node 26.13.0 restored after returning home.

Phase 1 **passed on 2026-12-15**, with the approved apt-retention exception.
The signed dotfiles commit is `52972b3`; the source tree is clean and HEAD
matches its upstream. This document remains uncommitted until Phase 2.
