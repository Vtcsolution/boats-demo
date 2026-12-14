#!/usr/bin/env bash
# First install on the server, run once as root:  bash /var/www/boats-demo/deploy/setup.sh
# It makes the database, the .env file (with a new demo password), the service and the nginx site. It can be run again safely.
set -euo pipefail
APP=/var/www/boats-demo
PORT=8450
cd "$APP"

if ! systemctl is-active --quiet boats-demo && ss -ltn | grep -q ":$PORT "; then
  echo "Port $PORT is already used by something else. Stop here and tell Claude."; exit 1
fi

python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

if [ ! -f .env ]; then
  PASS=$(python3 -c "import secrets; print(secrets.token_hex(24))")
  sudo -u postgres psql -v ON_ERROR_STOP=1 -q -c "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'boats_demo') THEN CREATE ROLE boats_demo LOGIN; END IF; END \$\$;"
  sudo -u postgres psql -v ON_ERROR_STOP=1 -q -c "ALTER ROLE boats_demo WITH PASSWORD '$PASS';"
  sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname = 'boats_demo'" | grep -q 1 || sudo -u postgres createdb -O boats_demo boats_demo
  cp .env.example .env
  sed -i "s|^DATABASE_URL=.*|DATABASE_URL=postgresql://boats_demo:$PASS@127.0.0.1:5432/boats_demo|" .env
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")|" .env
  sed -i "s|^DEMO_PASSWORD=.*|DEMO_PASSWORD=Boats-$(python3 -c "import secrets; print(secrets.randbelow(900000) + 100000)")|" .env
  echo "Made .env with a new database password and a new demo login."
fi
chown www-data:www-data .env && chmod 600 .env

.venv/bin/python -m pytest -q -p no:cacheprovider

cp deploy/boats-demo.service /etc/systemd/system/boats-demo.service
systemctl daemon-reload
systemctl enable -q boats-demo
systemctl restart boats-demo

cp deploy/nginx.conf /etc/nginx/sites-available/boats-demo.conf
ln -sf /etc/nginx/sites-available/boats-demo.conf /etc/nginx/sites-enabled/boats-demo.conf
nginx -t && systemctl reload nginx

sleep 3
curl -fsS "http://127.0.0.1:$PORT/health" && echo " - running"
echo "Demo login (keep it private, send it only to the client):"
echo "  Email:    $(grep '^DEMO_EMAIL=' .env | cut -d= -f2)"
echo "  Password: $(grep '^DEMO_PASSWORD=' .env | cut -d= -f2)"
