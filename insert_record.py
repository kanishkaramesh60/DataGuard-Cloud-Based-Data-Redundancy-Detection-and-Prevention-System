import sqlite3


connection=sqlite3.connect("redundancy.db")

cursor=connection.cursor()

customers=[
    ("Arun", "arun@gmail.com", "9876543210"),
    ("Priya", "priya@gmail.com", "9876543211"),
    ("Kumar", "kumar@gmail.com", "9876543212")
]


cursor.executemany("""
INSERT INTO customers (name, email, phone)
VALUES (?, ?, ?)
""", customers)

connection.commit()

print("Customer records inserted successfully!")

connection.close()
