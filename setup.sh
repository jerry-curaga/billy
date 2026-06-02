#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "=== Billy Setup ==="
echo

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
    echo "Created .venv"
else
    echo "Virtual environment already exists (.venv)"
fi

# Activate and install dependencies
echo "Installing dependencies..."
.venv/bin/pip install --upgrade pip --quiet
.venv/bin/pip install -r requirements.txt --quiet
echo "Dependencies installed."

# Check for .env file
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo
        echo "Created .env from .env.example — edit it to add your API keys:"
        echo "  ANTHROPIC_API_KEY"
        echo "  THE_ODDS_API_KEY"
    else
        echo
        echo "Warning: No .env file found. Create one with your API keys."
    fi
else
    echo ".env file found."
fi

echo
echo "Setup complete. Run ./start.sh to launch Billy."
