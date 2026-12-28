#!/usr/bin/env bash
# Run the unit tests in src/pedal.rs on this PC (no board, no ARM target).
# The pedal constants are taken from src/config.rs, so the real values are
# tested. Needs only rustc.
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d)
trap 'rm -r "$T"' EXIT
{
    echo '#![allow(dead_code)]'
    echo 'mod config {'
    grep -E '^pub const (DEFAULT_)?PEDAL_[A-Z_]+: u16 = ' src/config.rs
    echo '}'
    echo "#[path = \"$PWD/src/pedal.rs\"] mod pedal;"
} > "$T/t.rs"
rustc --edition 2024 -O --test -o "$T/t" "$T/t.rs"
"$T/t"
