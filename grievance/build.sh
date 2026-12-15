#!/usr/bin/env bash
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

if [ -z "${SECRET_KEY:-}" ]; then
    SECRET_KEY="build-only-ephemeral-collectstatic-key" python manage.py collectstatic --noinput
else
    python manage.py collectstatic --noinput
fi
