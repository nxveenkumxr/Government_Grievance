# CivicConnect API Documentation (`/api/v1/`)

**Base URL:** Configurable per build flavor (`BuildConfig.BASE_URL`).  
**Authentication:** Bearer JWT (`Authorization: Bearer <access_token>`), Access TTL `2h`, Refresh TTL `7d`.  
**Error Envelope:** Normalized by `api.exceptions.custom_exception_handler`:
```json
{
  "success": false,
  "status_code": 400,
  "message": "Human-readable summary",
  "errors": { "field": ["detail"] }
}
```

## 1. Public & Authentication Endpoints
- `POST /api/v1/auth/register/` — Citizen registration (`first_name`, `last_name`, `username`, `email`, `phone`, `password`, `password_confirm`)
- `POST /api/v1/auth/login/` — JWT login (`username` or email + `password`)
- `POST /api/v1/auth/token/refresh/` — Refresh access token
- `GET, PATCH /api/v1/auth/profile/` — User profile & extended Citizen/Officer info (photo, address, district/taluk/village)
- `POST /api/v1/auth/change-password/` — Authenticated password update
- `POST /api/v1/auth/forgot-password/` — Request OTP reset token (Email SMTP / configured OTP provider)
- `POST /api/v1/auth/reset-password/` — Verify OTP and set new password
- `POST /api/v1/auth/otp/request/` & `POST /api/v1/auth/otp/verify/` — Mobile/email OTP verification (provider-aware)
- `GET /api/v1/public/track/<complaint_id>/` — Public anonymous tracking (status, milestones, department; zero private PII)
- `GET /api/v1/public/stats/` — Anonymous district/department statistics, active announcements, and Help/FAQs

## 2. Core Complaint Workflow (`/api/v1/complaints/`)
- `GET, POST /api/v1/complaints/` — Scoped list (`q`, `status`, `priority`, `department`, `category`, `district`, `mine=1`, `overdue=1`, `ordering`, `page`) & submit (idempotent `client_uuid`, GPS `latitude`/`longitude`, district/taluk/village, duplicate check)
- `GET, PATCH /api/v1/complaints/<complaint_id>/` — Full dossier (`timeline`, `attachments`, `field_visits`, `sla`, `duplicates`) & edit while editable
- `GET /api/v1/complaints/<complaint_id>/track/` — Milestone timeline
- `GET /api/v1/complaints/<complaint_id>/pdf/` — Certified ReportLab PDF dossier
- `POST /api/v1/complaints/<complaint_id>/attachments/` — Upload additional photo or video evidence
- `POST /api/v1/complaints/<complaint_id>/assign/` — Department Head / Admin assign or reassign officer (`assigned_officer`, optional `priority`, `due_at`)
- `POST /api/v1/complaints/<complaint_id>/respond-assignment/` — Officer accepts (`ACCEPTED`) or rejects assignment with reason
- `PATCH, POST /api/v1/complaints/<complaint_id>/status/` — Transition-validated workflow update (`UNDER_REVIEW`, `IN_PROGRESS`, `ON_HOLD`, `RESOLUTION_SUBMITTED`, `REJECTED`, `ESCALATED`, `CLOSED`)
- `POST /api/v1/complaints/<complaint_id>/review-resolution/` — Department Head approves (`RESOLVED`) or rejects (`IN_PROGRESS`) submitted resolution with reason
- `POST /api/v1/complaints/<complaint_id>/feedback/` — Citizen 1–5 rating & comment
- `POST /api/v1/complaints/<complaint_id>/reopen/` — Citizen reopen with mandatory `reason`
- `POST /api/v1/complaints/<complaint_id>/field-visits/` — Officer GPS check-in / check-out, before/after photos, and completion notes
- `POST /api/v1/complaints/<complaint_id>/link-duplicate/` — Staff link duplicate complaint without deletion

## 3. Staff, Admin, Real-Time & Device Tokens
- `GET /api/v1/dashboard/` — Role-scoped KPIs & recent items
- `GET /api/v1/officers/` — Officer roster & workload stats (`active_total`, `resolved_total`, `overdue_total`)
- `GET, POST, PATCH, DELETE /api/v1/departments/` & `/categories/` & `/subcategories/` & `/routing-rules/` & `/sla-policies/`
- `GET, PATCH, DELETE /api/v1/users/` — Admin user & role management + create staff accounts
- `GET /api/v1/reports/summary/` & `/reports/export-csv/` & `/reports/export-pdf/`
- `GET, POST, PATCH, DELETE /api/v1/announcements/` & `/faqs/`
- `GET /api/v1/audit-logs/` & `/system-health/` — Admin-only audit trail and DB/service diagnostics
- `POST /api/v1/devices/register/` & `POST /api/v1/devices/unregister/` — Multi-device FCM token lifecycle
- `WS /ws/updates/?token=<jwt>` — Authenticated Django Channels real-time stream (dashboard, notifications, live complaint status events)
