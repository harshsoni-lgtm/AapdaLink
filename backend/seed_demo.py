"""Load simulated demo data:  python seed_demo.py     Remove it:  python seed_demo.py --remove"""
import sys, getpass
from datetime import timedelta
from sqlalchemy import delete, select, or_
from main import hash_pw, now
from db import Session, User, Incident, AuditLog, Alert, AlertAck, Shelter, Team, Assignment

ACCOUNTS = {"community": "demo-citizen@example.com", "officer": "demo-officer@example.com", "rescue": "demo-rescue@example.com"}
PLACES = [  # category, village, district, lat, lon, severity, status
    ("landslide", "Demo site near Sohra", "East Khasi Hills", 25.28, 91.72, 4, "verified"),
    ("flood", "Demo site near Guwahati", "Kamrup Metropolitan", 26.14, 91.74, 3, "verified"),
    ("road_block", "Demo site near Itanagar", "Papum Pare", 27.08, 93.61, 2, "pending"),
    ("slope_crack", "Demo site near Gangtok", "Gangtok", 27.33, 88.61, 3, "pending"),
    ("rockfall", "Demo site near Aizawl", "Aizawl", 23.73, 92.72, 2, "verified"),
]

def remove(s):
    ids = {r: s.scalar(select(User.id).where(User.email == e)) for r, e in ACCOUNTS.items()}
    incidents = select(Incident.id).where(Incident.reporter_id == ids["community"])
    teams = select(Team.id).where(Team.leader_id == ids["rescue"])
    alerts = select(Alert.id).where(Alert.created_by == ids["officer"])
    s.execute(delete(Assignment).where(or_(Assignment.incident_id.in_(incidents), Assignment.team_id.in_(teams))))
    s.execute(delete(AuditLog).where(AuditLog.incident_id.in_(incidents)))
    s.execute(delete(Incident).where(Incident.reporter_id == ids["community"]))
    s.execute(delete(Team).where(Team.leader_id == ids["rescue"]))
    s.execute(delete(AlertAck).where(AlertAck.alert_id.in_(alerts)))
    s.execute(delete(Alert).where(Alert.created_by == ids["officer"]))
    s.execute(delete(Shelter).where(Shelter.name.startswith("[DEMO]")))

def load(s, password):
    users = {}
    for role, email in ACCOUNTS.items():
        u = s.scalar(select(User).where(User.email == email)) or User(email=email)
        u.role, u.password = role, hash_pw(password)
        s.add(u); users[role] = u
    s.flush()
    for n, (cat, village, district, lat, lon, sev, status) in enumerate(PLACES):
        s.add(Incident(reporter_id=users["community"].id, client_id=f"demo-{n:04}", category=cat,
                       description=f"[SIMULATED] {cat.replace('_', ' ')} report for demonstration",
                       village=village, district=district, lat=lat, lon=lon, severity=sev, status=status))
        s.add(Shelter(name=f"[DEMO] Shelter, {district}", contact="", lat=lat + 0.02, lon=lon + 0.02, capacity=100, occupancy=n * 20))
    s.add(Alert(created_by=users["officer"].id, district="East Khasi Hills", level="warning",
                title_en="[DEMO] Landslide warning", message_en="Simulated alert. Stay away from steep slopes.",
                title_hi="[DEMO] भूस्खलन चेतावनी", message_hi="यह अभ्यास संदेश है। खड़ी ढलानों से दूर रहें।",
                expires_at=now() + timedelta(days=7)))
    for name in ("[DEMO] Alpha Team", "[DEMO] Bravo Team"):
        s.add(Team(name=name, contact="", leader_id=users["rescue"].id))

if __name__ == "__main__":
    pw = None
    if "--remove" not in sys.argv:
        pw = getpass.getpass("Choose a password for the demo accounts (8+ chars): ")
        if len(pw) < 8:
            sys.exit("Password too short")
    with Session() as s:
        remove(s)
        if pw:
            load(s, pw)
        s.commit()
    print("Demo data loaded" if pw else "Demo data removed")
