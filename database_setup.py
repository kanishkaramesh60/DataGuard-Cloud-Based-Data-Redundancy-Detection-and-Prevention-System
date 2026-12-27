"""Initialize or migrate the SQLite database schema for the project."""

from redundancy_engine import DB_PATH, init_db


if __name__ == "__main__":
    init_db()
    print(f"Database initialized and migrated successfully: {DB_PATH}")
