"""CLI utility to generate a pairwise duplicate audit report from SQLite."""

from redundancy_engine import get_duplicate_audit, init_db


def print_duplicate_report():
    """Print exact conflicts and similar-name distinct pairs."""
    init_db()
    audit = get_duplicate_audit()

    print("\nCUSTOMER DUPLICATE AUDIT REPORT")
    print("-------------------------------")
    print(f"Total records scanned: {audit['total_records_scanned']}")

    exact = audit["exact_conflicts"]
    print(f"\nExact Conflicts (Shared Email/Phone): {len(exact)}")
    if not exact:
        print("  None found.")
    for pair in exact:
        r1 = pair["record_1"]
        r2 = pair["record_2"]
        print(f"\n  [{', '.join(pair['reasons'])}]")
        print(f"    Record 1: #{r1['id']} | {r1['name']} | {r1['email']} | {r1['phone']}")
        print(f"    Record 2: #{r2['id']} | {r2['name']} | {r2['email']} | {r2['phone']}")

    similar = audit["similar_distinct_pairs"]
    print(f"\nSimilar Names with Distinct Contacts (Not False Positives): {len(similar)}")
    if not similar:
        print("  None found.")
    for pair in similar:
        r1 = pair["record_1"]
        r2 = pair["record_2"]
        pct = int(round(pair["similarity_score"] * 100))
        print(f"\n  [Name Similarity: {pct}%]")
        print(f"    Record 1: #{r1['id']} | {r1['name']} | {r1['email']} | {r1['phone']}")
        print(f"    Record 2: #{r2['id']} | {r2['name']} | {r2['email']} | {r2['phone']}")


if __name__ == "__main__":
    print_duplicate_report()
