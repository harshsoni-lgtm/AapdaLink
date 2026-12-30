# AapdaLink
Connecting Intelligence, Communities and Emergency Response. Demonstration build, not an official warning system.

## Run (Windows PowerShell, Python 3.10+)
    cd backend
    py -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    $env:SECRET_KEY = (.\.venv\Scripts\python -c "import secrets;print(secrets.token_hex(32))")
    .\.venv\Scripts\python manage.py officer@example.com officer
    .\.venv\Scripts\python -m uvicorn main:app --reload
API docs: http://127.0.0.1:8000/docs. Tests: `.\.venv\Scripts\python -m pytest`
PostgreSQL: set DATABASE_URL to postgresql+psycopg://user:pass@host/db

## Architecture
    React (Vite, Leaflet, IndexedDB) -> FastAPI (JWT, roles) -> PostgreSQL / SQLite
                                          |-> risk engine, routing and notification adapters

Planned folders: backend/ (routers per module), frontend/src/ (pages, components, api, offline).

## Data relationships
User 1-n Incident 1-n (Image, Verification, RiskAssessment, AuditLog); District 1-n Village;
Alert 1-n Recipient 1-1 Acknowledgement; Incident 1-n RescueAssignment n-1 Team 1-n Member;
Shelter 1-n Occupancy; Road 1-n Condition; Resource 1-n Transaction.

## API plan
/api/auth, /incidents (done in part); /risk, /alerts, /evacuation, /roads, /rescue, /resources (planned).

## Pages
Public (landing, login, report, map, alerts, evacuation, help), admin command centre, field, rescue team.

## Sequence
1. Reporting backend (this) 2. React shell, themes, report form, verification 3. Offline sync
4. Risk 5. Alerts 6. Evacuation 7. Rescue and resources 8. Dashboard, landing, deployment

## Risks
- No validated landslide dataset yet, so risk scoring starts rule-based and labelled as such.
- Public OSRM demo routing has usage limits and knows nothing about new blockages.
- SMS in India needs a provider account and DLT registration; simulate until then.
- Free hosting can sleep, which delays first requests.
- Not yet built: refresh tokens, migrations, image upload. Login rate limit is per process.
