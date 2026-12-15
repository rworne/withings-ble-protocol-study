#!/bin/sh
set -eu
SIM_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export OPENSSL_CONF="$SIM_DIR/openssl-bs2.cnf"
exec "$SIM_DIR/.venv/bin/python" "$SIM_DIR/simulator.py" "$@"
