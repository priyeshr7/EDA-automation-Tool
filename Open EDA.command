#!/bin/zsh
set -eu
cd -- "${0:A:h}"
if [[ ! -x .venv/bin/eda-local ]]; then
    print "Install EDA Local first using the README setup steps."
    exit 1
fi
choice=$(osascript -e 'button returned of (display dialog "How would you like to explore your data?" buttons {"Cancel", "Scan large file", "Open workspace"} default button "Open workspace")') || exit 0
if [[ "$choice" == "Scan large file" ]]; then
    source_file=$(osascript -e 'POSIX path of (choose file with prompt "Select a CSV or Parquet file")') || exit 0
    exec .venv/bin/eda-local "$source_file"
fi
exec .venv/bin/eda-local
