#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

echo "==> Syncing frontend to ${SSH_TARGET}:${APP_DIR}/frontend"
sync_to "${REPO_ROOT}/frontend/" "${APP_DIR}/frontend/" \
  --exclude 'node_modules/' \
  --exclude 'dist/' \
  --exclude '.vercel/' \
  --exclude '.env' \
  --exclude '.env.local' \
  --exclude '.env.production'

sync_to "${SCRIPT_DIR}/nginx/storymon.conf" "/tmp/storymon.conf"

echo "==> Building frontend"
remote "set -e
  cd '${APP_DIR}/frontend'
  if [ -f package-lock.json ]; then npm ci --silent; else npm install --silent; fi
  VITE_API_URL='${VITE_API_URL}' npm run build --silent
  install -d '${WEB_DIR}'
  find '${WEB_DIR}' -mindepth 1 -maxdepth 1 -exec rm -rf {} +
  cp -a dist/. '${WEB_DIR}/'
  chown -R www-data:www-data '${WEB_DIR}'
"

echo "==> Configuring nginx for ${DOMAIN}"
remote "set -e
  if [ '${FORCE_NGINX:-0}' = '1' ] || [ ! -f /etc/nginx/sites-available/storymon ]; then
    install -m 644 /tmp/storymon.conf /etc/nginx/sites-available/storymon
  fi
  ln -sfn /etc/nginx/sites-available/storymon /etc/nginx/sites-enabled/storymon
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl enable nginx
  systemctl reload nginx
"

echo "==> Frontend deployed to http://${SERVER_HOST}/"
