import os
from db import db
from security import verify_password
from getpass import getpass

url = os.getenv("DATABASE_URL", "")
print("Database type:", url.split(":")[0])

with db() as d:
    users = d.all("SELECT email, role FROM users")

    print("\nRegistered accounts:")

    for user in users:
        print(user["email"], "-", user["role"])

    email = input("\nEnter your login email: ").strip().lower()
    password = getpass("Enter your existing password: ")

    user = d.one(
        "SELECT * FROM users WHERE email=?",
        (email,)
    )

    if not user:
        print("ERROR: Account not found.")
    elif verify_password(password, user["password"]):
        print("SUCCESS: Email and password are correct.")
    else:
        print("ERROR: Password verification failed.")