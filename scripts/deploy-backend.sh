#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

echo "==> Syncing backend + infra to ${SSH_TARGET}:${APP_DIR}"
sync_to "${REPO_ROOT}/backend/" "${APP_DIR}/backend/" \
  --exclude '.venv/' \
  --exclude '__pycache__/' \
  --exclude '*.egg-info/' \
  --exclude '.pytest_cache/' \
  --exclude '.ruff_cache/' \
  --exclude '.env'

sync_to "${REPO_ROOT}/infra/" "${APP_DIR}/infra/" --exclude '.env'
sync_to "${SCRIPT_DIR}/systemd/storymon-api.service" "/tmp/storymon-api.service"

echo "==> Installing service, dependencies, and restarting API"
remote "set -e
  install -m 644 /tmp/storymon-api.service /etc/systemd/system/storymon-api.service
  chown -R storymon:storymon '${APP_DIR}'
  install -d -o storymon -g storymon -m 750 /var/lib/storymon/photos
  cd '${APP_DIR}/backend'
  su -s /bin/bash storymon -c 'test -x .venv/bin/python || python3 -m venv .venv'
  su -s /bin/bash storymon -c '.venv/bin/pip install -q -e .'
  if grep -q '^POSTGRES_PASSWORD=' '${APP_DIR}/infra/.env' 2>/dev/null; then
    cd '${APP_DIR}/infra' && docker compose up -d
  fi
  su -s /bin/bash storymon -c ${APP_DIR}/backend/scripts/migrate.sh
  systemctl daemon-reload
  systemctl enable --now storymon-api
  systemctl restart storymon-api
  for i in \$(seq 1 20); do
    if curl -fsS http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then
      echo 'API healthy'; exit 0
    fi
    sleep 1
  done
  echo 'API failed health check' >&2
  systemctl status storymon-api --no-pager -l | tail -20 >&2
  exit 1
"

echo "==> Backend deployed"
