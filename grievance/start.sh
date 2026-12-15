#!/usr/bin/env bash
set -o errexit

python manage.py migrate --noinput

if [ "${SEED_DEMO:-False}" = "True" ]; then
    python manage.py seed_demo
fi

if [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ] && [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ]; then
    python manage.py shell -c "
import os
from accounts.models import CustomUser
u = os.environ['DJANGO_SUPERUSER_USERNAME']
p = os.environ['DJANGO_SUPERUSER_PASSWORD']
e = os.getenv('DJANGO_SUPERUSER_EMAIL', 'admin@civicconnect.local')
ph = os.getenv('DJANGO_SUPERUSER_PHONE', '9999999999')
if not CustomUser.objects.filter(username=u).exists():
    CustomUser.objects.create_superuser(username=u, email=e, password=p, phone=ph, role='ADMIN')
"
fi

exec daphne -b 0.0.0.0 -p "${PORT:-8000}" grivance.asgi:application
