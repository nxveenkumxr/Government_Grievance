# CivicConnect Deployment Guide

## 1. Backend Production Setup (ASGI + MySQL + Channels)
- **Application Server:** Daphne (`daphne -b 0.0.0.0 -p $PORT grivance.asgi:application`) or Uvicorn workers serving HTTP + WebSockets.
- **Database:** MySQL 8 (`government_grievance_db`), `STRICT_TRANS_TABLES`, `utf8mb4`, automated scheduled `mysqldump` backups.
- **Channel Layer:** Redis (`CHANNEL_REDIS_URL`) in multi-worker production; `InMemoryChannelLayer` supported for single-process staging/dev.
- **Environment Variables (`.env`):** `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `DB_*`, `EMAIL_*`, `FCM_CREDENTIALS_FILE`, `CORS_ALLOWED_ORIGINS`.

## 2. Android Release Build Checklist
- Separate `dev` / `prod` Gradle build configuration; production `BASE_URL` uses `https://` domain (never `192.168.x.x`).
- Add `google-services.json` under `android/app/` for FCM push notifications.
- Configure release keystore in `keystore.properties` (excluded from Git).
- Enable `isMinifyEnabled = true` and verify ProGuard/R8 rules (`Retrofit`, `Gson`, `OkHttp`, `Room`, `Firebase`).
- Build signed `app-release.apk` and `app-release.aab` via `./gradlew assembleRelease bundleRelease`.
