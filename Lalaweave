#!/bin/bash
set -eu
root="$(dirname "$(realpath "$0")")"
export PYTHONPATH="$root"
export LALAWEAVE_HOME="${LALAWEAVE_HOME:-$root/donnees}"
exec python -BP -m lalaweave "$@"
