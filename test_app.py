"""
Automated test suite for the Cloud-Based Data Redundancy Removal System.
Uses an isolated temporary SQLite database so production data in
redundancy.db is never modified during testing.
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app as flask_app
import redundancy_engine as engine


class DataRedundancySystemTests(unittest.TestCase):
    """Covers validation, duplicate detection, false positives, persistence, deletion, and APIs."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.test_db = Path(self.tmpdir.name) / "test_redundancy.db"
        self.patcher = patch.object(engine, "DB_PATH", self.test_db)
        self.patcher.start()
        engine.init_db(self.test_db)
        flask_app.app.config["TESTING"] = True
        self.client = flask_app.app.test_client()

    def tearDown(self):
        self.patcher.stop()
        self.tmpdir.cleanup()

    def test_01_unique_record_insertion_and_persistence(self):
        res = self.client.post(
            "/api/customers",
            json={
                "name": "  Ananya   Sharma ",
                "email": "Ananya.Sharma@Gmail.COM",
                "phone": "9876500001",
            },
        )
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["status"], "UNIQUE")
        self.assertEqual(data["classification"], "VERIFIED_UNIQUE")
        self.assertEqual(data["customer"]["name"], "Ananya Sharma")
        self.assertEqual(data["customer"]["email"], "ananya.sharma@gmail.com")
        self.assertEqual(len(data["customer"]["record_hash"]), 64)

        # Verify persistence via fresh DB query
        stored = engine.get_all_customers(db_path=self.test_db)
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["email"], "ananya.sharma@gmail.com")

    def test_02_exact_duplicate_and_case_insensitive_detection(self):
        self.client.post(
            "/api/customers",
            json={
                "name": "Arun Kumar",
                "email": "arun@gmail.com",
                "phone": "9876543210",
            },
        )

        # Exact duplicate record
        exact = self.client.post(
            "/api/customers",
            json={
                "name": "arun kumar",
                "email": "ARUN@gmail.com",
                "phone": "9876543210",
            },
        )
        self.assertEqual(exact.status_code, 409)
        self.assertEqual(exact.get_json()["classification"], "EXACT_RECORD")

        # Duplicate email only (case-insensitive)
        dup_email = self.client.post(
            "/api/customers",
            json={
                "name": "Different Person",
                "email": "Arun@Gmail.Com",
                "phone": "9999988888",
            },
        )
        self.assertEqual(dup_email.status_code, 409)
        self.assertEqual(dup_email.get_json()["classification"], "DUPLICATE_EMAIL")

        # Duplicate phone only
        dup_phone = self.client.post(
            "/api/customers",
            json={
                "name": "Another Person",
                "email": "another.person@gmail.com",
                "phone": "9876543210",
            },
        )
        self.assertEqual(dup_phone.status_code, 409)
        self.assertEqual(dup_phone.get_json()["classification"], "DUPLICATE_PHONE")

        # Database must still contain ONLY the 1 unique record
        self.assertEqual(len(engine.get_all_customers(db_path=self.test_db)), 1)

    def test_03_false_positive_prevention(self):
        first = self.client.post(
            "/api/customers",
            json={
                "name": "Arun",
                "email": "arun@gmail.com",
                "phone": "9876543210",
            },
        )
        self.assertEqual(first.status_code, 201)

        # Similar name ("Aruna" vs "Arun" = 89% similar) but BOTH email and phone distinct
        second = self.client.post(
            "/api/customers",
            json={
                "name": "Aruna",
                "email": "aruna.k@gmail.com",
                "phone": "9876543299",
            },
        )
        self.assertEqual(second.status_code, 201)
        data = second.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["status"], "UNIQUE")
        self.assertEqual(data["classification"], "SIMILAR_NAME_DISTINCT")
        self.assertTrue(data["false_positive_avoided"])
        self.assertEqual(len(engine.get_all_customers(db_path=self.test_db)), 2)

        # Dry-run check must not modify database or logs
        check_res = self.client.post(
            "/api/check",
            json={
                "name": "Arun",
                "email": "arun.second@example.com",
                "phone": "9123456789",
            },
        )
        self.assertEqual(check_res.status_code, 200)
        self.assertTrue(check_res.get_json()["false_positive_avoided"])
        self.assertEqual(engine.get_dashboard_stats(self.test_db)["total_submitted"], 2)

    def test_04_empty_and_invalid_input_validation(self):
        invalid_cases = [
            {"name": "", "email": "", "phone": ""},
            {"name": "   ", "email": "user@example.com", "phone": "9876543210"},
            {"name": "A", "email": "user@example.com", "phone": "9876543210"},
            {"name": "12345", "email": "user@example.com", "phone": "9876543210"},
            {"name": "Priya", "email": "bad-email", "phone": "9876543210"},
            {"name": "Priya", "email": "a..b@gmail.com", "phone": "9876543210"},
            {"name": "Priya", "email": "priya@gmail.com", "phone": "12345"},
            {"name": "Priya", "email": "priya@gmail.com", "phone": "98765abcde"},
            {"name": "Priya", "email": "priya@gmail.com", "phone": "0000000000"},
        ]

        for payload in invalid_cases:
            with self.subTest(payload=payload):
                res = self.client.post("/api/customers", json=payload)
                self.assertEqual(res.status_code, 400)
                body = res.get_json()
                self.assertEqual(body["status"], "REJECTED")
                self.assertTrue(body["field_errors"])

        stats = engine.get_dashboard_stats(self.test_db)
        self.assertEqual(stats["total_rejected"], len(invalid_cases))
        self.assertEqual(stats["total_unique_stored"], 0)

    def test_05_dashboard_stats_search_view_delete_and_export(self):
        # 2 unique (1 with FP avoided), 1 duplicate, 1 rejected
        r1 = self.client.post(
            "/api/customers",
            json={"name": "Priya", "email": "priya@gmail.com", "phone": "9876543211"},
        )
        r2 = self.client.post(
            "/api/customers",
            json={"name": "Priyaa", "email": "priyaa@company.co.in", "phone": "9876543222"},
        )
        self.client.post(
            "/api/customers",
            json={"name": "Dup", "email": "PRIYA@gmail.com", "phone": "9999911111"},
        )
        self.client.post(
            "/api/customers",
            json={"name": "", "email": "bad", "phone": "123"},
        )

        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 201)
        id1 = r1.get_json()["customer"]["id"]

        stats = self.client.get("/api/stats").get_json()
        self.assertEqual(stats["total_submitted"], 4)
        self.assertEqual(stats["total_unique_stored"], 2)
        self.assertEqual(stats["total_duplicates"], 1)
        self.assertEqual(stats["total_rejected"], 1)
        self.assertEqual(stats["false_positives_avoided"], 1)

        # Search
        search_res = self.client.get("/api/customers?search=company.co.in").get_json()
        self.assertEqual(search_res["count"], 1)
        self.assertEqual(search_res["customers"][0]["name"], "Priyaa")

        # Detail endpoint includes related similar record
        detail_res = self.client.get(f"/api/customers/{id1}")
        self.assertEqual(detail_res.status_code, 200)
        self.assertEqual(len(detail_res.get_json()["customer"]["related_records"]), 1)

        # CSV Export
        csv_res = self.client.get("/export/csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.content_type)
        csv_text = csv_res.get_data(as_text=True)
        self.assertIn("priya@gmail.com", csv_text)
        self.assertIn("priyaa@company.co.in", csv_text)

        # Delete record
        del_res = self.client.delete(f"/api/customers/{id1}")
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(del_res.get_json()["statistics"]["total_unique_stored"], 1)

        # Delete non-existent record
        missing_del = self.client.delete("/api/customers/99999")
        self.assertEqual(missing_del.status_code, 404)

    def test_06_html_pages_and_prg_form_flow(self):
        # Health check
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "healthy")

        # Home page renders
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn(b"Data Redundancy Removal System", home.data)

        # Form POST uses PRG redirect
        form_post = self.client.post(
            "/add_customer",
            data={"name": "Karthik", "email": "karthik@example.com", "phone": "9000011111"},
            follow_redirects=True,
        )
        self.assertEqual(form_post.status_code, 200)
        self.assertIn(b"verified unique and stored successfully", form_post.data)

        # Duplicate email through HTML form
        dup_post = self.client.post(
            "/add_customer",
            data={"name": "Karthik", "email": "karthik@example.com", "phone": "9000011111"},
            follow_redirects=True,
        )
        self.assertIn(b"Exact duplicate detected", dup_post.data)

        # HTML Delete flow
        rec_id = engine.get_all_customers(db_path=self.test_db)[0]["id"]
        del_post = self.client.post(
            f"/delete_customer/{rec_id}",
            follow_redirects=True,
        )
        self.assertEqual(del_post.status_code, 200)
        self.assertEqual(len(engine.get_all_customers(db_path=self.test_db)), 0)

    def test_07_logs_filter_and_audit_report(self):
        self.client.post(
            "/api/customers",
            json={"name": "Meera", "email": "meera@gmail.com", "phone": "9876501111"},
        )
        self.client.post(
            "/api/customers",
            json={"name": "Meera", "email": "meera@gmail.com", "phone": "9876501111"},
        )
        self.client.post(
            "/api/customers",
            json={"name": "", "email": "", "phone": ""},
        )

        dup_logs = self.client.get("/api/logs?status=DUPLICATE").get_json()
        self.assertEqual(dup_logs["count"], 1)

        rej_logs = self.client.get("/api/logs?status=REJECTED").get_json()
        self.assertEqual(rej_logs["count"], 1)

        audit = self.client.get("/api/audit").get_json()
        self.assertEqual(audit["total_records_scanned"], 1)
        self.assertEqual(len(audit["exact_conflicts"]), 0)

    def test_08_missing_form_keys_do_not_crash(self):
        res = self.client.post("/api/customers", data={})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["status"], "REJECTED")

    def test_09_sql_injection_input_handled_safely(self):
        malicious = "'; DROP TABLE customers; --"
        res = self.client.get(f"/api/customers?search={malicious}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["count"], 0)
        # Table still intact
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_10_security_headers_and_csv_formula_safety(self):
        home = self.client.get("/")
        self.assertEqual(home.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(home.headers.get("X-Frame-Options"), "DENY")
        self.assertIn("script-src 'self'", home.headers.get("Content-Security-Policy", ""))

        # Email starting with '+' is valid per RFC-like regex, must be neutralized in CSV
        res = self.client.post(
            "/api/customers",
            json={
                "name": "Formula Test",
                "email": "+cmd@example.com",
                "phone": "9876540001",
            },
        )
        self.assertEqual(res.status_code, 201)
        csv_text = self.client.get("/export/csv").get_data(as_text=True)
        self.assertIn("'+cmd@example.com", csv_text)

    def test_11_xss_input_rejected_and_escaped(self):
        xss = self.client.post(
            "/api/customers",
            json={
                "name": "<script>alert(1)</script>",
                "email": "xss@example.com",
                "phone": "9876540002",
            },
        )
        self.assertEqual(xss.status_code, 400)
        home_html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", home_html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", home_html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
