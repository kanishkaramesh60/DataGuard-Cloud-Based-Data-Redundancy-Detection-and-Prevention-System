import sqlite3

connection=sqlite3.connect("redundancy.db")

cursor=connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS CUSTOMERS(
    ID INTEGER PRIMARY KEY AUTOINCREMENT,
    NAME TEXT NOT NULL,
    EMAIL TEXT NOT NULL UNIQUE,
    PHONE TEXT NOT NULL,
    CREATED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

connection.commit()

connection.close()

print("Database and Customer Table created Successfully")