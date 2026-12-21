# Web-Based Driving License Registration, Renewal & Management System — Debre Tabor City Transport Office

Complete end-to-end government digital platform and companion **Flutter Mobile Verification App** implementing all **9 RBAC user roles**, **OpenCV + Tesseract OCR**, **QR-coded applicant slips & digital/PDF driving licenses**, **mandatory Pre-Exam Physical Alcohol Test blocking**, **HTML5 `MediaRecorder` + GPS video evidence**, **Chapa Sandbox + bank receipt payments with automatic late renewal penalties**, **Email + DB simulated SMS notifications**, and **System Administrator backup/audit tools**.

---

## Architecture

```text
Driving-license -system/
├── backend/         # Python 3, Django 6, DRF, SimpleJWT, MySQL (auto-fallback SQLite),
│                    # OpenCV, pytesseract, qrcode, ReportLab PDF, Chapa Sandbox
├── frontend/        # React 18 (Vite), React Router DOM, Axios (JWT interceptors),
│                    # Tailwind CSS, Lucide Icons, qrcode.react
└── mobile/          # Flutter (Dart) Traffic Police verification app (mobile_scanner,
                     # geolocator, http, shared_preferences)
```

---

## Demo Accounts (All 9 Roles)

Shared password for every seeded account: **`Password123!`**

| Role | Username | Email | Name |
|---|---|---|---|
| **Applicant** | `applicant` | `applicant@dt.gov.et` | Abebe Kebede (Active `AUTO` license) |
| **Applicant (Renewal Demo)** | `renewal_demo` | `renewal@dt.gov.et` | Meron Desta (95-day expired `TAXI-1` license) |
| **Registrar** | `registrar` | `registrar@dt.gov.et` | Tigist Alemu |
| **Driving School Manager** | `manager` | `manager@dt.gov.et` | Dawit Tesfaye |
| **Driving Instructor** | `instructor` | `instructor@dt.gov.et` | Solomon Girma |
| **Examiner** | `examiner` | `examiner@dt.gov.et` | Mulugeta Tadesse |
| **License Officer** | `officer` | `officer@dt.gov.et` | Rahel Bekele |
| **Accountant** | `accountant` | `accountant@dt.gov.et` | Yonas Mekonnen |
| **Traffic Police Officer** | `police` | `police@dt.gov.et` | Getachew Worku |
| **System Administrator** | `admin` | `admin@dt.gov.et` | System Administrator |

### Seeded Verification Licenses
- **Active License**: `DT-DL-2025-00101` (`AUTO`, valid)
- **Expired License**: `DT-DL-2021-00042` (`TAXI-1`, 95 days overdue → auto penalty `800.00 ETB`)

---

## Quick Start

### 1. Backend (`/backend`)
```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # Optional: configure MySQL, SMTP, Chapa key, or TESSERACT_CMD
python manage.py migrate
python seed_data.py
python manage.py runserver 0.0.0.0:8000
```
- **Database**: Uses **MySQL** automatically if `MySQLdb`/`pymysql` is installed and MySQL is reachable; otherwise **automatically falls back to SQLite** (`db.sqlite3`).
- **OCR**: Preprocesses images with **OpenCV** (grayscale, bilateral denoise, adaptive threshold) and extracts text with **`pytesseract`**. Gracefully falls back to parsed mock OCR output if the Tesseract binary is not installed on the host OS.
- **Chapa Sandbox**: Calls live Chapa API when a real `CHASECK_TEST-...` key is configured; simulates sandbox checkout & instant confirmation out-of-the-box with the default demo key.

### 2. Web Frontend (`/frontend`)
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** and click any demo role button on the Sign In screen.

### 3. Mobile Verification App (`/mobile`)
```bash
cd mobile
flutter pub get
flutter run
```
- Uses `http://10.0.2.2:8000/api` by default (Android Emulator). Tap the **gear icon** on Login to point to your LAN IP (`http://<PC_IP>:8000/api`) for physical devices.

---

## Strict Business Rules Enforced
1. **Mandatory Pre-Exam Alcohol Test Gate**: Any candidate who records `FAIL` (Positive) on the physical alcohol test is **strictly blocked** from practical road test scoring (`HTTP 403 ALCOHOL_BLOCKED` + model `ValidationError`) and video upload, logged in `AuditLog`, and sent an urgent notification.
2. **Automatic Late Renewal Penalty**: Licenses past `expiry_date + grace_days` (default `30` days) automatically compute `flat_fee (150 ETB) + (billable_days × 10 ETB)` on renewal previews, Chapa payments, and bank receipt uploads.
3. **Immutable Video Integrity**: Practical exam video evidence captured via HTML5 `MediaRecorder` + Geolocation stores GPS coordinates, client `captured_at`, immutable server `uploaded_at`, and a **SHA-256 hash**.
4. **End-to-End Audit Trail & Notifications**: Every workflow change, login, alcohol block, payment approval, license status change, roadside inspection, and database backup export is logged in `AuditLog` and emits Email + DB-stored simulated SMS records.

---

## Key API Endpoints
| Area | Endpoints |
|---|---|
| Health & Meta | `GET /api/health/`, `GET/PATCH /api/settings/`, `/api/categories/`, `/api/driving-schools/` |
| Auth & Admin | `POST /api/auth/register/`, `/login/`, `/refresh/`, `/logout/`, `GET /api/auth/me/`, `/api/auth/users/`, `/api/auth/audit-logs/`, `GET /api/admin/backup/` |
| Applicant & Registrar | `/api/applications/`, `POST /api/applications/<id>/upload-document/`, `POST /api/documents/<id>/ocr/`, `GET /api/applications/<id>/slip/`, `POST /api/registrar/walk-in/`, `POST /api/applications/<id>/registrar-verify/`, `GET /api/licenses/renewal-preview/` |
| Training | `/api/training/assignments/`, `assign-instructor/`, `forward-to-office/`, `approve-completion/`, `/api/training/schedules/`, `/api/training/attendance/`, `/api/training/school-report/?export=csv` |
| Exams & Video | `/api/exams/`, `POST /api/exams/schedule/`, `alcohol-test/`, `score/`, `upload-video/` |
| Payments & Licensing | `/api/payments/`, `/api/payments/chapa/initialize/`, `/verify/`, `/callback/`, `/upload-receipt/`, `POST /api/payments/<id>/verify/`, `officer-review/`, `issue-license/`, `/api/licenses/<id>/set-status/`, `/pdf/`, `/api/reports/summary/?export=csv|pdf` |
| Traffic Police Verification | `GET/POST /api/verify/license/`, `GET /api/verify/inspections/` |
