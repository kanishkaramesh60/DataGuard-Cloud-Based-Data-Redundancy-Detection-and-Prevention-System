import sqlite3

def check_duplicate(email):
	
	connection=sqlite3.connect("redundancy.db")
	cursor=connection.cursor()

	cursor.execute(
		"SELECT * FROM CUSTOMERS WHERE EMAIL=?",
		(email,)
	)
	
	result=cursor.fetchone()

	connection.close()

	if result:
		return True
	else:
		return False

email=input("Enter customer email:")

if check_duplicate(email):
	print("Duplicate record detected!")
else:
	print("This is a new customer.")