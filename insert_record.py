"""CLI seed script to insert sample customer records safely (skips duplicates)."""

from redundancy_engine import init_db, submit_customer


SAMPLE_CUSTOMERS = [
    ("Arun", "arun@gmail.com", "9876543210"),
    ("Priya", "priya@gmail.com", "9876543211"),
    ("Kumar", "kumar@gmail.com", "9876543212"),
]


if __name__ == "__main__":
    init_db()
    for name, email, phone in SAMPLE_CUSTOMERS:
        result = submit_customer(name, email, phone)
        print(f"[{result['status']}] {result['message']}")
