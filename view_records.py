"""CLI utility to display all stored customer records from SQLite."""

from redundancy_engine import get_all_customers, init_db


if __name__ == "__main__":
    init_db()
    records = get_all_customers()
    if not records:
        print("No customer records found.")
    for record in records:
        print(
            f"#{record['id']} | {record['name']} | {record['email']} | "
            f"{record['phone']} | {record['created_at']}"
        )
