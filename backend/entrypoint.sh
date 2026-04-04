#!/bin/sh
set -e

echo "Running migrations..."
python manage.py makemigrations core invoices --noinput
python manage.py migrate --noinput

echo "Starting process: $@"
exec "$@"
