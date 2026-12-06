#!/bin/sh
set -eu

cd "$(dirname "$0")/.."

CURRENT="$(.venv/bin/alembic current 2>/dev/null || true)"
if [ -z "$CURRENT" ]; then
  HAS_TABLES="$(
    .venv/bin/python -c "from sqlalchemy import inspect; from app.db.session import engine; print('yes' if inspect(engine).has_table('users') else 'no')"
  )"
  if [ "$HAS_TABLES" = "yes" ]; then
    echo "Existing database found; stamping baseline revision."
    .venv/bin/alembic stamp 0001_baseline
  fi
fi

.venv/bin/alembic upgrade head
