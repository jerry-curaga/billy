#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Check for virtual environment
if [ ! -d ".venv" ]; then
    echo "No virtual environment found. Run ./setup.sh first."
    exit 1
fi

exec .venv/bin/python main.py "$@"
