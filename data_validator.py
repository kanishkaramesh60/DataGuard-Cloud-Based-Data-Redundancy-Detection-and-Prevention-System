"""CLI utility to validate customer input fields."""

from redundancy_engine import validate_customer_input


def validate_customer(name, email, phone):
    """Validate name, email, and phone using the shared validation engine."""
    is_valid, _errors, _cleaned, message = validate_customer_input(
        name, email, phone
    )
    return is_valid, message


if __name__ == "__main__":
    name = input("Enter name: ")
    email = input("Enter email: ")
    phone = input("Enter phone: ")

    valid, message = validate_customer(name, email, phone)
    print(message)
