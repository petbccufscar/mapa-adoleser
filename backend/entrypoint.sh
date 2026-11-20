#!/bin/sh
set -e

echo "Applying database migrations..."
python manage.py migrate --noinput

echo "Creating superuser..."
DJANGO_SUPERUSER_PASSWORD="${DJANGO_SUPERUSER_PASSWORD:-admin}" \
  python manage.py createsuperuser --noinput --username admin --email admin@admin.com || echo "Superuser already exists"

echo "Seeding database..."
python manage.py seed_db

echo "Starting server..."
exec python manage.py runserver 0.0.0.0:8000
