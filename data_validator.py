import re

def validate_customer(name,email,phone):
	
	if not name.strip():
		return False,"Name cannot be empty"

	email_pattern=r'^[a-z]+@[a-z]+\.[a-z]+$'

	if not re.match(email_pattern,email):
		return False,"Invalid email address"

	if not phone.isdigit() or len(phone)!=10:
		return False,"Phone number must contain exactly 10 digits"

	return True, "Customer data is valid"

name = input("Enter name: ")
email = input("Enter email: ")
phone = input("Enter phone: ")

valid, message = validate_customer(name, email, phone)

print(message)
