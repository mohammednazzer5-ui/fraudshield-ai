"""Create 2 isolated tenants and an admin, with unique random local credentials."""
import secrets
from db import db, init_db
from security import uid,hash_password
from engine import DEFAULT_RULES

def create_tenant(d,name,email,password):
    company=uid()
    d.execute("INSERT INTO companies VALUES (?,?)",(company,name))
    d.execute("INSERT INTO users VALUES (?,?,?,?,?)",(uid(),company,email,hash_password(password),"analyst"))
    for f,t,w in DEFAULT_RULES:
        d.execute("INSERT INTO rules VALUES (?,?,?,?,?,?)",(uid(),company,f,t,w,1))
    return company

def seed():
    init_db()
    with db() as d:
        if d.one("SELECT id FROM users LIMIT 1"):
            print("Database already initialized. No accounts changed.")
            return
        for name,email in [("Northstar Commerce","analyst@northstar.test"),("Harbor Retail","analyst@harbor.test")]:
            pw=secrets.token_urlsafe(18)
            create_tenant(d,name,email,pw)
            print(f"{name}: {email} | {pw}")
        pw=secrets.token_urlsafe(18)
        d.execute("INSERT INTO users VALUES (?,?,?,?,?)",(uid(),None,"admin@fraudshield.test",hash_password(pw),"admin"))
        print(f"Platform admin: admin@fraudshield.test | {pw}")
    print("Keep these demo passwords private. They are printed only once.")
if __name__=="__main__": seed()
