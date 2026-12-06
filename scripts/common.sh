#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

SERVER_USER="${SERVER_USER:-root}"
SERVER_HOST="${SERVER_HOST:-200.97.178.9}"
APP_DIR="${APP_DIR:-/opt/storymon}"
WEB_DIR="${WEB_DIR:-/var/www/storymon}"
DOMAIN="${DOMAIN:-storymon.tech}"
VITE_API_URL="${VITE_API_URL:-/api/v1}"

SSH_OPTS=(-o StrictHostKeyChecking=accept-new)
SSH_TARGET="${SERVER_USER}@${SERVER_HOST}"
RSYNC_SSH="ssh ${SSH_OPTS[*]}"

remote() {
  ssh "${SSH_OPTS[@]}" "${SSH_TARGET}" "$@"
}

sync_to() {
  local src="$1"
  local dst="$2"
  shift 2
  rsync -az -e "${RSYNC_SSH}" "$@" "${src}" "${SSH_TARGET}:${dst}"
}
