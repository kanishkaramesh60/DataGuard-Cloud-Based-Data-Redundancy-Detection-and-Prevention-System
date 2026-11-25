
from flask import Flask, render_template, request
import sqlite3
import re
from difflib import SequenceMatcher

app = Flask(__name__)


def calculate_similarity(name1, name2):
    return SequenceMatcher(
        None, name1.lower(), name2.lower()
    ).ratio()


def get_customers():
    connection = sqlite3.connect("redundancy.db")
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM customers")
    customers = cursor.fetchall()

    connection.close()
    return customers


def get_statistics(customers):

    total_customers = len(customers)

    unique_emails = len(set(
        customer[2].lower() for customer in customers
    ))

    duplicate_pairs = 0

    for i in range(len(customers)):
        for j in range(i + 1, len(customers)):

            customer1 = customers[i]
            customer2 = customers[j]

            name_score = calculate_similarity(
                customer1[1], customer2[1]
            )

            if (
                customer1[2].lower() == customer2[2].lower()
                or customer1[3] == customer2[3]
                or name_score >= 0.85
            ):
                duplicate_pairs += 1

    return {
        "total_customers": total_customers,
        "unique_emails": unique_emails,
        "duplicate_pairs": duplicate_pairs
    }


def show_home(message=""):

    customers = get_customers()
    statistics = get_statistics(customers)

    return render_template(
        "index.html",
        customers=customers,
        statistics=statistics,
        message=message
    )


@app.route("/")
def home():
    return show_home()


@app.route("/add_customer", methods=["POST"])
def add_customer():

    name = request.form["name"].strip()
    email = request.form["email"].strip()
    phone = request.form["phone"].strip()

    if not name:
        return show_home("Name cannot be empty!")

    pattern = r'^[a-z]+@[a-z]+\.[a-z]+$'

    if not re.match(pattern, email):
        return show_home("Invalid email address!")

    if not phone.isdigit() or len(phone) != 10:
        return show_home("Invalid phone number!")

    connection = sqlite3.connect("redundancy.db")
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM customers")
    records = cursor.fetchall()

    for record in records:

        existing_name = record[1]
        existing_email = record[2]
        existing_phone = record[3]

        similarity = calculate_similarity(name, existing_name)

        if email.lower() == existing_email.lower():
            connection.close()
            return show_home("Duplicate email detected!")

        elif phone == existing_phone:
            connection.close()
            return show_home("Duplicate phone number detected!")

        elif similarity >= 0.85:
            connection.close()
            return show_home("Possible duplicate name detected!")

    cursor.execute("""
        INSERT INTO customers (name, email, phone)
        VALUES (?, ?, ?)
    """, (name, email, phone))

    connection.commit()
    connection.close()

    return show_home("Customer added successfully!")


if __name__ == "__main__":
    app.run(debug=True)
