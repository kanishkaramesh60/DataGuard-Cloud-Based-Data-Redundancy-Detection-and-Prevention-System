# Cloud-Based Data Redundancy Removal System

**CodeAlpha Cloud Computing Internship — Task 1**

A lightweight, full-stack Python web application built with **Flask**, **SQLite**, **HTML5**, **CSS3**, and **Vanilla JavaScript** that validates incoming customer records, prevents duplicate data from entering storage using multi-layer checks (SHA-256 fingerprinting, case-insensitive email uniqueness, and phone matching), avoids **false positives** for distinct people with similar names, and tracks live dashboard statistics and audit logs.

---

## Features

1. **Data Submission & Input Validation**
   - Clean, responsive form with live client-side and authoritative server-side validation.
   - Normalizes whitespace and lowercases email addresses.
   - Blocks empty, too-short, malformed, or invalid inputs (RFC-style email regex, letter-based name rules, exact 10-digit phone check).
   - Provides a **Check Redundancy Only** dry-run mode (`/api/check`) to preview classification without modifying the database or logs.

2. **Multi-Layer Duplicate Detection**
   - **SHA-256 Record Fingerprinting**: Generates a deterministic hash from normalized `name|email|phone` to catch exact duplicates immediately.
   - **Case-Insensitive Email Uniqueness**: Enforced both in application logic and via a SQLite unique index (`idx_customers_email_nocase`).
   - **Exact Phone Number Matching**: Blocks duplicate phone entries inside an atomic `BEGIN IMMEDIATE` SQLite transaction to avoid race conditions.

3. **False Positive Handling**
   - Uses `difflib.SequenceMatcher` to measure name similarity (threshold: `85%`).
   - Unlike naive fuzzy matching, records with similar names (e.g., `Arun` vs `Aruna`) are **not** falsely rejected when **both email and phone are distinct**.
   - Instead, they are verified as unique, saved safely, flagged as `SIMILAR_NAME_DISTINCT`, logged with `false_positive_avoided = 1`, and clearly explained in the UI.

4. **Database Management**
   - View all stored unique records with live search (by ID, name, email, or phone).
   - Inspect full record details (including SHA-256 fingerprint and related/similar records) in a modal.
   - Delete records with a confirmation dialog.
   - **Database Audit Report**: Scans existing records in SQLite and separates exact conflicts (e.g., pre-existing legacy rows sharing a phone number) from look-alike distinct records.
   - **Export CSV**: Download all stored unique records as `unique_customer_records.csv`.

5. **Real-Time Dashboard & Persistent Audit Logs**
   - All metrics are queried directly from SQLite (no mock or hardcoded data):
     - **Total Submitted** (all logged attempts)
     - **Unique Stored** (live count in `customers`)
     - **Duplicates Detected** (blocked before insert)
     - **Rejected (Invalid)** (empty or malformed submissions)
     - **False Positives Avoided**
   - Database health strip: Unique Emails, Unique Phones, Duplicate Block Rate, Existing DB Conflicts, Database Size (KB), and visual classification breakdown bar.
   - Filterable **Submission Audit Log** persisted in the `submission_logs` table across server restarts.

6. **Modern, Responsive User Interface**
   - Zero-dependency CSS & Vanilla JS (works offline with fast load times).
   - Desktop, tablet, and mobile responsive layout.
   - Toast notifications, inline field errors, diagnostic result cards, accessible modals, and keyboard (`Escape`) dismissal.

---

## Architecture

```text
Browser (HTML / CSS / JS)
        │
        ▼
Flask Web Server (app.py)
  ├── Web Routes:  /, /add_customer, /delete_customer/<id>, /export/csv
  └── REST APIs:   /health, /api/check, /api/customers, /api/stats,
                   /api/logs, /api/audit
        │
        ▼
Redundancy Engine (redundancy_engine.py)
  ├── Normalization & Validation
  ├── SHA-256 Record Fingerprinting
  ├── Exact Duplicate Detection (Hash, Email, Phone)
  ├── False-Positive-Aware Similarity Analysis (SequenceMatcher)
  └── Atomic SQLite Persistence & Audit Logging
        │
        ▼
SQLite Database (redundancy.db)
  ├── customers        (verified unique records + SHA-256 record_hash)
  └── submission_logs  (persistent audit log for dashboard statistics)
```

---

## Project Structure

```text
DataRedundancySystem/
├── app.py                  # Flask application, web routes, and REST APIs
├── redundancy_engine.py    # Core validation, hashing, deduplication & DB layer
├── templates/
│   └── index.html          # Main dashboard template (Jinja2 + semantic HTML)
├── static/
│   ├── css/
│   │   └── style.css       # Modern responsive stylesheet
│   └── js/
│       └── app.js          # Live validation, AJAX actions, modals, search & toasts
├── test_app.py             # Automated unittest suite (uses isolated temp DB)
├── requirements.txt        # Lightweight Python dependencies (Flask)
├── .gitignore              # Excludes venv, cache, and editor files
├── redundancy.db           # SQLite database file
├── database_setup.py       # CLI: initialize/migrate database schema
├── data_validator.py       # CLI: validate customer input
├── duplicate_checker.py    # CLI: check case-insensitive email duplicate
├── similarity_checker.py   # CLI: check phone conflict & name similarity
├── customer_manager.py     # CLI: submit a customer record
├── duplicate_report.py     # CLI: print exact conflicts & similar-name pairs
├── insert_record.py        # CLI: safely seed sample records (skips duplicates)
└── view_records.py         # CLI: display all stored records
```

---

## Installation & Execution

### Prerequisites
- Python 3.10+ (tested on Python 3.13.2)

### 1. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the Application
```bash
python app.py
```

Open your browser at: **http://127.0.0.1:5000**

*(Optional environment variables: `PORT`, `HOST`, `FLASK_DEBUG`, `SECRET_KEY`.)*

---

## CLI Utilities

All standalone helper scripts share `redundancy_engine.py`:

```bash
python database_setup.py     # Initialize or migrate SQLite schema
python view_records.py       # List stored customer records
python duplicate_report.py   # Print pairwise audit report
python customer_manager.py   # Interactively add a record
python duplicate_checker.py  # Check if an email already exists
python similarity_checker.py # Check name similarity & phone conflicts
python data_validator.py     # Test input validation rules
python insert_record.py      # Safely seed sample records
```

---

## REST API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check and DB connectivity status |
| `POST` | `/api/check` | Dry-run validation & redundancy check (does not insert or log) |
| `GET` | `/api/customers?search=` | List or search stored unique records |
| `POST` | `/api/customers` | Validate, log, and insert if unique (`201`, `409`, or `400`) |
| `GET` | `/api/customers/<id>` | Get record details and related/similar records |
| `DELETE` | `/api/customers/<id>` | Delete a record by ID |
| `GET` | `/api/stats` | Live dashboard and database statistics |
| `GET` | `/api/logs?status=&limit=` | Filterable persistent submission logs |
| `GET` | `/api/audit` | Pairwise exact conflicts and distinct look-alike pairs |
| `GET` | `/export/csv` | Download stored unique records as CSV |

---

## Testing

Run the automated test suite (uses an isolated temporary SQLite database so `redundancy.db` is never modified):

```bash
python test_app.py
```

### Verified Test Coverage
- Unique record normalization, SHA-256 hashing, and persistence
- Exact record, case-insensitive email, and phone duplicate blocking
- False-positive prevention (`Arun` vs `Aruna` with distinct email & phone) and dry-run isolation
- Empty, malformed, short, non-numeric, and all-zero input rejection
- Live dashboard statistics, search filtering, record details, CSV export, and deletion
- HTML form PRG (Post/Redirect/Get) flow and `/health` endpoint
- Submission log status filtering and audit report generation
- Missing payload keys and parameterized query safety against SQL injection

---

## Note on Pre-Existing Database Records

If upgrading an existing `redundancy.db` created before strict phone validation was added, legacy rows sharing a phone number (e.g. records `#1`, `#4`, and `#5` sharing `9876543210`) are **preserved safely** rather than silently deleted, and are surfaced automatically under the **Database Audit Report** tab where they can be reviewed and removed.
