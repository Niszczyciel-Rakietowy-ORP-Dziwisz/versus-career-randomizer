#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
VENV_DIR="$PROJECT_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"
PYTHON_BIN="${PYTHON:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    printf 'Python executable not found: %s\n' "$PYTHON_BIN" >&2
    exit 1
fi

if [[ -d "$VENV_DIR" && ! -x "$VENV_PYTHON" ]]; then
    printf 'The existing virtual environment is incomplete: %s\n' "$VENV_DIR" >&2
    printf 'Move or remove that .venv directory, then run this setup again.\n' >&2
    exit 1
fi

if [[ ! -d "$VENV_DIR" ]]; then
    "$PYTHON_BIN" -m venv "$VENV_DIR"
elif ! grep -Fq "export VIRTUAL_ENV=$VENV_DIR" "$VENV_DIR/bin/activate"; then
    printf 'The existing .venv was created at a different path and cannot be reused.\n' >&2
    printf 'Move or remove %s, then run this setup again.\n' "$VENV_DIR" >&2
    exit 1
fi

"$VENV_PYTHON" -m pip install -r "$PROJECT_DIR/requirements.txt"
printf 'Setup complete. Activate with: source "%s/bin/activate"\n' "$VENV_DIR"
