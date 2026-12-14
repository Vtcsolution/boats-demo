#!/usr/bin/env bash
# Update the demo on the server:  bash /var/www/boats-demo/deploy/update.sh
# Tests run first; if they fail, the running demo is left as it was.
set -euo pipefail
cd /var/www/boats-demo
git pull --ff-only
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m pytest -q -p no:cacheprovider
systemctl restart boats-demo
sleep 3
curl -fsS http://127.0.0.1:8450/health && echo " - running"
