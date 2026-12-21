#!/usr/bin/env bash
set -o errexit

echo "[STARTUP] Collecting static files..."
python manage.py collectstatic --noinput

echo "[STARTUP] Applying database migrations..."
python manage.py migrate --noinput

echo "[STARTUP] Checking initial seed data..."
python ensure_seeded.py

echo "[STARTUP] Launching Gunicorn on 0.0.0.0:${PORT:-8000}..."
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout 120
