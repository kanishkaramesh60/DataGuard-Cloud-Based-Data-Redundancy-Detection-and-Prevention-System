import sqlite3
from difflib import SequenceMatcher

def calculate_similarity(value1, value2):
    return SequenceMatcher(None, value1.lower(), value2.lower()).ratio()


def check_similar_customer(name, phone):

    connection = sqlite3.connect("redundancy.db")
    cursor = connection.cursor()

    cursor.execute("SELECT name, phone FROM customers")
    records = cursor.fetchall()

    for record in records:

        existing_name = record[0]
        existing_phone = record[1]

        name_score = calculate_similarity(name, existing_name)

        if name_score >= 0.85 or phone == existing_phone:
            print("Possible duplicate detected!")
            print("Existing customer:", existing_name)
            connection.close()
            return

    print("No similar customer found.")
    connection.close()


name = input("Enter customer name: ")
phone = input("Enter customer phone: ")

check_similar_customer(name, phone)