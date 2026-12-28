<div align="center">

<img src="./.github/assets/banner.svg" alt="BloodCoord — Blood Response Desk" width="100%" />

<br />

[![CI/CD](https://github.com/Dev-with-Mouzan/Blood-Coord/actions/workflows/ci-cd.yml/badge.svg?branch=main)](https://github.com/Dev-with-Mouzan/Blood-Coord/actions/workflows/ci-cd.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Render](https://img.shields.io/badge/Deploy-Render-46E3B7?logo=render&logoColor=black)](https://render.com/)

</div>

<br />

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started (Local Development)](#getting-started-local-development)
- [Running with Docker](#running-with-docker)
- [Database Migrations](#database-migrations)
- [Testing](#testing)
- [CI/CD & Deployment](#cicd--deployment)
- [Documentation](#documentation)

---

## Overview

**BloodCoord** is a role-based blood donation coordination platform that connects **verified blood donors** with **requesters** in real time — without exposing personal phone numbers.

Built with **FastAPI**, **React 19**, **TypeScript**, and **PostgreSQL**, and deployed as a single container on **Render**. Users sign up as either a donor or a requester, verify their email with a one-time code, and coordinate donations entirely inside the platform.

| Role | Capabilities |
|------|--------------|
| **Donor** | Manage availability/readiness, respond to matched blood requests, view donation history and cooldown status, receive notifications, chat with requesters |
| **Requester** | Create and manage blood requests, match with compatible donors, track request lifecycle and connection status, chat with donors |

---

## Key Features

- **Role-based authentication** — Separate donor and requester accounts, JWT access + refresh tokens, CSRF protection and HTTP-only cookies.
- **Email OTP verification & password reset** — Signup email verification, cross-role account lookup for forgot-password, and automatic OTP delivery via SMTP, Brevo, or Resend (terminal fallback in development).
- **Strong password policy** — Minimum complexity rules plus cross-role password uniqueness (the same email can belong to a donor and a requester only with *different* passwords).
- **Email-keyed rate limiting** — Limits on login and OTP endpoints keyed by email (not IP) to resist multi-IP bot attacks, backed by Upstash Redis or a local file fallback.
- **Smart matching & cooldown** — Blood-group compatible donor matching with donation cooldown enforcement and resend rules.
- **Donation history & records** — Automatic donation records on fulfillment, resilient even if the requester later deletes their account.
- **Private in-app messaging & notifications** — Direct communication between matched donors and requesters; phone numbers and contact details are never exposed.
- **Privacy-first identifiers** — Users are referenced externally by `public_id` (UUID), never by internal database IDs.
- **Account lifecycle** — Profile management and OTP-verified account deletion.

---

## Tech Stack

| Layer | Technologies |
|-------|--------------|
| **Frontend** | React 19, TypeScript 5, Vite 6, Tailwind CSS 4, React Router 7, Motion, Phosphor Icons |
| **Backend** | FastAPI, SQLAlchemy 2, Pydantic v2, Uvicorn, PyJWT, Passlib + bcrypt |
| **Database** | PostgreSQL (production), SQLite (local development / tests), Alembic migrations |
| **Caching / Rate Limiting** | Upstash Redis (REST) or Redis (TCP) with local file-backed fallback |
| **Email** | SMTP, Brevo API, Resend API |
| **DevOps & Hosting** | Docker (multi-stage), GitHub Actions (CI/CD), Render, Neon PostgreSQL |

---

## Project Structure

```text
Blood-Coord/
├── .github/
│   ├── assets/                    # Logo, README banner and brand assets
│   └── workflows/
│       └── ci-cd.yml              # GitHub Actions CI/CD pipeline
├── backend/
│   ├── alembic/                   # Database migration scripts
│   ├── app/
│   │   ├── api/v1/endpoints/       # Auth, requester-auth, donors, requests, chat...
│   │   ├── core/                  # Config, database, security, Redis client, email
│   │   ├── crud/                  # Database operations (accounts, donors, etc.)
│   │   ├── models/                # SQLAlchemy ORM models
│   │   ├── schemas/               # Pydantic request/response schemas
│   │   ├── services/              # Matching engine and business logic
│   │   └── main.py                # FastAPI application entry point
│   ├── tests/                     # Integration & unit tests (unittest)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── components/                # Shared UI components (navbar, popups, etc.)
│   ├── lib/                       # Auth API client and utilities
│   ├── src/
│   │   ├── pages/                 # Route pages (donor & requester dashboards, auth...)
│   │   └── App.tsx                # Router and role-based protected routes
│   ├── package.json
│   └── vite.config.ts             # Vite config with /api proxy to backend
├── Dockerfile                     # Multi-stage build: React → FastAPI static
├── docker-compose.yml             # Local Postgres + backend + frontend stack
├── render.yaml                    # Render Blueprint configuration
├── DESIGN.md                      # Design system tokens and guidelines
└── PRODUCT.md                     # Product vision, users and principles
```

---

## Getting Started (Local Development)

### Prerequisites

- **Python 3.12+**
- **Node.js 20+** and npm
- **PostgreSQL 16** (optional for local dev — SQLite works out of the box)

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell): .venv\Scripts\activate
# macOS / Linux:        source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Configure at minimum in `.env`:

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes | `postgresql://user:password@localhost:5432/bloodbank` or `sqlite:///./bloodcoord.db` |
| `SECRET_KEY` | Yes | Random secret for signing access tokens |
| `REFRESH_SECRET_KEY` | Yes | Different random secret for refresh tokens |
| `SMTP_HOST` / `SMTP_USERNAME` / `SMTP_PASSWORD` | No | Leave empty in dev to print OTP codes directly in the terminal |
| `UPSTASH_REDIS_REST_URL` / `UPSTASH_REDIS_REST_TOKEN` | No | Optional; enables Redis-backed rate limits and token blacklist |

Run the API server:

```bash
uvicorn app.main:app --reload
```

- API base URL: `http://localhost:8000`
- Interactive API docs (Swagger UI): `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 2. Frontend (React + Vite)

In a new terminal:

```bash
cd frontend
npm ci
npm run dev
```

Vite runs on `http://localhost:5173` and proxies `/api` and `/health` to `VITE_API_URL` (defaults to `http://localhost:8000` in `vite.config.ts`). If you serve the frontend from a different origin, add it to `CORS_ORIGINS` in `backend/.env`.

---

## Running with Docker

### Single all-in-one container (same setup used on Render)

Builds the React app and serves the static files directly from FastAPI on port `8000`:

```bash
docker build -t bloodcoord .
docker run --rm -p 8000:8000 \
  -e DATABASE_URL="sqlite:///./bloodcoord.db" \
  -e SECRET_KEY="replace-with-random-secret" \
  -e REFRESH_SECRET_KEY="replace-with-another-random-secret" \
  bloodcoord
```

Open `http://localhost:8000`.

### Full stack with Docker Compose (Postgres + Backend + Frontend)

```bash
docker compose up --build
```

- Backend: `http://localhost:8000`
- Frontend: `http://localhost:3000`
- PostgreSQL: `localhost:5432`

---

## Database Migrations

On startup, the app ensures tables exist via `Base.metadata.create_all(bind=engine)`. Alembic is also included for schema versioning:

```bash
cd backend

# Create a new migration
alembic revision --autogenerate -m "describe change"

# Apply migrations
alembic upgrade head
```

Make sure `DATABASE_URL` in your environment points to the target database before running Alembic.

---

## Testing

Backend tests use a temporary SQLite database and never touch live Upstash Redis or production databases:

```bash
cd backend
python -m unittest discover -s tests -v
```

Frontend type-check and production build:

```bash
cd frontend
npm run lint
npm run build
```

---

## CI/CD & Deployment

GitHub Actions workflow: [`.github/workflows/ci-cd.yml`](./.github/workflows/ci-cd.yml)

| Event | Backend tests | Frontend typecheck & build | Docker build | Render deploy |
|-------|:---:|:---:|:---:|:---:|
| Pull request targeting `main` | ✅ | ✅ | ✅ | ⏭️ skipped |
| Push to `main` | ✅ | ✅ | ✅ | ✅ runs after all CI checks pass |
| Push to other branches | — | — | — | — |

### One-time deploy configuration

1. In **Render Dashboard** → `bloodcoord` service → **Settings → Deploy Hooks → Create Deploy Hook** (branch `main`), copy the generated URL.
2. In **GitHub** → repository **Settings → Secrets and variables → Actions → New repository secret**:
   - **Name:** `RENDER_DEPLOY_HOOK_URL`
   - **Value:** the deploy hook URL from step 1.

> **Recommended for strict CI-gated deployments**
> - In **Render → Settings → Build & Deploy**, turn **Auto-Deploy OFF** so pushes to `main` only deploy after GitHub Actions passes.
> - In **GitHub → Settings → Branches**, protect `main` with **Require status checks to pass before merging** (`Backend tests`, `Frontend typecheck & build`, `Production Docker build`).

---

## Documentation

- [`.github/workflows/ci-cd.yml`](./.github/workflows/ci-cd.yml) — CI/CD pipeline definition
- [`render.yaml`](./render.yaml) — Render Blueprint environment variables and service config
- [`PRODUCT.md`](./PRODUCT.md) — Product purpose, positioning and principles
- [`DESIGN.md`](./DESIGN.md) — Design system, palette and component guidelines
- [`backend/.env.example`](./backend/.env.example) — Backend environment variable template
