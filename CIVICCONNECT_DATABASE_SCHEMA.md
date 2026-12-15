# CivicConnect MySQL Database Schema

Target Database: `MySQL 8` (`government_grievance_db`, `utf8mb4`, `STRICT_TRANS_TABLES`).  
All schema evolution uses **non-destructive additive Django migrations** (`null=True`, `blank=True`, or explicit defaults).

## Existing Verified Tables
1. `accounts_customuser` — Extends `AbstractUser` (`phone` unique, `role`, `department_id` FK).
2. `departments_department` — `department_name` unique, `description`, `is_active`, `created_at`.
3. `departments_complaintcategory` — `department_id` FK, `name`, `description`, `is_active`, unique `(department_id, name)`.
4. `complaints_complaint` — `complaint_id` unique (`GRVxxxxxx`), `citizen_id` FK, `department_id` FK, `category_id` FK, `assigned_officer_id` FK, `title`, `description`, `location`, `contact_phone`, `image`, `priority`, `status`, `created_at`, `updated_at`, `assigned_date`, `resolution_remarks`, `resolved_image`, `resolved_at`, `feedback_rating`, `feedback_comment`.
5. `complaints_complainthistory` — Audit log of complaint state transitions (`complaint_id`, `status`, `changed_by_id`, `changed_at`, `remarks`).
6. `notifications_notification` — User alerts (`user_id`, `complaint_id`, `message`, `is_read`, `created_at`).

## Additive Tables & Columns Planned (Phases 4–9)
- `citizens_citizenprofile`: `user_id` OneToOne, `profile_photo`, `address_line`, `district`, `taluk`, `village_town`, `pincode`, `preferred_language`, `is_verified`, `verified_at`.
- `officers_officerprofile`: `user_id` OneToOne, `badge_number`, `designation`, `profile_photo`, `district`, `is_available`, `max_active_cases`.
- `accounts_passwordresetotp`: `user_id` FK, `otp_hash`, `channel`, `expires_at`, `attempts`, `is_used`, `created_at`.
- `departments_complaintsubcategory`: `category_id` FK, `name`, `description`, `is_active`.
- `departments_slapolicy`: `department_id` FK, `priority`, `resolution_hours`, `escalation_hours`.
- `complaints_complaint` additive columns: `subcategory_id` FK, `district`, `taluk`, `village_town`, `latitude`, `longitude`, `due_at`, `is_overdue`, `escalated_at`, `escalated_to_id`, `accepted_at`, `client_uuid` (unique nullable for offline idempotency), `duplicate_of_id` FK.
- `complaints_complaintattachment`: `complaint_id` FK, `file`, `media_type` (`PHOTO`/`VIDEO`/`DOCUMENT`), `stage` (`EVIDENCE`/`BEFORE_WORK`/`AFTER_WORK`/`RESOLUTION_DOC`), `uploaded_by_id` FK, `latitude`, `longitude`, `created_at`.
- `officers_fieldvisit`: `complaint_id` FK, `officer_id` FK, `check_in_at`, `check_in_lat`, `check_in_lng`, `check_out_at`, `check_out_lat`, `check_out_lng`, `notes`, `gps_verified`.
- `notifications_devicetoken`: `user_id` FK, `token`, `platform`, `device_name`, `is_active`, `last_seen_at`, `created_at`.
- `reports_systemauditlog`, `reports_announcement`, `reports_helpfaq`: Admin governance, announcements, and FAQ records.
