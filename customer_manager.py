"""CLI utility to validate, check redundancy, and add a customer record."""

from redundancy_engine import init_db, submit_customer


def add_customer(name, email, phone):
    """Submit a customer record using the shared redundancy-prevention engine."""
    init_db()
    result = submit_customer(name, email, phone)
    print(result["message"])
    return result


if __name__ == "__main__":
    name = input("Enter customer name: ")
    email = input("Enter customer email: ")
    phone = input("Enter customer phone: ")
    add_customer(name, email, phone)
