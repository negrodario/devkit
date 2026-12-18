#!/usr/bin/env bash
# Zero-host-deps scaffold entrypoint: render a baked-in devkit template into
# the bind-mounted /out directory. Safe mode only (Copier defaults, no tasks).
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: devkit-scaffold new <stack> <name> [--port-base N]
                        [--backend axum|actix] [--runtime node|bun] [--orm drizzle|prisma]

  stack: react-django | next-node | react-rust

Run with the current directory bind-mounted at /out. --userns=keep-id keeps
the rendered files owned by your host user under rootless Podman:

  podman run --rm --userns=keep-id -v "$PWD:/out:Z" \
      ghcr.io/negrodario/devkit-scaffold new react-django myapp

This image route does not allocate free host ports, create .env, run
mise/direnv, initialize git, install a pre-commit hook, or create a GitHub
repository; it only renders files. --port-base must be a free multiple of ten
between 20000 and 60990 (default 20000); review host listeners yourself
before starting the rendered project. Finish the remaining setup from a host
checkout, following docs/scaffold.md and docs/scaffolding.md.
EOF
}

if [[ $# -eq 0 ]]; then
    usage >&2
    exit 2
fi
if [[ "$1" == "-h" || "$1" == "--help" ]]; then
    usage
    exit 0
fi
if [[ "$1" != "new" ]]; then
    echo "Unknown command: $1" >&2
    usage >&2
    exit 2
fi
shift
if [[ $# -lt 2 ]]; then
    echo "Usage: devkit-scaffold new <stack> <name> [options]" >&2
    exit 2
fi
stack="$1"
name="$2"
shift 2

case "$stack" in
    react-django | next-node | react-rust) ;;
    *)
        echo "Unknown stack: $stack (expected react-django, next-node or react-rust)" >&2
        exit 2
        ;;
esac
if ! [[ "$name" =~ ^[a-z][a-z0-9-]{1,30}$ ]]; then
    echo "Name must be 2-31 lowercase letters, digits or dashes, starting with a letter" >&2
    exit 2
fi

port_base=20000
extra=()
while (($#)); do
    case "$1" in
        --port-base)
            port_base="$2"
            shift 2
            ;;
        --backend)
            extra+=(-d "backend_framework=$2")
            shift 2
            ;;
        --runtime)
            extra+=(-d "js_runtime=$2")
            shift 2
            ;;
        --orm)
            extra+=(-d "orm=$2")
            shift 2
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 2
            ;;
    esac
done
if ! [[ "$port_base" =~ ^[0-9]+$ ]] || ((port_base < 20000 || port_base > 60990 || port_base % 10 != 0)); then
    echo "--port-base must be a multiple of ten between 20000 and 60990" >&2
    exit 2
fi

destination="/out/$name"
if [[ -e "$destination" ]]; then
    echo "Refusing to overwrite existing $destination" >&2
    exit 1
fi

copier copy --defaults --skip-tasks \
    -d "stack=$stack" -d "project_name=$name" -d "port_base=$port_base" \
    "${extra[@]}" /opt/devkit "$destination"

cat <<EOF

Rendered $destination ($stack); reserved ports ${port_base}-$((port_base + 9)).
No .env, mise install, direnv allow, git init, hook, or GitHub repository was
created. From a host checkout of the output directory:
  cp .env.example .env   # then set a real secret
  mise install && direnv allow && git init -b main && just up
EOF
