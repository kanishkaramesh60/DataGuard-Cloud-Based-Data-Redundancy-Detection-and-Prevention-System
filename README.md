# Cloud-Based Data Redundancy Removal System

A lightweight, full-stack web application that validates incoming customer records and prevents duplicate data from entering storage.

It applies multi-layer checks (SHA-256 fingerprinting, case-insensitive email uniqueness and phone matching), avoids **false positives** for distinct people with similar names, and tracks live dashboard statistics and audit logs.

**Tech stack:** Python · Flask · SQLite · HTML5 · CSS3 · Vanilla JavaScript

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [CLI Utilities](#cli-utilities)
- [REST API Endpoints](#rest-api-endpoints)
- [Testing](#testing)
- [Existing Database Records](#existing-database-records)

---

## Features

### 1. Data Submission and Input Validation

- Clean, responsive form with live client-side and authoritative server-side validation.
- Normalizes whitespace and lowercases email addresses.
- Blocks empty, too-short, malformed or invalid inputs (RFC-style email regex, letter-based name rules, exact 10-digit phone check).
- **Check Redundancy Only** dry-run mode (`/api/check`) previews the classification without modifying the database or logs.

### 2. Multi-Layer Duplicate Detection

| Layer                  | How it works                                                                                     |
| ---------------------- | ------------------------------------------------------------------------------------------------ |
| **Record fingerprint** | Deterministic SHA-256 hash of normalized `name\|email\|phone` catches exact duplicates.          |
| **Email uniqueness**   | Case-insensitive, enforced in application logic and by a unique index (`idx_customers_email_nocase`). |
| **Phone matching**     | Exact match, checked inside an atomic `BEGIN IMMEDIATE` transaction to avoid race conditions.    |

### 3. False-Positive Handling

- Uses `difflib.SequenceMatcher` to measure name similarity (threshold: **85%**).
- Records with similar names (e.g. `Arun` vs `Aruna`) are **not** rejected when **both email and phone are distinct**.
- Such records are saved, flagged as `SIMILAR_NAME_DISTINCT`, logged with `false_positive_avoided = 1` and explained in the UI.

### 4. Database Management

- View all stored unique records with live search (by ID, name, email or phone).
- Inspect full record details, including the SHA-256 fingerprint and similar records, in a modal.
- Delete records with a confirmation dialog.
- **Database Audit Report:** separates exact conflicts from look-alike distinct records.
- **Export CSV:** download all records as `unique_customer_records.csv`.

### 5. Dashboard and Audit Logs

All metrics are queried directly from SQLite (no mock or hardcoded data).

| Metric                      | Meaning                          |
| --------------------------- | -------------------------------- |
| **Total Submitted**         | All logged attempts              |
| **Unique Stored**           | Live count in `customers`        |
| **Duplicates Detected**     | Blocked before insert            |
| **Rejected (Invalid)**      | Empty or malformed submissions   |
| **False Positives Avoided** | Similar names correctly accepted |

- **Database health strip:** unique emails, unique phones, duplicate block rate, existing conflicts, database size (KB) and a classification breakdown bar.
- **Submission Audit Log:** filterable, and persisted in the `submission_logs` table across server restarts.

### 6. Responsive User Interface

- Zero-dependency CSS and Vanilla JavaScript (works offline, loads fast).
- Layouts for desktop, tablet and mobile.
- Toast notifications, inline field errors, diagnostic result cards, accessible modals and `Escape` key dismissal.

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
  ├── Normalization and Validation
  ├── SHA-256 Record Fingerprinting
  ├── Exact Duplicate Detection (Hash, Email, Phone)
  ├── False-Positive-Aware Similarity Analysis (SequenceMatcher)
  └── Atomic SQLite Persistence and Audit Logging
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
├── app.py                  # Flask application, web routes and REST APIs
├── redundancy_engine.py    # Validation, hashing, deduplication and DB layer
├── templates/
│   └── index.html          # Main dashboard template (Jinja2 + semantic HTML)
├── static/
│   ├── css/
│   │   └── style.css       # Responsive stylesheet
│   └── js/
│       └── app.js          # Live validation, AJAX, modals, search and toasts
├── test_app.py             # Automated unittest suite (isolated temp DB)
├── requirements.txt        # Python dependencies (Flask)
├── .gitignore              # Excludes venv, cache and editor files
├── redundancy.db           # SQLite database file
├── database_setup.py       # CLI: initialize/migrate database schema
├── data_validator.py       # CLI: validate customer input
├── duplicate_checker.py    # CLI: check case-insensitive email duplicate
├── similarity_checker.py   # CLI: check phone conflict and name similarity
├── customer_manager.py     # CLI: submit a customer record
├── duplicate_report.py     # CLI: print exact conflicts and similar-name pairs
├── insert_record.py        # CLI: seed sample records (skips duplicates)
└── view_records.py         # CLI: display all stored records
```

---

## Getting Started

### Prerequisites

- Python 3.10+ (tested on Python 3.13.2)

### 1. Create and activate a virtual environment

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

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the application

```bash
python app.py
```

Open your browser at **http://127.0.0.1:5000**

Optional environment variables: `PORT`, `HOST`, `FLASK_DEBUG`, `SECRET_KEY`.

---

## CLI Utilities

All helper scripts share `redundancy_engine.py`.

| Command                        | Description                             |
| ------------------------------ | --------------------------------------- |
| `python database_setup.py`     | Initialize or migrate the SQLite schema |
| `python view_records.py`       | List stored customer records            |
| `python duplicate_report.py`   | Print the pairwise audit report         |
| `python customer_manager.py`   | Interactively add a record              |
| `python duplicate_checker.py`  | Check whether an email already exists   |
| `python similarity_checker.py` | Check name similarity and phone conflicts |
| `python data_validator.py`     | Test input validation rules             |
| `python insert_record.py`      | Safely seed sample records              |

---

## REST API Endpoints

| Method   | Endpoint                   | Description                                                   |
| -------- | -------------------------- | ------------------------------------------------------------- |
| `GET`    | `/health`                  | Health check and database connectivity status                 |
| `POST`   | `/api/check`               | Dry-run validation and redundancy check (no insert or log)    |
| `GET`    | `/api/customers?search=`   | List or search stored unique records                          |
| `POST`   | `/api/customers`           | Validate, log and insert if unique (`201`, `409` or `400`)    |
| `GET`    | `/api/customers/<id>`      | Get record details and similar records                        |
| `DELETE` | `/api/customers/<id>`      | Delete a record by ID                                         |
| `GET`    | `/api/stats`               | Live dashboard and database statistics                        |
| `GET`    | `/api/logs?status=&limit=` | Filterable persistent submission logs                         |
| `GET`    | `/api/audit`               | Pairwise exact conflicts and distinct look-alike pairs        |
| `GET`    | `/export/csv`              | Download stored unique records as CSV                         |

---

## Testing

Run the automated test suite. It uses an isolated temporary SQLite database, so `redundancy.db` is never modified.

```bash
python test_app.py
```

### Test coverage

- Unique record normalization, SHA-256 hashing and persistence
- Exact record, case-insensitive email and phone duplicate blocking
- False-positive prevention (`Arun` vs `Aruna`) and dry-run isolation
- Rejection of empty, malformed, short, non-numeric and all-zero input
- Dashboard statistics, search, record details, CSV export and deletion
- HTML form Post/Redirect/Get flow and `/health` endpoint
- Submission log status filtering and audit report generation
- Missing payload keys and SQL injection safety through parameterized queries

---

## Existing Database Records

If you upgrade a `redundancy.db` created before strict phone validation was added, legacy rows that share a phone number (e.g. records `#1`, `#4` and `#5` sharing `9876543210`) are **preserved** rather than silently deleted. They appear under the **Database Audit Report** tab, where you can review and remove them.
