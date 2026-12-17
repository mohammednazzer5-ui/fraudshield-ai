from db import db
from security import hash_password
from getpass import getpass

email = input("Enter account email: ").strip().lower()

password = getpass("Enter new password: ")
confirm = getpass("Confirm new password: ")

if password != confirm:
    raise SystemExit("Passwords do not match.")

if len(password) < 14:
    raise SystemExit("Use at least 14 characters.")

with db() as d:
    user = d.one(
        "SELECT id FROM users WHERE email=?",
        (email,)
    )

    if not user:
        raise SystemExit("Account not found.")

    d.execute(
        "UPDATE users SET password=? WHERE email=?",
        (hash_password(password), email)
    )

    d.execute(
        "DELETE FROM sessions WHERE user_id=?",
        (user["id"],)
    )

print("SUCCESS: Password updated.")