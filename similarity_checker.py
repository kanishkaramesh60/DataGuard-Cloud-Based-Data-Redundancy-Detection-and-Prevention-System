"""CLI utility to check name similarity and phone conflicts against stored records."""

from redundancy_engine import (
    NAME_SIMILARITY_THRESHOLD,
    calculate_similarity,
    get_db_connection,
    init_db,
    normalize_phone,
)


def check_similar_customer(name, phone):
    """Check for phone conflicts and high name similarity without false positives."""
    init_db()
    clean_phone = normalize_phone(phone)

    conn = get_db_connection()
    try:
        records = conn.execute(
            "SELECT id, name, email, phone FROM customers ORDER BY id ASC"
        ).fetchall()
    finally:
        conn.close()

    found_any = False
    for record in records:
        name_score = calculate_similarity(name, record["name"])
        if clean_phone and clean_phone == normalize_phone(record["phone"]):
            print(
                f"Duplicate phone detected! Matches #{record['id']} {record['name']} ({record['phone']})."
            )
            found_any = True
        elif name_score >= NAME_SIMILARITY_THRESHOLD:
            pct = int(round(name_score * 100))
            print(
                f"Similar name ({pct}%) found: #{record['id']} {record['name']} "
                f"— verify email/phone are distinct to avoid a false positive."
            )
            found_any = True

    if not found_any:
        print("No similar customer or phone conflict found.")


if __name__ == "__main__":
    name = input("Enter customer name: ")
    phone = input("Enter customer phone: ")
    check_similar_customer(name, phone)
