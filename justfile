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

# Local image builds arrive in Phase 3.
build-images:
    @echo "Not implemented: image builds arrive in Phase 3." >&2
    @exit 2

# GHCR publishing arrives in Phase 9.
push-images:
    @echo "Not implemented: image publishing arrives in Phase 9." >&2
    @exit 2

# Template rendering arrives in Phase 5; the full matrix arrives in Phase 9.
test-templates:
    @echo "Not implemented: template rendering arrives in Phase 5." >&2
    @exit 2
