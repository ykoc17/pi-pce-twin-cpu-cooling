#!/usr/bin/env bash
# Run from any directory. Keep generated data out of the signed release.
set -eo pipefail
cd "$(dirname "$0")"
export PYTHONNOUSERSITE=1 PYTHONPATH=.:src MPLBACKEND=Agg
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export MPLCONFIGDIR="$PWD/.tmp/reproduce-mpl"
mkdir -p "$MPLCONFIGDIR"
py="${TWIN_VENV:-$PWD/.venv-linux}/bin/python"
if [[ ! -x "$py" ]]; then
    python3.12 -m venv "$(dirname "$(dirname "$py")")"
fi
if ! "$py" -c 'from importlib.metadata import version
import sys
assert sys.version_info[:2]==(3,12)
for line in open("requirements-linux-lock.txt"):
    if "==" in line:
        k,v=line.strip().split("==")
        assert version(k)==v' 2>/dev/null; then
    "$py" -m pip install -r requirements-linux-lock.txt
fi
if ! "$py" -c 'from importlib.metadata import version; assert version("thermal-twin")=="0.1.0"' 2>/dev/null; then
    "$py" -m pip install --no-deps .
fi
foam="${FOAM_BASHRC:-/usr/lib/openfoam/openfoam2512/etc/bashrc}"
if [[ "${1:-}" != replay && -f "$foam" ]]; then
    set +eo pipefail
    source "$foam"
    set -eo pipefail
fi
exec "$py" -u scripts/reproduce.py "$@"
