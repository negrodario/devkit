set shell := ["bash", "-euo", "pipefail", "-c"]

default:
    @just --list

# Check implemented phase gates without installing or changing anything.
doctor:
    @./bin/devkit doctor

# Run the skeleton's standard-library tests.
test:
    python3 -m unittest discover -s tests -v

# Format the justfile; later phases add language-specific formatters.
fmt:
    just --fmt --unstable

# Verify shell syntax, formatting, whitespace, and CLI behavior.
check:
    bash -n bin/devkit
    just --fmt --check --unstable
    git diff --check
    python3 -m unittest discover -s tests -v

# Build all five local images with latest, date, and runtime tags.
build-images:
    python3 bin/devkit-images build all

# Build one image (base is built first for language/scaffold images).
build name:
    python3 bin/devkit-images build {{ quote(name) }}

# Run the Phase 3/9 runtime and keep-id checks and save local evidence.
check-images:
    python3 bin/devkit-images check

# Test the disposable Phase 4 pod and remove only its test resources.
check-pgtest:
    python3 bin/devkit-pgtest check

# Push the five current images/tags to GHCR; requires `podman login ghcr.io` first.
# CI (.github/workflows/images.yml) does this automatically on pushes to main
# and on the weekly schedule; this is a manual fallback.
push-images:
    python3 bin/devkit-images push

# Render all seven question variants and validate shared files and Quadlets.
test-templates:
    python3 bin/devkit-skeletons render

# Check two fresh disposable skeletons; hands over their removal afterward.
check-skeletons first second:
    python3 bin/devkit-skeletons check {{ quote(first) }} {{ quote(second) }}

# Live React/Django gate; confirm manual checks only after doing them.
check-django name *flags:
    python3 bin/devkit-django check {{ quote(name) }} {{ flags }}

# Exercise node/bun x drizzle/prisma without signing or creating repositories.
check-next first second third fourth:
    python3 bin/devkit-next matrix {{ quote(first) }} {{ quote(second) }} {{ quote(third) }} {{ quote(fourth) }}

# Confirm browser HMR and the default demo's signed/private green CI before cleanup.
complete-next name *flags:
    python3 bin/devkit-next complete {{ quote(name) }} {{ flags }}

# Exercise Axum/Actix, including measured bacon reload and SQLx offline metadata.
check-rust first second:
    python3 bin/devkit-rust matrix {{ quote(first) }} {{ quote(second) }}

# Record actual user browser/editor confirmation and verify signed/private Axum CI.
complete-rust name *flags:
    python3 bin/devkit-rust complete {{ quote(name) }} {{ flags }}

# Retest unchanged Next runtimes while preserving original Phase 7 user evidence.
refresh-next first second third fourth:
    python3 bin/devkit-next-regression refresh {{ quote(first) }} {{ quote(second) }} {{ quote(third) }} {{ quote(fourth) }}

# Dependency-free smoke render of all three stacks through the scaffold image.
render-scaffold:
    python3 bin/devkit-scaffold render

# Live Phase 9 checkpoint: scaffold render, public GHCR images, green push CI.
check-scaffold:
    python3 bin/devkit-scaffold check

# Live Phase 11 checkpoint: reboot re-check, three timed cold scaffolds, update drill.
check-acceptance:
    python3 bin/devkit-acceptance check

# Exercise Leptos Axum/Actix, including measured cargo-leptos reload and SSR hydration.
check-leptos first second:
    python3 bin/devkit-leptos matrix {{ quote(first) }} {{ quote(second) }}

# Record actual user browser/editor confirmation and verify signed/private Axum CI.
complete-leptos name *flags:
    python3 bin/devkit-leptos complete {{ quote(name) }} {{ flags }}
