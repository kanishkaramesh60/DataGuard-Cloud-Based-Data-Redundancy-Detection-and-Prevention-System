import sqlite3
from difflib import SequenceMatcher


def calculate_similarity(value1, value2):
    return SequenceMatcher(
        None, value1.lower(), value2.lower()
    ).ratio()


connection = sqlite3.connect("redundancy.db")
cursor = connection.cursor()

cursor.execute("SELECT id, name, email, phone FROM customers")
customers = cursor.fetchall()

connection.close()

print("\nCUSTOMER DUPLICATE REPORT")
print("-------------------------")

found = False

for i in range(len(customers)):
    for j in range(i + 1, len(customers)):

        customer1 = customers[i]
        customer2 = customers[j]

        name_score = calculate_similarity(
            customer1[1], customer2[1]
        )

        if customer1[3] == customer2[3] or name_score >= 0.85:

            print("\nPossible duplicate:")
            print("Customer 1:", customer1)
            print("Customer 2:", customer2)

            found = True

if not found:
    print("No possible duplicates found.")