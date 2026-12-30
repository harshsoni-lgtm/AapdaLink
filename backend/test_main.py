import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
if os.path.exists("test.db"): os.remove("test.db")
from fastapi.testclient import TestClient
from main import app
from db import Session, User

c = TestClient(app)

def auth(email, role=None):
    creds = {"email": email, "password": "test-pass-123"}
    assert c.post("/api/auth/register", json=creds).status_code == 201
    if role:
        with Session() as s:
            s.query(User).filter_by(email=email).update({"role": role}); s.commit()
    return {"Authorization": "Bearer " + c.post("/api/auth/login", json=creds).json()["access_token"]}

def test_report_and_verify():
    user, other, officer = auth("a@example.com"), auth("b@example.com"), auth("o@example.com", "officer")
    r = dict(client_id="device-0001", category="landslide", description="Slope failure (simulated)",
             village="Demo village", district="East Khasi Hills", lat=25.57, lon=91.88, severity=3)
    first = c.post("/api/incidents", json=r, headers=user).json()
    assert c.post("/api/incidents", json=r, headers=user).json()["id"] == first["id"]
    second = c.post("/api/incidents", json={**r, "client_id": "device-0002"}, headers=other).json()
    assert second["duplicate_of"] == first["id"]
    url = f"/api/incidents/{first['id']}/verify"
    assert c.post(url, json={"status": "verified"}, headers=user).status_code == 403
    assert c.post(url, json={"status": "verified"}, headers=officer).json()["status"] == "verified"
    assert len(c.get("/api/incidents", headers=other).json()) == 1
    assert c.post("/api/incidents", json={**r, "lat": 200}, headers=user).status_code == 422

def test_risk_is_staff_only_and_explained():
    user, officer = auth("r@example.com"), auth("r2@example.com", "officer")
    assert c.get("/api/risk/assessments", headers=user).status_code == 403
    data = c.get("/api/risk/assessments", headers=officer).json()
    assert data and all(len(a["reasons"]) == 3 for a in data.values())

def test_alerts_target_district_and_count_acks():
    user, officer = auth("al@example.com"), auth("al2@example.com", "officer")
    a = dict(district="Demo District", level="warning", title_en="Demo alert", message_en="Simulated warning", hours_valid=1)
    assert c.post("/api/alerts", json=a, headers=user).status_code == 403
    aid = c.post("/api/alerts", json=a, headers=officer).json()["id"]
    assert c.get("/api/alerts?district=elsewhere", headers=user).json() == []
    assert c.get("/api/alerts?district=demo district", headers=user).json()[0]["id"] == aid
    for _ in range(2):
        assert c.post(f"/api/alerts/{aid}/acknowledge", headers=user).status_code == 200
    assert c.get("/api/alerts", headers=officer).json()[0]["ack_count"] == 1

def test_shelter_permissions_and_capacity():
    user, officer = auth("s@example.com"), auth("s2@example.com", "officer")
    d = dict(name="Demo shelter", lat=25.57, lon=91.88, capacity=10)
    assert c.post("/api/evacuation/shelters", json=d, headers=user).status_code == 403
    sid = c.post("/api/evacuation/shelters", json=d, headers=officer).json()["id"]
    url = f"/api/evacuation/shelters/{sid}/occupancy"
    assert c.post(url, json={"occupancy": 11}, headers=officer).status_code == 422
    assert c.post(url, json={"occupancy": 4}, headers=officer).status_code == 200
    assert c.get("/api/evacuation/shelters", headers=user).json()[0]["occupancy"] == 4

def test_rescue_workflow():
    officer, team, stranger = auth("t1@example.com", "officer"), auth("t2@example.com", "rescue"), auth("t3@example.com", "rescue")
    r = dict(client_id="device-rescue", category="flood", description="Simulated flood", village="Demo",
             district="Demo", lat=26.1, lon=91.7, severity=2)
    iid = c.post("/api/incidents", json=r, headers=officer).json()["id"]
    c.post("/api/rescue/teams", json={"name": "Demo team", "leader_email": "t2@example.com"}, headers=officer)
    tid = c.get("/api/rescue/teams", headers=officer).json()[0]["id"]
    job = {"incident_id": iid, "team_id": tid}
    assert c.post("/api/rescue/assign", json=job, headers=officer).status_code == 422
    c.post(f"/api/incidents/{iid}/verify", json={"status": "verified"}, headers=officer)
    assert c.post("/api/rescue/assign", json=job, headers=officer).status_code == 201
    assert c.post("/api/rescue/assign", json=job, headers=officer).status_code == 409
    assert c.get("/api/rescue/operations", headers=stranger).json() == []
    aid = c.get("/api/rescue/operations", headers=team).json()[0]["id"]
    url = f"/api/rescue/assignments/{aid}/advance"
    assert c.post(url, json={}, headers=stranger).status_code == 404
    assert [c.post(url, headers=team).json()["status"] for _ in range(3)] == ["dispatched", "on_site", "completed"]

# The suite signs in more than 10 times a minute, so reset the login rate limit between tests
import pytest
import main

@pytest.fixture(autouse=True)
def reset_rate_limit():
    main.attempts.clear()
