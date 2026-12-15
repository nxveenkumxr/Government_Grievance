# CivicConnect Deployment Guide

## 1. Option A: Deploy Website + API + WebSockets on Railway (Recommended for MySQL + ASGI)
1. Go to [Railway](https://railway.app) → **New Project → Deploy from GitHub Repo** → select `nxveenkumxr/Government_Grievance`.
2. In the Web Service **Settings → Root Directory**, set **`grievance`** (`nixpacks.toml` and `Procfile` handle `mysqlclient` libs, `collectstatic`, `migrate`, and `daphne` ASGI automatically).
3. Add a **MySQL** service inside the same Railway project (`MYSQLHOST`, `MYSQLUSER`, `MYSQLPASSWORD`, `MYSQLDATABASE`, `MYSQLPORT` are picked up automatically by `settings.py`).
4. Set Web Service **Variables**:
   - `SECRET_KEY` = strong random 50+ char key
   - `DEBUG` = `False`
   - `DB_ENGINE` = `django.db.backends.mysql`
   - (If linking external MySQL instead of Railway MySQL, set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`)
5. Generate a public domain under **Settings → Networking → Generate Domain** (`RAILWAY_PUBLIC_DOMAIN` is auto-added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`).
6. Open a Railway shell (or local one-off linked shell) to seed initial departments/admin:
   ```bash
   python manage.py createsuperuser
   python manage.py seed_demo
   ```

## 2. Option B: Deploy on Render (`render.yaml` Blueprint)
1. Go to [Render](https://render.com) → **New → Blueprint** → connect `nxveenkumxr/Government_Grievance`.
2. Render reads root `render.yaml` (`rootDir: grievance`, `build.sh`, `daphne`, health check `/api/v1/departments/`).
3. Provide your managed MySQL connection credentials (`DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_PORT`) during Blueprint setup (e.g., from Aiven, TiDB Serverless, or Railway MySQL).

## 3. Connect Android APK to Your Live Server
- Update `civicresolve.prodBaseUrl=https://<your-live-domain>/api/v1/` in `android/gradle.properties` (or paste it directly in the Login screen → **Server URL** for quick testing with the debug APK).
- Set `CORS_ALLOWED_ORIGINS=https://<your-live-domain>` on your backend if serving third-party web clients.
- Add `google-services.json` under `android/app/` (gitignored) and `FCM_CREDENTIALS_FILE` on the server for FCM push notifications.
- Configure release signing in `android/keystore.properties` (gitignored) and run:
  ```bash
  cd android
  ./gradlew assembleRelease bundleRelease
  ```
