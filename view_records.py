import sqlite3

connection=sqlite3.connect("redundancy.db")

cursor=connection.cursor()

cursor.execute("SELECT * FROM CUSTOMERS")

records=cursor.fetchall()

for record in records:
	print(record)

connection.close()