# CivicConnect Architecture Document

## 1. System Overview
**CivicConnect** (Android package: `com.civicresolve.app`) is a unified 4-role Government Public Grievance Management platform built atop the existing Django + DRF + MySQL architecture and Native Android Kotlin application.

```
┌───────────────────────────────────────────┐
│   Native Android App (com.civicresolve)   │
│  Kotlin • XML • Material 3 • Room • WS    │
└──────────────┬──────────────────┬─────────┘
               │ REST (HTTPS/JWT) │ WebSocket (WSS/JWT)
               ▼                  ▼
┌───────────────────────────────────────────┐
│     Django 6 + DRF + Channels (ASGI)      │
│  accounts • citizens • officers • api     │
│  complaints • departments • notifications │
│  reports • dashboard                      │
└─────────────────────┬─────────────────────┘
                      │
                      ▼
┌───────────────────────────────────────────┐
│    MySQL 8 Database (government_grievance)│
│  ACID transactions • Indexed queries      │
└───────────────────────────────────────────┘
```

## 2. Preserved Modules & Extensions
- **Android (`android/`):** Preserves `com.civicresolve.app`, ViewBinding, Retrofit, OkHttp, `TokenRefreshAuthenticator`, Coil, and `FileProvider`; expands with `EncryptedSharedPreferences`, Room offline drafts/cache, `WorkManager` sync, OkHttp WebSocket client, GPS location & coordinate picker, Tamil/English resources, and Material 3 Light/Dark themes.
- **Django (`grievance/`):** Preserves existing Web UI + `/api/v1/` REST contract; activates `citizens`, `officers`, and `reports` domains, adds validated 12-state transitions, multi-attachment & video evidence, field visit check-in/out, SLA & escalation tracking, duplicate detection, audit logging, announcements/FAQs, and Channels WebSockets.

## 3. Role-Based Navigation Architecture
- **Citizen:** Home • My Complaints • New Complaint • Notifications • Profile
- **Officer:** Dashboard • Assigned Work • Field Visits • Notifications • Profile
- **Department Head:** Dashboard • Complaints • Officers • Reports • Profile
- **Super Admin:** Dashboard • Users • Departments • Complaints • Reports (plus Settings/Health/Audit access)
