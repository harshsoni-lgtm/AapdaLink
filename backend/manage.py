"""Create a staff account: python manage.py you@example.com officer"""
import sys, getpass
from main import Creds, hash_pw
from db import Session, User

email, role = sys.argv[1], sys.argv[2]
assert role in ("admin", "officer", "field", "rescue"), "unknown role"
c = Creds(email=email, password=getpass.getpass("Password (8+ chars): "))
with Session() as s:
    s.add(User(email=c.email.lower(), password=hash_pw(c.password), role=role))
    s.commit()
print("Created", role)
