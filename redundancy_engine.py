"""
Core data validation, SHA-256 fingerprinting, duplicate detection,
false-positive-aware similarity analysis, and SQLite database operations
for the Cloud-Based Data Redundancy Removal System.
"""

import hashlib
import os
import re
import sqlite3
from difflib import SequenceMatcher
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "redundancy.db"

# Similarity threshold used to flag look-alike names for review
# (without falsely rejecting records whose email and phone are distinct).
NAME_SIMILARITY_THRESHOLD = 0.85

# Practical email validation supporting uppercase, digits, dots, plus,
# underscores, hyphens, and multi-label domains (e.g. name.1@company.co.in).
EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
)

# Names may contain letters, spaces, dots, hyphens, and apostrophes.
NAME_REGEX = re.compile(r"^[A-Za-z][A-Za-z\s.\-']*$")


def get_db_connection(db_path=None):
    """Open a SQLite connection configured to return dictionary-like rows."""
    target = str(db_path or DB_PATH)
    conn = sqlite3.connect(target, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def normalize_name(name):
    """Trim outer spaces and collapse repeated internal whitespace."""
    return " ".join((name or "").strip().split())


def normalize_email(email):
    """Trim spaces and lowercase email for case-insensitive matching."""
    return (email or "").strip().lower()


def normalize_phone(phone):
    """Trim outer whitespace from phone input."""
    return (phone or "").strip()


def compute_record_hash(name, email, phone):
    """Generate a deterministic SHA-256 fingerprint for a normalized record."""
    canonical = (
        f"{normalize_name(name).lower()}|"
        f"{normalize_email(email)}|"
        f"{normalize_phone(phone)}"
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def calculate_similarity(value1, value2):
    """Compute case-insensitive similarity ratio between two strings (0.0 to 1.0)."""
    norm1 = normalize_name(value1).lower()
    norm2 = normalize_name(value2).lower()
    if not norm1 or not norm2:
        return 0.0
    return SequenceMatcher(None, norm1, norm2).ratio()


def init_db(db_path=None):
    """
    Create required tables and indexes if missing, safely migrate legacy schemas,
    and backfill SHA-256 record hashes for existing records.
    """
    conn = get_db_connection(db_path)
    try:
        cursor = conn.cursor()

        # Primary storage for verified unique customer records.
        # Keeps the original column order (id, name, email, phone, created_at)
        # compatible with existing CLI scripts.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                record_hash TEXT
            )
            """
        )

        # Safely migrate older database files that lacked record_hash.
        existing_cols = {
            row["name"].lower()
            for row in cursor.execute("PRAGMA table_info(customers)").fetchall()
        }
        if "record_hash" not in existing_cols:
            cursor.execute("ALTER TABLE customers ADD COLUMN record_hash TEXT")

        # Enforce case-insensitive email uniqueness at the database layer.
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_customers_email_nocase
            ON customers (LOWER(email))
            """
        )

        # Backfill missing record_hash values for pre-existing rows.
        rows_without_hash = cursor.execute(
            "SELECT id, name, email, phone FROM customers WHERE record_hash IS NULL OR record_hash = ''"
        ).fetchall()
        for row in rows_without_hash:
            rec_hash = compute_record_hash(row["name"], row["email"], row["phone"])
            cursor.execute(
                "UPDATE customers SET record_hash = ? WHERE id = ?",
                (rec_hash, row["id"]),
            )

        # Persistent audit log for every real submission attempt.
        # Powers accurate dashboard statistics across restarts.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS submission_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                submitted_name TEXT NOT NULL,
                submitted_email TEXT NOT NULL,
                submitted_phone TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('UNIQUE', 'DUPLICATE', 'REJECTED')),
                classification TEXT NOT NULL,
                matched_customer_id INTEGER,
                similarity_score REAL DEFAULT 0.0,
                false_positive_avoided INTEGER DEFAULT 0,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.commit()
    finally:
        conn.close()


def validate_customer_input(name, email, phone):
    """
    Validate name, email, and phone fields.
    Returns (is_valid, field_errors, cleaned_values, summary_message).
    """
    clean_name = normalize_name(name)
    clean_email = normalize_email(email)
    clean_phone = normalize_phone(phone)

    errors = {}

    # Name validation
    if not clean_name:
        errors["name"] = "Customer name cannot be empty."
    elif len(clean_name) < 2:
        errors["name"] = "Customer name must be at least 2 characters long."
    elif len(clean_name) > 100:
        errors["name"] = "Customer name must not exceed 100 characters."
    elif not NAME_REGEX.match(clean_name):
        errors["name"] = (
            "Name must start with a letter and contain only letters, spaces, dots, hyphens, or apostrophes."
        )

    # Email validation
    if not clean_email:
        errors["email"] = "Email address cannot be empty."
    elif len(clean_email) > 254:
        errors["email"] = "Email address must not exceed 254 characters."
    elif ".." in clean_email or not EMAIL_REGEX.match(clean_email):
        errors["email"] = "Enter a valid email address (e.g. user@example.com)."

    # Phone validation
    if not clean_phone:
        errors["phone"] = "Phone number cannot be empty."
    elif not clean_phone.isdigit():
        errors["phone"] = "Phone number must contain digits only (no spaces, dashes, or letters)."
    elif len(clean_phone) != 10:
        errors["phone"] = "Phone number must contain exactly 10 digits."
    elif clean_phone == "0" * 10:
        errors["phone"] = "Phone number cannot be all zeros."

    cleaned = {
        "name": clean_name,
        "email": clean_email,
        "phone": clean_phone,
        "record_hash": compute_record_hash(clean_name, clean_email, clean_phone)
        if not errors
        else "",
    }

    if errors:
        summary = " ".join(errors.values())
        return False, errors, cleaned, summary

    return True, {}, cleaned, "All input fields are valid."


def _row_to_customer(row):
    """Serialize a sqlite3.Row from customers into a clean dictionary."""
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "record_hash": row["record_hash"] or compute_record_hash(
            row["name"], row["email"], row["phone"]
        ),
        "created_at": row["created_at"],
    }


def analyze_record(name, email, phone, conn=None, db_path=None):
    """
    Validate a candidate record and check it against stored records.

    False Positive Prevention Strategy:
      - Exact matches on SHA-256 record hash, normalized email, or exact phone
        are strictly blocked as DUPLICATE.
      - High name similarity (>= 0.85) alone, when BOTH email and phone are
        unique, is NOT falsely rejected. It is accepted as UNIQUE with
        classification='SIMILAR_NAME_DISTINCT' and false_positive_avoided=True.
    """
    is_valid, field_errors, cleaned, validation_msg = validate_customer_input(
        name, email, phone
    )
    if not is_valid:
        return {
            "ok": False,
            "status": "REJECTED",
            "classification": "VALIDATION_ERROR",
            "message": validation_msg,
            "field_errors": field_errors,
            "cleaned": cleaned,
            "matched_customer": None,
            "conflicts": [],
            "similarity_score": 0.0,
            "false_positive_avoided": False,
        }

    owns_conn = conn is None
    if owns_conn:
        conn = get_db_connection(db_path)

    try:
        rows = conn.execute(
            "SELECT id, name, email, phone, record_hash, created_at FROM customers ORDER BY id ASC"
        ).fetchall()

        conflicts = []
        exact_hash_match = None
        email_match = None
        phone_match = None
        best_similar_row = None
        best_similarity = 0.0

        for row in rows:
            existing_hash = row["record_hash"] or compute_record_hash(
                row["name"], row["email"], row["phone"]
            )
            existing_email = normalize_email(row["email"])
            existing_phone = normalize_phone(row["phone"])
            sim = calculate_similarity(cleaned["name"], row["name"])

            if existing_hash == cleaned["record_hash"] and exact_hash_match is None:
                exact_hash_match = row
                conflicts.append({
                    "type": "EXACT_RECORD",
                    "customer": _row_to_customer(row),
                    "detail": "Exact match on name, email, phone, and SHA-256 fingerprint.",
                    "similarity_score": round(sim, 4),
                })
            else:
                if existing_email == cleaned["email"]:
                    if email_match is None:
                        email_match = row
                    conflicts.append({
                        "type": "DUPLICATE_EMAIL",
                        "customer": _row_to_customer(row),
                        "detail": f"Email '{cleaned['email']}' is already registered.",
                        "similarity_score": round(sim, 4),
                    })
                if existing_phone == cleaned["phone"]:
                    if phone_match is None:
                        phone_match = row
                    conflicts.append({
                        "type": "DUPLICATE_PHONE",
                        "customer": _row_to_customer(row),
                        "detail": f"Phone '{cleaned['phone']}' is already registered.",
                        "similarity_score": round(sim, 4),
                    })

            if sim > best_similarity:
                best_similarity = sim
                best_similar_row = row

        # 1. Exact duplicate record (all fields identical)
        if exact_hash_match is not None:
            matched = _row_to_customer(exact_hash_match)
            return {
                "ok": False,
                "status": "DUPLICATE",
                "classification": "EXACT_RECORD",
                "message": (
                    f"Exact duplicate detected: matches existing record #{matched['id']} "
                    f"({matched['name']} — identical name, email, and phone)."
                ),
                "field_errors": {},
                "cleaned": cleaned,
                "matched_customer": matched,
                "conflicts": conflicts,
                "similarity_score": 1.0,
                "false_positive_avoided": False,
            }

        # 2. Both email and phone already exist (possibly on different records)
        if email_match is not None and phone_match is not None:
            matched = _row_to_customer(email_match)
            return {
                "ok": False,
                "status": "DUPLICATE",
                "classification": "DUPLICATE_EMAIL_AND_PHONE",
                "message": (
                    f"Duplicate contact detected: email matches record #{email_match['id']} "
                    f"and phone matches record #{phone_match['id']}."
                ),
                "field_errors": {
                    "email": f"Already registered to record #{email_match['id']}.",
                    "phone": f"Already registered to record #{phone_match['id']}.",
                },
                "cleaned": cleaned,
                "matched_customer": matched,
                "conflicts": conflicts,
                "similarity_score": round(
                    calculate_similarity(cleaned["name"], email_match["name"]), 4
                ),
                "false_positive_avoided": False,
            }

        # 3. Duplicate email (case-insensitive)
        if email_match is not None:
            matched = _row_to_customer(email_match)
            sim = calculate_similarity(cleaned["name"], email_match["name"])
            return {
                "ok": False,
                "status": "DUPLICATE",
                "classification": "DUPLICATE_EMAIL",
                "message": (
                    f"Duplicate email detected: '{cleaned['email']}' is already registered "
                    f"to record #{matched['id']} ({matched['name']})."
                ),
                "field_errors": {
                    "email": f"Already registered to {matched['name']} (ID #{matched['id']})."
                },
                "cleaned": cleaned,
                "matched_customer": matched,
                "conflicts": conflicts,
                "similarity_score": round(sim, 4),
                "false_positive_avoided": False,
            }

        # 4. Duplicate phone number
        if phone_match is not None:
            matched = _row_to_customer(phone_match)
            sim = calculate_similarity(cleaned["name"], phone_match["name"])
            return {
                "ok": False,
                "status": "DUPLICATE",
                "classification": "DUPLICATE_PHONE",
                "message": (
                    f"Duplicate phone number detected: '{cleaned['phone']}' is already registered "
                    f"to record #{matched['id']} ({matched['name']})."
                ),
                "field_errors": {
                    "phone": f"Already registered to {matched['name']} (ID #{matched['id']})."
                },
                "cleaned": cleaned,
                "matched_customer": matched,
                "conflicts": conflicts,
                "similarity_score": round(sim, 4),
                "false_positive_avoided": False,
            }

        # 5. False-Positive Prevention: High name similarity, but BOTH email and phone are unique
        if best_similar_row is not None and best_similarity >= NAME_SIMILARITY_THRESHOLD:
            matched = _row_to_customer(best_similar_row)
            pct = int(round(best_similarity * 100))
            return {
                "ok": True,
                "status": "UNIQUE",
                "classification": "SIMILAR_NAME_DISTINCT",
                "message": (
                    f"Verified unique (false positive avoided): Name is {pct}% similar to "
                    f"'{matched['name']}' (ID #{matched['id']}), but both email and phone are distinct."
                ),
                "field_errors": {},
                "cleaned": cleaned,
                "matched_customer": matched,
                "conflicts": [],
                "similarity_score": round(best_similarity, 4),
                "false_positive_avoided": True,
            }

        # 6. Completely unique record
        return {
            "ok": True,
            "status": "UNIQUE",
            "classification": "VERIFIED_UNIQUE",
            "message": "Record is unique and passed all validation and redundancy checks.",
            "field_errors": {},
            "cleaned": cleaned,
            "matched_customer": None,
            "conflicts": [],
            "similarity_score": round(best_similarity, 4),
            "false_positive_avoided": False,
        }
    finally:
        if owns_conn:
            conn.close()


def _log_submission(conn, name, email, phone, analysis):
    """Insert an audit row into submission_logs within the active transaction."""
    matched_id = (
        analysis["matched_customer"]["id"]
        if analysis.get("matched_customer")
        else None
    )
    conn.execute(
        """
        INSERT INTO submission_logs (
            submitted_name,
            submitted_email,
            submitted_phone,
            status,
            classification,
            matched_customer_id,
            similarity_score,
            false_positive_avoided,
            message
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            normalize_name(name) or "(empty)",
            normalize_email(email) or "(empty)",
            normalize_phone(phone) or "(empty)",
            analysis["status"],
            analysis["classification"],
            matched_id,
            float(analysis.get("similarity_score", 0.0)),
            1 if analysis.get("false_positive_avoided") else 0,
            analysis["message"],
        ),
    )


def submit_customer(name, email, phone, db_path=None):
    """
    Atomically validate, analyze, log, and (if unique) persist a customer record.
    Uses BEGIN IMMEDIATE to prevent race-condition duplicate inserts.
    """
    conn = get_db_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        analysis = analyze_record(name, email, phone, conn=conn)
        created_customer = None

        if analysis["ok"]:
            cleaned = analysis["cleaned"]
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO customers (name, email, phone, record_hash)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        cleaned["name"],
                        cleaned["email"],
                        cleaned["phone"],
                        cleaned["record_hash"],
                    ),
                )
                new_id = cursor.lastrowid
                row = conn.execute(
                    "SELECT id, name, email, phone, record_hash, created_at FROM customers WHERE id = ?",
                    (new_id,),
                ).fetchone()
                created_customer = _row_to_customer(row)
                if analysis["false_positive_avoided"]:
                    analysis["message"] = (
                        f"Customer '{cleaned['name']}' stored as unique (ID #{new_id}). "
                        f"False positive avoided: name is {int(round(analysis['similarity_score'] * 100))}% "
                        f"similar to '{analysis['matched_customer']['name']}' "
                        f"(ID #{analysis['matched_customer']['id']}), but email and phone are distinct."
                    )
                else:
                    analysis["message"] = (
                        f"Customer '{cleaned['name']}' verified unique and stored successfully (ID #{new_id})."
                    )
            except sqlite3.IntegrityError:
                analysis = {
                    "ok": False,
                    "status": "DUPLICATE",
                    "classification": "DUPLICATE_EMAIL",
                    "message": (
                        f"Duplicate email detected by database constraint: "
                        f"'{cleaned['email']}' already exists."
                    ),
                    "field_errors": {"email": "Email already exists in database."},
                    "cleaned": cleaned,
                    "matched_customer": None,
                    "conflicts": [],
                    "similarity_score": 1.0,
                    "false_positive_avoided": False,
                }

        _log_submission(conn, name, email, phone, analysis)
        conn.commit()

        analysis["customer"] = created_customer
        return analysis
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_customers(search="", db_path=None):
    """Fetch stored customer records, optionally filtered by a parameterized search."""
    query = (search or "").strip()
    conn = get_db_connection(db_path)
    try:
        if query:
            pattern = f"%{query}%"
            rows = conn.execute(
                """
                SELECT id, name, email, phone, record_hash, created_at
                FROM customers
                WHERE name LIKE ? OR email LIKE ? OR phone LIKE ? OR CAST(id AS TEXT) = ?
                ORDER BY id DESC
                """,
                (pattern, pattern, pattern, query),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, name, email, phone, record_hash, created_at
                FROM customers
                ORDER BY id DESC
                """
            ).fetchall()
        return [_row_to_customer(row) for row in rows]
    finally:
        conn.close()


def get_customer_by_id(customer_id, db_path=None):
    """Fetch a single customer and any conflicting or similar existing records."""
    conn = get_db_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id, name, email, phone, record_hash, created_at FROM customers WHERE id = ?",
            (customer_id,),
        ).fetchone()
        if row is None:
            return None

        customer = _row_to_customer(row)
        others = conn.execute(
            "SELECT id, name, email, phone, record_hash, created_at FROM customers WHERE id != ? ORDER BY id ASC",
            (customer_id,),
        ).fetchall()

        related = []
        for other in others:
            reasons = []
            sim = calculate_similarity(customer["name"], other["name"])
            if normalize_email(customer["email"]) == normalize_email(other["email"]):
                reasons.append("Exact Email Match")
            if normalize_phone(customer["phone"]) == normalize_phone(other["phone"]):
                reasons.append("Exact Phone Match")
            if not reasons and sim >= NAME_SIMILARITY_THRESHOLD:
                reasons.append("Similar Name (Distinct Contact)")

            if reasons:
                related.append({
                    "customer": _row_to_customer(other),
                    "reasons": reasons,
                    "similarity_score": round(sim, 4),
                    "is_exact_conflict": any("Exact" in r for r in reasons),
                })

        customer["related_records"] = related
        return customer
    finally:
        conn.close()


def delete_customer(customer_id, db_path=None):
    """Delete a customer record by ID. Returns (deleted, customer_dict)."""
    conn = get_db_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id, name, email, phone, record_hash, created_at FROM customers WHERE id = ?",
            (customer_id,),
        ).fetchone()
        if row is None:
            return False, None

        customer = _row_to_customer(row)
        conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
        conn.commit()
        return True, customer
    finally:
        conn.close()


def get_duplicate_audit(db_path=None):
    """
    Scan all stored records in the database for:
      - exact_conflicts: pre-existing rows sharing an email or phone number
      - similar_distinct_pairs: pairs with high name similarity but unique email & phone
    """
    conn = get_db_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT id, name, email, phone, record_hash, created_at FROM customers ORDER BY id ASC"
        ).fetchall()
        customers = [_row_to_customer(row) for row in rows]

        exact_conflicts = []
        similar_distinct_pairs = []

        for i in range(len(customers)):
            for j in range(i + 1, len(customers)):
                c1 = customers[i]
                c2 = customers[j]
                sim = calculate_similarity(c1["name"], c2["name"])
                email_same = normalize_email(c1["email"]) == normalize_email(c2["email"])
                phone_same = normalize_phone(c1["phone"]) == normalize_phone(c2["phone"])

                if email_same or phone_same:
                    reasons = []
                    if email_same:
                        reasons.append("Shared Email")
                    if phone_same:
                        reasons.append("Shared Phone")
                    exact_conflicts.append({
                        "record_1": c1,
                        "record_2": c2,
                        "reasons": reasons,
                        "similarity_score": round(sim, 4),
                    })
                elif sim >= NAME_SIMILARITY_THRESHOLD:
                    similar_distinct_pairs.append({
                        "record_1": c1,
                        "record_2": c2,
                        "reasons": ["Similar Name (Distinct Email & Phone)"],
                        "similarity_score": round(sim, 4),
                    })

        return {
            "exact_conflicts": exact_conflicts,
            "similar_distinct_pairs": similar_distinct_pairs,
            "total_records_scanned": len(customers),
        }
    finally:
        conn.close()


def get_recent_logs(limit=50, status_filter="", db_path=None):
    """Fetch recent real submission logs, optionally filtered by status."""
    conn = get_db_connection(db_path)
    try:
        valid_statuses = {"UNIQUE", "DUPLICATE", "REJECTED"}
        normalized_status = (status_filter or "").strip().upper()

        if normalized_status in valid_statuses:
            rows = conn.execute(
                """
                SELECT * FROM submission_logs
                WHERE status = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (normalized_status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM submission_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_dashboard_stats(db_path=None):
    """Calculate live database and submission statistics directly from SQLite."""
    target_path = Path(db_path or DB_PATH)
    conn = get_db_connection(target_path)
    try:
        total_unique_stored = conn.execute(
            "SELECT COUNT(*) FROM customers"
        ).fetchone()[0]
        unique_emails = conn.execute(
            "SELECT COUNT(DISTINCT LOWER(email)) FROM customers"
        ).fetchone()[0]
        unique_phones = conn.execute(
            "SELECT COUNT(DISTINCT phone) FROM customers"
        ).fetchone()[0]

        log_counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total_submitted,
                COALESCE(SUM(CASE WHEN status = 'UNIQUE' THEN 1 ELSE 0 END), 0) AS unique_submissions,
                COALESCE(SUM(CASE WHEN status = 'DUPLICATE' THEN 1 ELSE 0 END), 0) AS total_duplicates,
                COALESCE(SUM(CASE WHEN status = 'REJECTED' THEN 1 ELSE 0 END), 0) AS total_rejected,
                COALESCE(SUM(CASE WHEN false_positive_avoided = 1 THEN 1 ELSE 0 END), 0) AS false_positives_avoided,
                MAX(created_at) AS last_submission_at
            FROM submission_logs
            """
        ).fetchone()

        total_submitted = log_counts["total_submitted"]
        unique_submissions = log_counts["unique_submissions"]
        total_duplicates = log_counts["total_duplicates"]
        total_rejected = log_counts["total_rejected"]
        false_positives_avoided = log_counts["false_positives_avoided"]

        if total_submitted > 0:
            duplicate_rate = round((total_duplicates / total_submitted) * 100, 1)
            rejection_rate = round((total_rejected / total_submitted) * 100, 1)
            unique_rate = round((unique_submissions / total_submitted) * 100, 1)
        else:
            duplicate_rate = 0.0
            rejection_rate = 0.0
            unique_rate = 0.0
    finally:
        conn.close()

    audit = get_duplicate_audit(target_path)
    db_size_kb = (
        round(os.path.getsize(target_path) / 1024, 2)
        if target_path.exists()
        else 0.0
    )

    return {
        "total_submitted": total_submitted,
        "unique_submissions": unique_submissions,
        "total_unique_stored": total_unique_stored,
        "total_duplicates": total_duplicates,
        "total_rejected": total_rejected,
        "false_positives_avoided": false_positives_avoided,
        "unique_emails": unique_emails,
        "unique_phones": unique_phones,
        "duplicate_rate": duplicate_rate,
        "rejection_rate": rejection_rate,
        "unique_rate": unique_rate,
        "legacy_exact_conflicts": len(audit["exact_conflicts"]),
        "legacy_similar_pairs": len(audit["similar_distinct_pairs"]),
        "db_size_kb": db_size_kb,
        "last_submission_at": log_counts["last_submission_at"],
        "similarity_threshold_pct": int(NAME_SIMILARITY_THRESHOLD * 100),
    }
