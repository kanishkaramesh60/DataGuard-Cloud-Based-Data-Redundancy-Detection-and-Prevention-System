import sqlite3
import re
from difflib import SequenceMatcher


def calculate_similarity(name1, name2):
    return SequenceMatcher(
        None, name1.lower(), name2.lower()
    ).ratio()


def add_customer(name, email, phone):

    # Validate customer details
    if not name.strip():
        print("Name cannot be empty!")
        return

    pattern = r'^[a-z]+@[a-z]+\.[a-z]+$'

    if not re.match(pattern, email):
        print("Invalid email address!")
        return

    if not phone.isdigit() or len(phone) != 10:
        print("Invalid phone number!")
        return

    connection = sqlite3.connect("redundancy.db")
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM customers")
    records = cursor.fetchall()

    for record in records:

        existing_name = record[1]
        existing_email = record[2]
        existing_phone = record[3]

        name_score = calculate_similarity(name, existing_name)

        if email == existing_email:
            print("Duplicate email detected!")
            connection.close()
            return

        if phone == existing_phone:
            print("Duplicate phone number detected!")
            connection.close()
            return

        if name_score >= 0.85:
            print("Possible duplicate name detected!")
            connection.close()
            return

    cursor.execute("""
    INSERT INTO customers (name, email, phone)
    VALUES (?, ?, ?)
    """, (name, email, phone))

    connection.commit()
    connection.close()

    print("Customer added successfully!")


name = input("Enter customer name: ")
email = input("Enter customer email: ")
phone = input("Enter customer phone: ")

add_customer(name, email, phone)