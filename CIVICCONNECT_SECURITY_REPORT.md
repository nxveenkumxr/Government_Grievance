# CivicConnect Security Report

## Implemented Security Controls (Verified Phases 3–12)
1. **API Rate Limiting (DRF Throttling):** `AnonRateThrottle` (`120/min`), `UserRateThrottle` (`300/min`), and `ScopedRateThrottle` (`auth: 20/min`, `otp: 6/min`) configured in `grivance/settings.py`.
2. **Android Encrypted Session Storage:** `SessionManager.kt` uses `EncryptedSharedPreferences` (`AES256_SIV` / `AES256_GCM`) via Android Keystore `MasterKey`, separating non-secret UI settings (`base_url`, language, dark mode) so sign-out wipes auth credentials without losing server settings.
3. **Server-Side Workflow & RBAC Enforcement:**
   - All 12 lifecycle transitions validated strictly in `complaints/workflow.py` (`validate_status_transition`). Unauthorized transitions or cross-role jumps return HTTP `400`/`403`.
   - Object-level authorization enforced by `CanAccessComplaint` and supervisor/department checks across Complaints, Officer Assignment, Resolution Review, Field Visits, Audit Logs, and System Health.
4. **Zero-PII Public Tracking:** `/api/v1/public/track/<complaint_id>/` and `/api/v1/public/portal/` expose status, timeline, and aggregate department metrics only—zero citizen names, phone numbers, emails, or street locations.
5. **WebSocket & Upload Hardening:**
   - Channels WebSocket (`/ws/updates/`) authenticates every connection via JWT (`JwtWebSocketMiddleware`), rejecting invalid tokens with close code `4001`.
   - File upload size and format validation enforced server-side (5 MB images/PDF; 20 MB MP4/MOV/WEBM video) + formula-safe CSV exports.
6. **Release Build Hardening:**
   - `src/main/res/xml/network_security_config.xml` enforces HTTPS (`cleartextTrafficPermitted="false"`) for `release` builds; LAN HTTP is isolated strictly to `src/debug/res/xml/network_security_config.xml`.
   - ProGuard/R8 shrinking (`isMinifyEnabled = true`, `isShrinkResources = true`) configured for release artifacts (`app-release`).

## Deployment Credential Requirements (Non-Code)
- Supply `android/keystore.properties` (excluded from Git) for signed Play Store distribution.
- Supply `android/app/google-services.json` + `.env` `FCM_CREDENTIALS_FILE` when activating Firebase Cloud Messaging in production.
