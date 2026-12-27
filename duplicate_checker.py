"""CLI utility to check whether an email already exists (case-insensitive)."""

from redundancy_engine import get_db_connection, init_db, normalize_email


def check_duplicate(email):
    """Return True if a record with the given email already exists."""
    init_db()
    conn = get_db_connection()
    try:
        result = conn.execute(
            "SELECT 1 FROM customers WHERE LOWER(email) = ?",
            (normalize_email(email),),
        ).fetchone()
        return result is not None
    finally:
        conn.close()


if __name__ == "__main__":
    email = input("Enter customer email: ")
    if check_duplicate(email):
        print("Duplicate record detected!")
    else:
        print("This is a new customer.")
