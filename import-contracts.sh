#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

usage() {
    echo "Usage: ./import-contracts.sh <spotrac-csv-file>"
    echo
    echo "Import a fresh Spotrac contract export into Billy's data directory."
    echo "The previous file is backed up with a timestamp."
    echo
    echo "Example:"
    echo "  ./import-contracts.sh ~/Downloads/spotrac_nba_contracts.csv"
    exit 1
}

if [ $# -eq 0 ]; then
    usage
fi

SRC="$1"

if [ ! -f "$SRC" ]; then
    echo "Error: File not found: $SRC"
    exit 1
fi

mkdir -p data

# Back up existing file if present
if [ -f data/nba_contracts.csv ]; then
    BACKUP="data/nba_contracts_$(date +%Y%m%d_%H%M%S).csv.bak"
    mv data/nba_contracts.csv "$BACKUP"
    echo "Backed up previous data to $BACKUP"
fi

cp "$SRC" data/nba_contracts.csv
echo "Imported $(wc -l < data/nba_contracts.csv | tr -d ' ') rows from $SRC"
echo "Contract data updated."
