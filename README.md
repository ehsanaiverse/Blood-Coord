# Blood-Coord

A blood donor and requester matching platform. Donors and requesters register
with their phone numbers, requesters post blood requests, and donors are
matched by blood-group compatibility and donation cooldown. Both sides can
then talk through in-app chat without exposing their phone numbers.

The backend is a FastAPI service backed by SQLAlchemy, with JWT authentication,
CSRF protection, and rate limiting on the auth endpoints. The frontend is a
React and TypeScript single-page app built with Vite. PostgreSQL is used in
the Docker setup, while SQLite works out of the box for local development.

## Features

- Donor and requester registration, login, phone verification, and password reset
- Donor profiles with availability and eligibility status
- Blood request creation and lifecycle management
- Matching by blood-group compatibility, eligibility, and a 120-day donation cooldown
- Donation offers with accept, reject, and complete flows
- One-to-one chat between matched donors and requesters
- In-app notifications for new requests and updates

## Running locally

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # set SECRET_KEY and REFRESH_SECRET_KEY
uvicorn app.main:app --reload
```

The API runs at http://127.0.0.1:8000, with interactive docs at
http://127.0.0.1:8000/docs and a health check at `/health`.

Verification codes are delivered by SMS and are never returned by the API.
By default `SMS_PROVIDER=console`, which only writes the code to the backend
log for local development. To send real SMS messages, set
`SMS_PROVIDER=sendpk` with `SENDPK_API_KEY` in `backend/.env` (SendPK,
a Pakistani provider; sender defaults to the OTP short code `8584`), or
`SMS_PROVIDER=twilio` together with `TWILIO_ACCOUNT_SID`,
`TWILIO_AUTH_TOKEN`, and `TWILIO_FROM_NUMBER` (note: Twilio free trials
are unavailable in Pakistan).

Run the backend tests with:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

The app runs at http://localhost:5173 and proxies API calls to the backend
on port 8000.

### Docker Compose

```bash
export SECRET_KEY="a-long-random-secret"
export REFRESH_SECRET_KEY="a-different-long-random-secret"
docker compose up --build
```

This starts PostgreSQL, the backend on port 8000, and the frontend on
http://localhost:3000. Both secret keys are required; Compose refuses to
start without them.

## Branch model

`main` is the production branch and `dev` is where new work happens. Changes
are made on `dev` (or a short-lived branch from it) and merged into `main`
through a pull request once CI is green. CI runs the backend test suite and
the frontend production build on every push and pull request to `dev` and
`main`.

## Authors

Co-built by [Ehsan Ullah](https://github.com/ehsanaiverse) and
[Mouzan Raza](https://github.com/Dev-with-Mouzan).
