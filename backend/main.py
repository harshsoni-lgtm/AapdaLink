import hashlib, hmac, math, os, secrets, time
from datetime import timedelta, datetime, timezone
from typing import Literal
import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func, select
from db import AuditLog, Base, Incident, Session, User, engine, now

Base.metadata.create_all(engine)
SECRET = os.getenv("SECRET_KEY") or secrets.token_hex(32)  # unset: logins reset on restart
STAFF = ("admin", "officer", "field")
app = FastAPI(title="AapdaLink API")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
                   allow_methods=["*"], allow_headers=["*"])
attempts: dict[str, list[float]] = {}

def db():
    with Session() as s:
        yield s

def hash_pw(pw: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + ":" + hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()

def current_user(cred=Depends(HTTPBearer()), s=Depends(db)) -> User:
    try:
        uid = int(jwt.decode(cred.credentials, SECRET, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    user = s.get(User, uid)
    if not user:
        raise HTTPException(401, "Unknown user")
    return user

def require(*roles):
    def check(u: User = Depends(current_user)):
        if u.role not in roles:
            raise HTTPException(403, "Not permitted for your role")
        return u
    return check

class Creds(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class Report(BaseModel):
    client_id: str = Field(min_length=8, max_length=64)
    category: Literal["landslide", "slope_crack", "soil_movement", "flood", "road_block",
                      "rockfall", "heavy_rain", "infrastructure", "missing_person", "other"]
    description: str = Field(min_length=5, max_length=2000)
    village: str = Field(min_length=1, max_length=100)
    district: str = Field(min_length=1, max_length=100)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    severity: int = Field(ge=1, le=4)

class ReportOut(Report):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    duplicate_of: int | None
    created_at: datetime

class Decision(BaseModel):
    status: Literal["under_review", "verified", "rejected", "resolved"]
    note: str = Field(default="", max_length=500)

@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/auth/register", status_code=201)
def register(c: Creds, s=Depends(db)):
    email = c.email.lower()
    if s.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    s.add(User(email=email, password=hash_pw(c.password)))  # public sign-up is community only
    s.commit()
    return {"email": email, "role": "community"}

@app.post("/api/auth/login")
def login(c: Creds, request: Request, s=Depends(db)):
    ip = request.client.host
    recent = [t for t in attempts.get(ip, []) if time.time() - t < 60]
    if len(recent) >= 10:
        raise HTTPException(429, "Too many attempts, wait a minute")
    attempts[ip] = recent + [time.time()]
    u = s.scalar(select(User).where(User.email == c.email.lower()))
    if not u or not hmac.compare_digest(u.password, hash_pw(c.password, bytes.fromhex(u.password.split(":")[0]))):
        raise HTTPException(401, "Wrong email or password")
    token = jwt.encode({"sub": str(u.id), "exp": datetime.now(timezone.utc) + timedelta(hours=8)}, SECRET, "HS256")
    return {"access_token": token, "role": u.role}

@app.get("/api/auth/me")
def me(u: User = Depends(current_user)):
    return {"email": u.email, "role": u.role}

def metres(a, b) -> float:
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    h = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(b.lon-a.lon)/2)**2
    return 12_742_000 * math.asin(math.sqrt(h))

@app.post("/api/incidents", response_model=ReportOut, status_code=201)
def create(r: Report, u: User = Depends(current_user), s=Depends(db)):
    old = s.scalar(select(Incident).where(Incident.reporter_id == u.id, Incident.client_id == r.client_id))
    if old:
        return old
    near = s.scalars(select(Incident).where(Incident.category == r.category, Incident.status != "rejected",
                                            Incident.created_at > now() - timedelta(hours=24)))
    dup = next((i.id for i in near if metres(i, r) < 500), None)  # flagged, never auto-rejected
    inc = Incident(**r.model_dump(), reporter_id=u.id, duplicate_of=dup)
    s.add(inc); s.flush()
    s.add(AuditLog(user_id=u.id, incident_id=inc.id, change="created"))
    s.commit()
    return inc

@app.get("/api/incidents", response_model=list[ReportOut])
def list_incidents(status: str | None = None, limit: int = 50, offset: int = 0,
                   u: User = Depends(current_user), s=Depends(db)):
    q = select(Incident).order_by(Incident.id.desc()).limit(min(max(limit, 1), 100)).offset(max(offset, 0))
    if u.role not in STAFF:
        q = q.where(Incident.reporter_id == u.id)
    if status:
        q = q.where(Incident.status == status)
    return s.scalars(q).all()

@app.post("/api/incidents/{iid}/verify", response_model=ReportOut)
def verify(iid: int, d: Decision, u: User = Depends(require(*STAFF)), s=Depends(db)):
    inc = s.get(Incident, iid)
    if not inc:
        raise HTTPException(404, "Incident not found")
    s.add(AuditLog(user_id=u.id, incident_id=iid, change=f"{inc.status} -> {d.status}: {d.note}"))
    inc.status = d.status
    s.commit()
    return inc

@app.get("/api/analytics/overview")
def overview(u: User = Depends(require("admin", "officer")), s=Depends(db)):
    def grouped(col):
        return dict(s.execute(select(col, func.count()).group_by(col)).all())
    return {"by_status": grouped(Incident.status), "by_category": grouped(Incident.category)}

WEIGHTS = {"landslide": 25, "flood": 25, "missing_person": 25, "slope_crack": 20, "soil_movement": 20,
           "rockfall": 15, "heavy_rain": 10, "infrastructure": 10, "road_block": 10, "other": 5}

@app.get("/api/risk/assessments")
def assessments(u: User = Depends(require(*STAFF)), s=Depends(db)):
    """Rule-based priority of reports. Not a hazard prediction."""
    rows = s.scalars(select(Incident).where(Incident.status.not_in(["rejected", "resolved"]))
                     .order_by(Incident.id.desc()).limit(500)).all()
    out = {}
    for i in rows:
        others = {j.reporter_id for j in rows if j.reporter_id != i.reporter_id and metres(i, j) < 2000
                  and abs((i.created_at - j.created_at).total_seconds()) < 72 * 3600}
        parts = [(i.severity * 12, f"reported severity {i.severity}/4"),
                 (WEIGHTS[i.category], "incident type"),
                 (min(len(others) * 9, 27), f"{len(others)} other reporter(s) within 2 km and 72 h")]
        score = sum(p for p, _ in parts)
        level = "Critical" if score >= 75 else "High" if score >= 55 else "Moderate" if score >= 35 else "Low"
        out[i.id] = {"level": level, "score": score, "reasons": [f"+{p} {why}" for p, why in parts]}
    return out

from db import Alert, AlertAck

class NewAlert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    district: str = Field(min_length=1, max_length=100)
    level: Literal["information", "advisory", "warning", "severe", "evacuate"]
    title_en: str = Field(min_length=3, max_length=150)
    message_en: str = Field(min_length=5, max_length=1000)
    title_hi: str = Field(default="", max_length=150)
    message_hi: str = Field(default="", max_length=1000)
    hours_valid: int = Field(ge=1, le=168)

@app.post("/api/alerts", status_code=201)
def create_alert(a: NewAlert, u: User = Depends(require("admin", "officer")), s=Depends(db)):
    alert = Alert(**a.model_dump(exclude={"hours_valid"}), created_by=u.id, expires_at=now() + timedelta(hours=a.hours_valid))
    s.add(alert); s.commit()
    return {"id": alert.id}

@app.get("/api/alerts")
def list_alerts(district: str = "", u: User = Depends(current_user), s=Depends(db)):
    rows = s.scalars(select(Alert).where(Alert.expires_at > now()).order_by(Alert.id.desc())).all()
    if u.role not in STAFF:
        rows = [a for a in rows if a.district.casefold() == district.strip().casefold()]
    out = []
    for a in rows:
        item = {c.name: getattr(a, c.name) for c in Alert.__table__.columns if c.name != "created_by"}
        item["acknowledged"] = s.get(AlertAck, (a.id, u.id)) is not None
        if u.role in STAFF:
            item["ack_count"] = s.scalar(select(func.count()).select_from(AlertAck).where(AlertAck.alert_id == a.id))
        out.append(item)
    return out

@app.post("/api/alerts/{aid}/acknowledge")
def acknowledge(aid: int, u: User = Depends(current_user), s=Depends(db)):
    if not s.get(Alert, aid):
        raise HTTPException(404, "Alert not found")
    if not s.get(AlertAck, (aid, u.id)):
        s.add(AlertAck(alert_id=aid, user_id=u.id)); s.commit()
    return {"acknowledged": True}

from db import Shelter

class NewShelter(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=150)
    contact: str = Field(default="", max_length=100)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    capacity: int = Field(ge=1, le=100000)

class Occupancy(BaseModel):
    occupancy: int = Field(ge=0)

@app.get("/api/evacuation/shelters")
def shelters(u: User = Depends(current_user), s=Depends(db)):
    return s.scalars(select(Shelter).order_by(Shelter.name)).all()

@app.post("/api/evacuation/shelters", status_code=201)
def add_shelter(d: NewShelter, u: User = Depends(require(*STAFF)), s=Depends(db)):
    shelter = Shelter(**d.model_dump())
    s.add(shelter); s.commit()
    return {"id": shelter.id}

@app.post("/api/evacuation/shelters/{sid}/occupancy")
def set_occupancy(sid: int, d: Occupancy, u: User = Depends(require(*STAFF)), s=Depends(db)):
    shelter = s.get(Shelter, sid)
    if not shelter:
        raise HTTPException(404, "Shelter not found")
    if d.occupancy > shelter.capacity:
        raise HTTPException(422, "Occupancy cannot exceed capacity")
    shelter.occupancy, shelter.updated_at = d.occupancy, now()
    s.commit()
    return {"ok": True}

from db import Team, Assignment

STEPS = {"assigned": "dispatched", "dispatched": "on_site", "on_site": "completed"}
OFFICERS = ("admin", "officer")

class NewTeam(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=100)
    contact: str = Field(default="", max_length=100)
    leader_email: EmailStr

class NewAssignment(BaseModel):
    incident_id: int
    team_id: int

def busy(s, **where):
    return s.scalar(select(Assignment).filter_by(**where).where(Assignment.status != "completed"))

@app.get("/api/rescue/teams")
def teams(u: User = Depends(require(*OFFICERS)), s=Depends(db)):
    return [{"id": t.id, "name": t.name, "contact": t.contact, "available": busy(s, team_id=t.id) is None}
            for t in s.scalars(select(Team).order_by(Team.name))]

@app.post("/api/rescue/teams", status_code=201)
def add_team(d: NewTeam, u: User = Depends(require(*OFFICERS)), s=Depends(db)):
    leader = s.scalar(select(User).where(User.email == d.leader_email.lower(), User.role == "rescue"))
    if not leader:
        raise HTTPException(422, "No rescue account with that email")
    if s.scalar(select(Team).where(Team.name == d.name)):
        raise HTTPException(409, "Team name already used")
    s.add(Team(name=d.name, contact=d.contact, leader_id=leader.id)); s.commit()
    return {"ok": True}

@app.post("/api/rescue/assign", status_code=201)
def assign(d: NewAssignment, u: User = Depends(require(*OFFICERS)), s=Depends(db)):
    inc = s.get(Incident, d.incident_id)
    if not inc or inc.status != "verified":
        raise HTTPException(422, "Incident must be verified first")
    if not s.get(Team, d.team_id):
        raise HTTPException(404, "Team not found")
    if busy(s, team_id=d.team_id):
        raise HTTPException(409, "Team is already on an operation")
    s.add(Assignment(**d.model_dump()))
    s.add(AuditLog(user_id=u.id, incident_id=inc.id, change=f"team {d.team_id} assigned"))
    s.commit()
    return {"ok": True}

@app.get("/api/rescue/operations")
def operations(u: User = Depends(require("admin", "officer", "rescue")), s=Depends(db)):
    q = select(Assignment, Team, Incident).join(Team, Assignment.team_id == Team.id).join(
        Incident, Assignment.incident_id == Incident.id).order_by(Assignment.id.desc())
    if u.role == "rescue":
        q = q.where(Team.leader_id == u.id)
    return [{"id": a.id, "status": a.status, "next": STEPS.get(a.status), "updated_at": a.updated_at, "team": t.name,
             "incident_id": i.id, "category": i.category, "description": i.description, "village": i.village,
             "district": i.district, "lat": i.lat, "lon": i.lon} for a, t, i in s.execute(q.limit(100))]

@app.post("/api/rescue/assignments/{aid}/advance")
def advance(aid: int, u: User = Depends(require("admin", "officer", "rescue")), s=Depends(db)):
    a = s.get(Assignment, aid)
    if not a or (u.role == "rescue" and s.get(Team, a.team_id).leader_id != u.id):
        raise HTTPException(404, "Assignment not found")
    if a.status not in STEPS:
        raise HTTPException(409, "Already completed")
    s.add(AuditLog(user_id=u.id, incident_id=a.incident_id, change=f"rescue {a.status} -> {STEPS[a.status]}"))
    a.status, a.updated_at = STEPS[a.status], now()
    s.commit()
    return {"status": a.status}
