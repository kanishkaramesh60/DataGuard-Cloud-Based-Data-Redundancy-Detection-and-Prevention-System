"""
Flask web application for the Cloud-Based Data Redundancy Removal System
(CodeAlpha Cloud Computing Internship - Task 1).
"""

import csv
import io
import os
import secrets

from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from redundancy_engine import (
    analyze_record,
    delete_customer,
    get_all_customers,
    get_customer_by_id,
    get_dashboard_stats,
    get_duplicate_audit,
    get_recent_logs,
    init_db,
    submit_customer,
)

app = Flask(__name__)
# Prefer SECRET_KEY from environment; generate a strong ephemeral fallback if unset.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
# Limit request payload size to 1 MB to protect against oversized inputs.
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024
# Harden session cookies for browser deployments.
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Ensure database tables, indexes, and record hashes exist on startup.
init_db()


def _csv_safe(value):
    """Neutralize CSV formula injection (CWE-1236) for spreadsheet exports."""
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


@app.after_request
def add_security_headers(response):
    """Attach standard HTTP security headers to all responses."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'"
    )
    return response


def _extract_payload():
    """Read name, email, and phone from either JSON body or HTML form data."""
    if request.is_json:
        data = request.get_json(silent=True) or {}
    else:
        data = request.form
    return (
        str(data.get("name", "") if data.get("name") is not None else ""),
        str(data.get("email", "") if data.get("email") is not None else ""),
        str(data.get("phone", "") if data.get("phone") is not None else ""),
    )


def _flash_category(result):
    """Map an analysis/submission result to a UI notification category."""
    if result["status"] == "UNIQUE":
        return "warning" if result.get("false_positive_avoided") else "success"
    if result["status"] == "DUPLICATE":
        return "danger"
    return "error"


# ---------------------------------------------------------------------------
# Web Page Routes
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    """Render the main dashboard, submission form, records, logs, and audit."""
    search = request.args.get("search", "").strip()
    log_status = request.args.get("log_status", "").strip().upper()

    customers = get_all_customers(search=search)
    statistics = get_dashboard_stats()
    logs = get_recent_logs(limit=50, status_filter=log_status)
    audit = get_duplicate_audit()

    return render_template(
        "index.html",
        customers=customers,
        statistics=statistics,
        logs=logs,
        audit=audit,
        search=search,
        log_status=log_status,
    )


@app.route("/add_customer", methods=["POST"])
def add_customer():
    """Handle standard HTML form submissions using the Post/Redirect/Get pattern."""
    name, email, phone = _extract_payload()
    result = submit_customer(name, email, phone)
    flash(result["message"], _flash_category(result))
    return redirect(url_for("home"))


@app.route("/delete_customer/<int:customer_id>", methods=["POST"])
def delete_customer_route(customer_id):
    """Delete a customer record from the HTML form and return to the dashboard."""
    deleted, customer = delete_customer(customer_id)
    if deleted:
        flash(
            f"Deleted record #{customer['id']} ({customer['name']}).",
            "info",
        )
    else:
        flash(f"Record #{customer_id} was not found.", "error")
    return redirect(url_for("home"))


@app.route("/export/csv")
def export_csv():
    """Export all stored unique customer records as a downloadable CSV file."""
    customers = get_all_customers()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Name", "Email", "Phone", "SHA-256 Hash", "Created At"])
    for c in customers:
        writer.writerow([
            c["id"],
            _csv_safe(c["name"]),
            _csv_safe(c["email"]),
            _csv_safe(c["phone"]),
            c["record_hash"],
            c["created_at"],
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=unique_customer_records.csv"
        },
    )


# ---------------------------------------------------------------------------
# JSON API Routes (used by interactive frontend and automated tests)
# ---------------------------------------------------------------------------

@app.route("/health")
def health():
    """Lightweight cloud health-check endpoint reporting DB connectivity."""
    try:
        stats = get_dashboard_stats()
        return jsonify({
            "status": "healthy",
            "database": "connected",
            "stored_records": stats["total_unique_stored"],
        }), 200
    except Exception:
        app.logger.exception("Health check failed")
        return jsonify({
            "status": "unhealthy",
            "database": "unavailable",
        }), 500


@app.route("/api/check", methods=["POST"])
def api_check():
    """Dry-run validation and redundancy check (does not insert or log)."""
    name, email, phone = _extract_payload()
    result = analyze_record(name, email, phone)
    return jsonify(result), 200


@app.route("/api/customers", methods=["GET"])
def api_list_customers():
    """List or search stored unique customer records."""
    search = request.args.get("search", "").strip()
    customers = get_all_customers(search=search)
    return jsonify({"customers": customers, "count": len(customers)}), 200


@app.route("/api/customers", methods=["POST"])
def api_create_customer():
    """Validate, check redundancy, log attempt, and store if unique."""
    name, email, phone = _extract_payload()
    result = submit_customer(name, email, phone)

    if result["status"] == "UNIQUE":
        status_code = 201
    elif result["status"] == "DUPLICATE":
        status_code = 409
    else:
        status_code = 400

    return jsonify(result), status_code


@app.route("/api/customers/<int:customer_id>", methods=["GET"])
def api_get_customer(customer_id):
    """Fetch full details and related/similar records for a single customer."""
    customer = get_customer_by_id(customer_id)
    if customer is None:
        return jsonify({"error": f"Record #{customer_id} not found."}), 404
    return jsonify({"customer": customer}), 200


@app.route("/api/customers/<int:customer_id>", methods=["DELETE"])
def api_delete_customer(customer_id):
    """Delete a customer record by ID."""
    deleted, customer = delete_customer(customer_id)
    if not deleted:
        return jsonify({"error": f"Record #{customer_id} not found."}), 404
    return jsonify({
        "ok": True,
        "message": f"Deleted record #{customer['id']} ({customer['name']}).",
        "deleted_customer": customer,
        "statistics": get_dashboard_stats(),
    }), 200


@app.route("/api/stats", methods=["GET"])
def api_stats():
    """Return live dashboard and database statistics."""
    return jsonify(get_dashboard_stats()), 200


@app.route("/api/logs", methods=["GET"])
def api_logs():
    """Return recent persisted submission audit logs."""
    status_filter = request.args.get("status", "").strip().upper()
    limit = request.args.get("limit", default=50, type=int)
    limit = max(1, min(limit, 200))
    logs = get_recent_logs(limit=limit, status_filter=status_filter)
    return jsonify({"logs": logs, "count": len(logs)}), 200


@app.route("/api/audit", methods=["GET"])
def api_audit():
    """Return pairwise database redundancy audit results."""
    return jsonify(get_duplicate_audit()), 200


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def handle_404(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "API endpoint not found."}), 404
    flash("The requested page was not found.", "error")
    return redirect(url_for("home"))


@app.errorhandler(413)
def handle_413(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Request payload too large (max 1 MB)."}), 413
    flash("Submitted request was too large (max 1 MB).", "error")
    return redirect(url_for("home"))


@app.errorhandler(500)
def handle_500(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error."}), 500
    flash("An unexpected server error occurred. Please try again.", "error")
    return redirect(url_for("home"))


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    # Debug mode is OFF by default for production safety; set FLASK_DEBUG=1 for local debugging.
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)
