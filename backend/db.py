import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

URL = os.getenv("DATABASE_URL", "sqlite:///./aapdalink.db")
engine = create_engine(URL, connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})
Session = sessionmaker(engine, expire_on_commit=False)
now = lambda: datetime.now(timezone.utc).replace(tzinfo=None)

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password: Mapped[str]
    role: Mapped[str] = mapped_column(default="community")

class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (UniqueConstraint("reporter_id", "client_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    client_id: Mapped[str]  # set by the device, so offline retries don't duplicate
    category: Mapped[str] = mapped_column(index=True)
    description: Mapped[str]
    village: Mapped[str]
    district: Mapped[str] = mapped_column(index=True)
    lat: Mapped[float]
    lon: Mapped[float]
    severity: Mapped[int]
    status: Mapped[str] = mapped_column(default="pending", index=True)
    duplicate_of: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(default=now, index=True)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    change: Mapped[str]
    at: Mapped[datetime] = mapped_column(default=now)

class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    district: Mapped[str] = mapped_column(index=True)
    level: Mapped[str]
    title_en: Mapped[str]
    message_en: Mapped[str]
    title_hi: Mapped[str]
    message_hi: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=now)
    expires_at: Mapped[datetime] = mapped_column(index=True)

class AlertAck(Base):
    __tablename__ = "alert_acknowledgements"
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    at: Mapped[datetime] = mapped_column(default=now)

class Shelter(Base):
    __tablename__ = "shelters"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    contact: Mapped[str]
    lat: Mapped[float]
    lon: Mapped[float]
    capacity: Mapped[int]
    occupancy: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(default=now)

class Team(Base):
    __tablename__ = "rescue_teams"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    contact: Mapped[str]
    leader_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

class Assignment(Base):
    __tablename__ = "rescue_assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("rescue_teams.id"), index=True)
    status: Mapped[str] = mapped_column(default="assigned")
    updated_at: Mapped[datetime] = mapped_column(default=now)
