#!/usr/bin/env bash
# Create the Python environment. This step does not install a system service.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -c 'import sys; sys.exit("Python 3.10+ is required.") if sys.version_info < (3,10) else None'
if [[ ! -x venv/bin/python ]]; then python3 -m venv venv; fi
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -m pip check
mkdir -p data
chmod 700 data
venv/bin/python -m unittest discover -s tests -v
echo "Ready. Run bash scripts/run.sh or bash scripts/install-service.sh"
