# CivicResolve

**Public Grievance & Resolution Portal**

A clean, modern, and citizen-centric public grievance redressal and complaint lifecycle management platform built with Python, Django, and MySQL. CivicResolve enables citizens to voice civic concerns, track complaint resolution progress in real time, and hold public authorities accountable through a transparent workflow.

> **Note:** This is a portfolio demonstration project showcasing end-to-end full-stack web development with Django, role-based security, relational database design, and British English localization.

---

## Features

- **Citizen Registration & Authentication**: Secure sign-up and sign-in workflows with validation and role attribution.
- **Complaint Submission**: Multi-category complaint intake (Roads & Transport, Water Supply, Street Lighting, Waste Management, Drainage, Electricity, Public Safety, Other) with location tagging and photographic evidence attachment.
- **Unique Complaint Reference**: Standardized tracking identifiers (`GRV-YYYY-XXXX`) generated for every submission.
- **Real-Time Complaint Tracking**: Interactive visual timeline tracking complaint progression: *Submitted → Under Review → Assigned → In Progress → Resolved*.
- **Complaint Search & Filtering**: Fast repository search with multi-parameter filtering across keywords, department, status, and priority levels.
- **Role-Based Access Control (RBAC)**: Distinct permissions and views for **Citizens**, **Field Officers**, **Department Heads**, and **Administrators**.
- **Officer Assignment**: Departmental managers allocate specific field officers to unassigned complaints within their jurisdiction.
- **Officer Dashboard**: Focused worklist for assigned field officers to record investigation notes, upload completion photos, and update statuses.
- **Admin Dashboard**: Executive KPI metrics, cross-departmental volume breakdowns, and user account privilege administration.
- **Complaint History & Audit Log**: Immutable tracking of every status change with timestamps, author attribution, and remarks.
- **Citizen Feedback & Ratings**: Post-resolution satisfaction survey ensuring accountability and quality of service delivery.
- **Notifications & Alerts**: In-app alert notification centre keeping users informed of assignments and status changes.
- **Report & Dossier Export**: Generate and download printable PDF dossiers via ReportLab and export structured datasets to CSV.
- **MySQL Database**: Production-grade relational persistence with foreign-key constraints and indexing.

---

## Technology Stack

### Frontend
- **HTML5**: Semantic markup optimized for accessibility and SEO.
- **CSS3**: Custom design token system with responsive layouts, CSS variables, and modern cards.
- **JavaScript**: Pure Vanilla JS (ES6+) for interactive components, modals, toasts, and mobile drawer navigation.
- **Iconography & Typography**: Bootstrap Icons, Plus Jakarta Sans, Outfit Google Fonts.

### Backend
- **Python**: Core programming language.
- **Django**: Web framework providing robust ORM, authentication, CSRF security, forms, and view dispatching.
- **ReportLab**: Dynamic vector PDF generation for official resolution dossiers.

### Database
- **MySQL**: Relational database managing user roles, departmental boundaries, complaint records, audit logs, and notifications.

---

## User Roles & Workflows

| Role | Access & Capabilities |
| :--- | :--- |
| **Citizen** | Log complaints, track resolution timelines, manage personal complaint history, submit satisfaction ratings, manage profile. |
| **Officer** | View assigned departmental complaints, submit physical inspection remarks, attach resolution photographs, update status milestones. |
| **Department Head** | Monitor department-wide complaint rosters, allocate and reassign field officers, view performance analytics. |
| **Administrator** | System-wide monitoring, user role administration, department configurations, global complaint repository search, CSV export. |

---

## Complaint Status Lifecycle

```
[Submitted] ──> [Under Review] ──> [Assigned] ──> [In Progress] ──> [Resolved]
                                                                  └──> [Rejected]
```

---

## Getting Started

### Prerequisites
- Python 3.10+
- MySQL Server (v8.0+ recommended)
- `pip` and virtual environment tool

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd Government_Grievance/grievance
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Linux/macOS:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables:**
   Copy `.env.example` to `.env` and configure your MySQL credentials:
   ```env
   SECRET_KEY=your-secure-secret-key
   DEBUG=True
   ALLOWED_HOSTS=localhost,127.0.0.1

   DB_ENGINE=django.db.backends.mysql
   DB_NAME=government_grievance_db
   DB_USER=root
   DB_PASSWORD=your_mysql_password
   DB_HOST=localhost
   DB_PORT=3306
   ```

5. **Apply Database Migrations:**
   ```bash
   python manage.py migrate
   ```

6. **Create a Superuser (Optional):**
   ```bash
   python manage.py createsuperuser
   ```

7. **Run the Verification Suite:**
   ```bash
   python test_suite_12.py
   ```

8. **Start the Development Server (Web + Android API):**
   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```
   - Web Portal: `http://127.0.0.1:8000`
   - Swagger API Docs: `http://127.0.0.1:8000/api/v1/docs/`
   - OpenAPI JSON Schema: `http://127.0.0.1:8000/api/v1/schema/`

---

## Android Kotlin Application (`android/`)

The native Android app in `android/` connects directly to the shared Django `/api/v1/` REST API (with JWT Bearer authentication and automatic token refresh).

1. Open `Government_Grievance/android` in **Android Studio**.
2. Configure the backend URL in `android/gradle.properties`:
   - **Android Emulator:** `civicresolve.apiBaseUrl=http://10.0.2.2:8000/api/v1/` (default)
   - **Physical Android Device (same Wi-Fi):** `civicresolve.apiBaseUrl=http://<YOUR-LAN-IP>:8000/api/v1/`
3. Run the Django server with `python manage.py runserver 0.0.0.0:8000` and ensure `ALLOWED_HOSTS` in `grievance/.env` includes your LAN IP.

---

## Safe SQLite-to-MySQL Migration

When switching from SQLite to `MySQL80`:
1. Keep your backup in `grievance/backups/` (`db.sqlite3.bak` and `sqlite_export.json`).
2. Ensure `government_grievance_db` exists in MySQL (`CHARACTER SET utf8mb4`) and set `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` in `grievance/.env`.
3. Run:
   ```bash
   python manage.py migrate
   python manage.py loaddata backups/sqlite_export.json
   ```

---

## Testing & Quality Assurance

The project includes an end-to-end 12-stage validation test suite covering:
1. Citizen Registration
2. Citizen Login & Redirection
3. Complaint Submission with ID Generation
4. My Complaints Roster
5. Public Complaint Tracker
6. Status Filter & Keyword Search
7. Officer Assignment
8. Officer Dashboard Queue
9. Status Update Workflow
10. Citizen Resolution Verification
11. User Role Administration
12. CSV Export Endpoint

Execute the test suite at any time:
```bash
python test_suite_12.py
```

---

## License & Attribution

This project is developed as a portfolio demonstration application. All trademark names, civic concepts, and interface elements are used for educational and demonstration purposes.
