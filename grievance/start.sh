#!/usr/bin/env bash
set -o errexit

python <<'EOF'
import os
from urllib.parse import urlparse, unquote
from pathlib import Path

engine = os.getenv('DB_ENGINE', 'django.db.backends.mysql')
if engine == 'django.db.backends.sqlite3':
    raise SystemExit(0)

try:
    import MySQLdb as dbmod
except ImportError:
    import pymysql as dbmod

url = os.getenv('MYSQL_URL', '').strip() or os.getenv('DATABASE_URL', '').strip()
if url.startswith('mysql'):
    p = urlparse(url)
    host = p.hostname or 'localhost'
    port = int(p.port or 4000)
    user = unquote(p.username or 'root')
    password = unquote(p.password or '')
    dbname = unquote(p.path.lstrip('/')) or 'government_grievance_db'
else:
    host = os.getenv('DB_HOST') or os.getenv('MYSQLHOST', 'localhost')
    port = int(os.getenv('DB_PORT') or os.getenv('MYSQLPORT', '4000'))
    user = os.getenv('DB_USER') or os.getenv('MYSQLUSER', 'root')
    password = os.getenv('DB_PASSWORD') or os.getenv('MYSQLPASSWORD', '')
    dbname = os.getenv('DB_NAME') or os.getenv('MYSQLDATABASE', 'government_grievance_db')

dbname = dbname.replace('`', '')
ca_env = os.getenv('DB_SSL_CA', '')
ca_candidates = [Path(ca_env)] if ca_env else []
ca_candidates += [Path('certs/ca.pem'), Path('../certs/ca.pem')]
ca_file = next((str(c) for c in ca_candidates if c.exists()), '')

kwargs = {'host': host, 'port': port, 'user': user, 'passwd': password, 'charset': 'utf8mb4'}
force_ssl = os.getenv('DB_SSL', '').lower() in ('true', '1', 'yes')
if ca_file and (force_ssl or host not in ('localhost', '127.0.0.1', '')):
    kwargs['ssl'] = {'ca': ca_file}

conn = dbmod.connect(**kwargs)
cur = conn.cursor()
cur.execute(f"CREATE DATABASE IF NOT EXISTS `{dbname}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
conn.close()
EOF

python manage.py migrate --noinput

if [ "${SEED_DEMO:-False}" = "True" ]; then
    python manage.py seed_demo
fi

if [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ] && [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ]; then
    python <<'EOF'
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'grivance.settings')
django.setup()
from accounts.models import CustomUser
u = os.environ['DJANGO_SUPERUSER_USERNAME']
p = os.environ['DJANGO_SUPERUSER_PASSWORD']
e = os.getenv('DJANGO_SUPERUSER_EMAIL', 'admin@civicconnect.local')
ph = os.getenv('DJANGO_SUPERUSER_PHONE', '9999999999')
if not CustomUser.objects.filter(username=u).exists():
    CustomUser.objects.create_superuser(username=u, email=e, password=p, phone=ph, role='ADMIN')
EOF
fi

exec daphne -b 0.0.0.0 -p "${PORT:-8000}" grivance.asgi:application
