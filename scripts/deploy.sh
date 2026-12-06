#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"${SCRIPT_DIR}/deploy-backend.sh"
"${SCRIPT_DIR}/deploy-frontend.sh"

echo
echo "Deployed StoryMon"
echo "  App: http://${SERVER_HOST:-200.97.178.9}/"
echo "  API: http://${SERVER_HOST:-200.97.178.9}/api/v1/health"
