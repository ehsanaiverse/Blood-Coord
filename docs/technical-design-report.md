# Alfarid Blood Bank & Thalassemia Center — Development Report

**Technical Design and SDLC Documentation**

| Item | Detail |
|---|---|
| Document version | 1.0 (Draft for review) |
| Date | 31 October 2026 |
| Prepared by | Development team |
| Product | Blood donor–requester matching platform (web) |
| Scope of this report | Requirements, High-Level Design (HLD), Low-Level Design (LLD), Functional and Non-Functional Requirements, Deployment Plan, Phased Build Plan |

---

## Table of Contents

1. Introduction
2. Project Overview
3. SDLC Approach and Current Stage
4. Requirements
5. High-Level Design (HLD)
6. Low-Level Design (LLD)
7. Security Design
8. Testing Strategy
9. Deployment Plan
10. Phased Build Plan
11. Risks and Mitigations
12. Maintenance and Support
13. Open Questions for Stakeholders
14. Appendices

---

## 1. Introduction

### 1.1 Purpose

This document describes the design and development plan of the **Alfarid Blood Bank & Thalassemia Center** platform (hereafter "the Platform"). It records what the system does today, how it is built, how it will be deployed, and how the remaining work will be delivered in phases.

### 1.2 Scope

**In scope**

- Donor and requester registration, login, phone verification, and password reset.
- Donor profile management, including availability and eligibility status.
- Blood request creation and lifecycle management by requesters.
- Donor search and matching based on blood group compatibility, eligibility, and donation cooldown.
- Donor–requester interaction: donation offers, accept/reject/complete flows, and one-to-one chat.
- In-app notifications for donors and requesters.
- Containerised deployment with Docker Compose.

**Out of scope for this version**

- Real SMS delivery of verification codes (see Section 7 and Phase 2).
- Native mobile applications.
- Payments of any kind.
- Blood inventory management for the Center's own stock (proposed for a later phase).
- Administrator / verifier panel (proposed for a later phase).

### 1.3 Definitions and Abbreviations

| Term | Meaning |
|---|---|
| API | Application Programming Interface |
| HLD / LLD | High-Level Design / Low-Level Design |
| FR / NFR / BR | Functional Requirement / Non-Functional Requirement / Business Rule |
| JWT | JSON Web Token |
| OTP | One-Time Password (6-digit phone verification code) |
| CSRF | Cross-Site Request Forgery |
| SDLC | Software Development Life Cycle |
| SPA | Single-Page Application |
| ORM | Object-Relational Mapper |
| Donor | A person registered to give blood |
| Requester | A hospital, blood bank, or family that needs blood |
| Blood request | A requester's need for a specific blood group, number of units, and urgency |
| Donor request | An offer from a requester to a specific donor for a specific blood request |
| Thread | A one-to-one chat between one donor and one requester about one blood request |

### 1.4 References

- Source repository: backend (FastAPI), frontend (React + Vite), `docker-compose.yml`.
- Existing security-hardening plan: `docs/superpowers/plans/2026-09-17-backend-security-fixes.md`.
- Interactive API documentation: `/docs` (FastAPI Swagger UI) on the running backend.

---

## 2. Project Overview

### 2.1 Problem Statement

Patients, especially thalassemia patients who need regular transfusions, and hospitals often face urgent shortages of a specific blood group. Finding eligible donors of a compatible group quickly, and then coordinating with them, is slow and largely manual. The Platform digitises this search-and-coordinate process.

### 2.2 Goals and Success Criteria

| # | Goal | Measurable success criterion (proposed) |
|---|---|---|
| G1 | Let donors register and stay available | ≥ 90% of donor sign-ups complete phone verification within 24 hours |
| G2 | Let requesters find compatible donors fast | Donor search results returned in < 1 s for 95% of requests |
| G3 | Make urgent requests visible to donors | Donor notification created within 5 s of a request being sent |
| G4 | Coordinate donation safely | 100% of donor–requester conversations happen inside an authenticated, participant-only thread |
| G5 | Keep the system reliable and secure | 99.5% monthly availability; zero plaintext passwords; no verification code exposed to clients in production |

### 2.3 Stakeholders and User Roles

| Role | Description | Key actions |
|---|---|---|
| Donor | Individual willing to donate | Sign up, verify phone, set availability, view matching requests, accept/reject, chat, mark donation complete |
| Requester | Hospital, blood bank, or family needing blood | Sign up, verify phone, create blood requests, search donors, send donor requests, chat, update request status |
| Center staff (proposed) | Staff of Alfarid Blood Bank & Thalassemia Center | Verify donors and requests, monitor activity (not yet built) |
| Development team | Builds, deploys, and maintains the Platform | Development, testing, deployment, support |

### 2.4 Assumptions and Constraints

- Users are primarily in Pakistan; phone numbers are normalised to the **+92** international format.
- Accounts are identified by phone number. Each phone number can belong to only one donor or one requester account.
- The Platform complements, and does not replace, the existing blood supply system of the Center.
- Team size is small; the architecture is kept as a single backend service to limit operational overhead.
- Budget for third-party services (SMS gateway, cloud hosting) must be confirmed before Phase 2.

---

## 3. SDLC Approach and Current Stage

### 3.1 Life-Cycle Model

The project follows an **iterative, phase-gated model** (a practical blend of Agile and Waterfall). Each phase has entry criteria, deliverables, and exit criteria. Work inside a phase is done in short iterations, and each iteration produces a working, demonstrable increment.

```
 Requirements → Design → Implementation → Testing → Deployment → Maintenance
      ▲                                                              │
      └────────────── feedback from pilot and users ◄────────────────┘
```

| SDLC phase | Purpose | Main artefacts | Status |
|---|---|---|---|
| 1. Requirements | Understand the problem, users, and rules | This report, Section 4 | Complete (v1.0 draft) |
| 2. Design | Define architecture, data model, APIs | Sections 5–7 | Complete for current scope; will be refined |
| 3. Implementation | Write code | Backend, frontend, Docker files | Core MVP complete; hardening in progress |
| 4. Testing | Verify correctness, security, performance | Test suites, test reports | **Not started** (no automated test suite yet) |
| 5. Deployment | Release to staging and production | Compose files, env config, runbook | Local Docker setup complete; staging not yet defined |
| 6. Maintenance | Fix defects, improve, support users | Issue log, release notes | Ongoing from pilot onward |

### 3.2 Team Roles (RACI summary)

| Activity | Development team | Center management | Pilot users |
|---|---|---|---|
| Requirements sign-off | R | A | C |
| Design approval | R | C | I |
| Development | R/A | I | I |
| Testing and UAT | R | A | C |
| Deployment approval | R | A | I |
| Support after go-live | R/A | C | I |

*R = Responsible, A = Accountable, C = Consulted, I = Informed.*

---

## 4. Requirements

### 4.1 Functional Requirements

Status key: **Done** = implemented in the current codebase; **Partial** = implemented with known gaps; **Planned** = not yet implemented.

#### 4.1.1 Account and Authentication

| ID | Requirement | Status |
|---|---|---|
| FR-AUTH-01 | A donor can sign up with name, age, gender, blood group, phone number, address, and password. | Done |
| FR-AUTH-02 | A requester can sign up with name, phone number, address, and password. | Done |
| FR-AUTH-03 | A new account must verify its phone number with a 6-digit code before protected actions are allowed. | Partial (code is returned in API response; no SMS) |
| FR-AUTH-04 | A user can log in with phone number and password and receives an access token and a refresh token. | Done |
| FR-AUTH-05 | Tokens are role-scoped: donor tokens cannot access requester endpoints and vice versa. | Done |
| FR-AUTH-06 | A user can refresh the session with the refresh token, and log out. | Done |
| FR-AUTH-07 | A user can reset a forgotten password through a verification code sent to their phone. | Partial (same SMS gap as FR-AUTH-03) |
| FR-AUTH-08 | Passwords must be at least 8 characters with uppercase, lowercase, and a digit. | Done (enforced on reset; signup password rule to be confirmed on the client) |
| FR-AUTH-09 | Login and code-request endpoints are rate-limited per IP address. | Partial (file-backed fallback; Redis not in dependencies) |

#### 4.1.2 Donor Profile

| ID | Requirement | Status |
|---|---|---|
| FR-DON-01 | A donor can view their own profile. | Done |
| FR-DON-02 | A donor can update profile details (address, weight, health status, and similar fields). | Done |
| FR-DON-03 | A donor can switch "available to donate" on or off, and the change persists to the backend. | Done |
| FR-DON-04 | The system stores the donor's last donation date and eligibility flag. | Done |
| FR-DON-05 | A donor can see the blood requests that match their blood group (matching feed). | Done |

#### 4.1.3 Requester Profile

| ID | Requirement | Status |
|---|---|---|
| FR-REQ-01 | A requester can view and update their profile. | Done |
| FR-REQ-02 | A requester can see all of their own blood requests, paginated. | Done |

#### 4.1.4 Blood Requests

| ID | Requirement | Status |
|---|---|---|
| FR-BR-01 | A requester can create a blood request with blood type, hospital, address, units needed, urgency, and optional patient context. | Done |
| FR-BR-02 | Urgency is one of CRITICAL, URGENT, or NORMAL. | Done |
| FR-BR-03 | A requester can change a request's status to FULFILLED or CLOSED. | Done |
| FR-BR-04 | When a request is FULFILLED or CLOSED, a system message is posted to every chat thread of that request. | Done |
| FR-BR-05 | Only the owning requester can view, notify donors for, or change a blood request. | Done |

#### 4.1.5 Donor Search and Matching

| ID | Requirement | Status |
|---|---|---|
| FR-MAT-01 | A requester can list donors compatible with a request's blood type (see BR-02). | Done |
| FR-MAT-02 | Matching only returns donors who are eligible, marked available, and past the donation cooldown (see BR-03, BR-04). | Done |
| FR-MAT-03 | Results are ordered by address-keyword overlap with the request (a weak location signal). | Partial (keyword match, not geographic distance) |
| FR-MAT-04 | A requester can notify selected donors about a request. Only donors who already received a donor request for that blood request are notified. | Done |

#### 4.1.6 Donor–Requester Interaction

| ID | Requirement | Status |
|---|---|---|
| FR-DR-01 | A requester can send a donor request (offer) to a donor for a specific blood request. One offer per donor per request. | Done |
| FR-DR-02 | A donor can see incoming, accepted, and connected donor requests. | Done |
| FR-DR-03 | A donor can accept or reject an incoming donor request. | Done |
| FR-DR-04 | Accepting a donor request creates (or reuses) a chat thread between that donor and requester for that blood request. | Done |
| FR-DR-05 | A donor can mark an accepted donation as complete. This records the donation date, reduces the request's remaining units by one, and marks the request FULFILLED when units reach zero. | Done |

#### 4.1.7 Chat

| ID | Requirement | Status |
|---|---|---|
| FR-CHAT-01 | A donor or requester can open a thread for a blood request. | Done |
| FR-CHAT-02 | A donor or requester can list their threads. | Done |
| FR-CHAT-03 | A participant can send and read messages in a thread. Non-participants receive HTTP 403. | Done |
| FR-CHAT-04 | Messages are shown without exposing the other party's phone number. | Done |
| FR-CHAT-05 | The frontend shows messages with near-real-time updates. | Planned (currently request/response; push is not implemented) |

#### 4.1.8 Notifications

| ID | Requirement | Status |
|---|---|---|
| FR-NOT-01 | A donor or requester receives a notification when a new blood request or donor request is sent to them. | Done |
| FR-NOT-02 | A user receives a notification for each new chat message from the other party. | Done |
| FR-NOT-03 | A user can list notifications, see the unread count, mark one as read, and mark all as read. | Done |

#### 4.1.9 Administration (not yet built)

| ID | Requirement | Status |
|---|---|---|
| FR-ADM-01 | Center staff can review and verify donor and requester accounts. | Planned |
| FR-ADM-02 | Center staff can view and moderate blood requests. | Planned |
| FR-ADM-03 | Center staff can see usage reports (sign-ups, requests, fulfilment rate). | Planned |

### 4.2 Non-Functional Requirements

| ID | Category | Requirement | Target / measure |
|---|---|---|---|
| NFR-PERF-01 | Performance | Typical API response time for read endpoints | p95 < 300 ms at 100 concurrent users |
| NFR-PERF-02 | Performance | Donor search response time | p95 < 1 s |
| NFR-PERF-03 | Performance | Frontend first meaningful paint on a 4G mobile connection | < 3 s |
| NFR-AVL-01 | Availability | Monthly uptime of the production service | ≥ 99.5% |
| NFR-AVL-02 | Availability | Backend keeps working when a stale database connection is detected | Automatic reconnect (pool pre-ping and recycle are configured) |
| NFR-SEC-01 | Security | Passwords stored only as bcrypt hashes | Required, implemented |
| NFR-SEC-02 | Security | Auth tokens stored in httpOnly cookies, with a bearer-token option for API clients | Required, implemented |
| NFR-SEC-03 | Security | CSRF protection on all state-changing requests | Required, implemented (double-submit cookie) |
| NFR-SEC-04 | Security | Security response headers (nosniff, frame deny, HSTS, CSP, referrer policy) | Required, implemented |
| NFR-SEC-05 | Security | Request body size limit | 1 MB, implemented |
| NFR-SEC-06 | Security | Verification codes never returned to clients in production | Required, **not met** (Phase 2 item) |
| NFR-SEC-07 | Security | Token revocation survives server restarts and works across multiple workers | Required, **not met** (in-memory blacklist; Phase 2 item) |
| NFR-SEC-08 | Security | Secrets (JWT keys, database credentials) supplied from environment, never committed | Required, implemented for code; deployment defaults to be removed (Phase 2) |
| NFR-PRIV-01 | Privacy | Phone numbers and medical details visible only to the owning user and to a participant in an active request | Required, implemented for chat; to be audited for all endpoints |
| NFR-PRIV-02 | Privacy | Data retention and deletion policy for personal and health data | Required, to be defined with the Center (see Section 13) |
| NFR-MNT-01 | Maintainability | Backend follows layered structure (api → crud → models) and typed schemas | Required, implemented |
| NFR-MNT-02 | Maintainability | Schema changes managed by migrations, not by startup table creation | Required, **not met** (Alembic configured, no baseline revision yet) |
| NFR-TST-01 | Testability | Automated unit and integration tests for matching, state transitions, and auth | Required, **not met** (Phase 2) |
| NFR-PORT-01 | Portability | Runs with one command on any machine with Docker | Required, implemented via Docker Compose |
| NFR-USE-01 | Usability | Responsive design usable on phones | Required, implemented in the React UI |
| NFR-USE-02 | Usability | Interface language: English, with Urdu planned | English implemented; Urdu planned (Phase 4) |
| NFR-OBS-01 | Observability | Structured logs for auth, request and error events | Partial (standard logging; no central log store) |
| NFR-BKP-01 | Recoverability | Daily database backups with 14-day retention | Required, planned for staging/production |

### 4.3 Business Rules

| ID | Rule | Implementation reference |
|---|---|---|
| BR-01 | Donor and requester phone numbers are unique across the platform (per table). | Unique constraint on `phone_number` in `donors` and `requesters` |
| BR-02 | A donor of group X can give to the recipient groups listed in the compatibility table below. | `BLOOD_COMPATIBILITY` in `app/services/matching.py` |
| BR-03 | A donor is excluded from matching if not eligible or not marked available. | `eligible_status`, `available_to_donate` filters |
| BR-04 | A donor must have a last donation date at least **120 days** ago, or none at all. | `DONATION_COOLDOWN_DAYS = 120` |
| BR-05 | A donor request can exist only once per donor per blood request. | Unique constraint `uq_donor_blood_request` |
| BR-06 | Donation completion can happen only for an ACCEPTED donor request, and only while the blood request is PENDING. | Checks in `complete_donation` |
| BR-07 | Each completed donation reduces `units_needed` by one. When it reaches zero the request becomes FULFILLED. | Atomic `UPDATE` in `complete_donation` |
| BR-08 | Chat messages are allowed only between the donor and requester of a thread. | `_check_participant` in `chat.py` |
| BR-09 | Chat messages are capped at 100 characters in the notification preview. | `content[:100]` in `_create_message_notification` |
| BR-10 | Protected endpoints require a verified phone number. | `get_current_donor` / `get_current_requester` |

**Blood compatibility matrix used for matching (BR-02)**

| Recipient request group | Compatible donor groups |
|---|---|
| O− | O− |
| O+ | O−, O+ |
| A− | O−, A− |
| A+ | O−, O+, A−, A+ |
| B− | O−, B− |
| B+ | O−, O+, B−, B+ |
| AB− | O−, A−, B−, AB− |
| AB+ | All eight groups |

---

## 5. High-Level Design (HLD)

### 5.1 Architectural Style

The Platform uses a **three-tier, single-backend architecture**:

- **Presentation tier:** a React single-page application (SPA) served as static files by Nginx.
- **Application tier:** one FastAPI service exposing a versioned REST API under `/api/v1`.
- **Data tier:** a PostgreSQL 16 database.

The backend is a modular monolith. Feature areas (auth, donors, requesters, requests, donor requests, chat, notifications) are separate modules inside one service. This keeps deployment simple while leaving clear seams for future extraction if load requires it.

### 5.2 System Context and Component Diagram

```
                       ┌──────────────────────────┐
  Donors  ─┐           │  Browser (React SPA)      │
           ├── HTTPS ─►│  served by Nginx :80/3000 │
  Requesters┘          └────────────┬─────────────┘
                                    │  /api/* (reverse proxy)
                       ┌────────────▼─────────────┐
                       │  Nginx (frontend container)│
                       └────────────┬─────────────┘
                                    │ http://backend:8000
                       ┌────────────▼─────────────┐        ┌──────────────────┐
                       │ FastAPI backend (uvicorn) │ ─────► │ Rate-limit store │
                       │  /api/v1/* REST services  │        │ Redis (optional) │
                       │  auth · matching · chat   │        │ or local file    │
                       │  notifications            │        └──────────────────┘
                       └────────────┬─────────────┘
                                    │ SQLAlchemy (pooled)
                       ┌────────────▼─────────────┐
                       │ PostgreSQL 16             │
                       └──────────────────────────┘

  Planned (Phase 2): SMS gateway for OTP delivery  ◄── backend
```

### 5.3 Technology Stack

| Layer | Technology | Version (pinned) | Purpose |
|---|---|---|---|
| Frontend framework | React | 19 | UI components |
| Frontend routing | React Router | 7 | Client-side routes and role guards |
| Build tool | Vite | 6 | Dev server and production bundle |
| Language (frontend) | TypeScript | 5.7+ | Type safety |
| Styling | Tailwind CSS | 4 | Utility-first styling |
| Animation / icons | Motion; Phosphor Icons | 11; 2 | UI motion and icons |
| Web server | Nginx | alpine | Serves SPA and proxies `/api` |
| Backend framework | FastAPI | 0.115.6 | REST API, validation, OpenAPI docs |
| ASGI server | Uvicorn | 0.34.0 | Runs FastAPI |
| ORM | SQLAlchemy | 2.0.36 | Database access |
| Migrations | Alembic | 1.14.1 | Schema versioning (not yet used) |
| Validation | Pydantic | 2.10.4 | Request/response schemas |
| Auth tokens | PyJWT | 2.10.1 | Access and refresh JWTs |
| Password hashing | passlib + bcrypt | 1.7.4 / 4.0.1 | Hash and verify passwords |
| Database | PostgreSQL | 16 | Primary data store |
| DB driver | psycopg2-binary | 2.9.10 | PostgreSQL connection |
| Containers | Docker, Docker Compose | — | Packaging and local orchestration |
| Runtime | Python | 3.12 | Backend runtime |
| Runtime | Node.js | 18+ | Frontend build |

### 5.4 Deployment View (current)

| Container | Image | Port (host:container) | Depends on | Notes |
|---|---|---|---|---|
| postgres | postgres:16 | 5432:5432 | — | Named volume `pgdata` for data |
| backend | built from `backend/Dockerfile` (python:3.12-slim) | 8000:8000 | postgres | Runs `uvicorn app.main:app` |
| frontend | built from `frontend/Dockerfile` (node → nginx:alpine) | 3000:80 | backend | Serves `dist/`, proxies `/api/` and `/health` |

### 5.5 Key Architectural Decisions

| # | Decision | Alternatives considered | Rationale | Consequence |
|---|---|---|---|---|
| ADR-01 | Single FastAPI service (modular monolith) | Microservices | Small team, low operational cost, clear module boundaries | Scale vertically first; split later if needed |
| ADR-02 | PostgreSQL as primary store | MySQL, MongoDB | Relational data (users, requests, threads), strong constraints, atomic updates | Requires migrations discipline |
| ADR-03 | JWT in httpOnly cookies, with bearer header accepted | Server-side sessions | Stateless API; works for SPA and API clients | Needs revocation strategy (see Section 7) |
| ADR-04 | Separate donor and requester roles in tokens and dependencies | One user table with role column | Different fields and rules per role; simpler authorisation checks | Some duplicated auth code |
| ADR-05 | REST polling-style chat for Phase 1 | WebSocket from day one | Lower complexity for MVP | Chat is not real-time until Phase 4 |
| ADR-06 | Keyword-based location ordering for Phase 1 | Geocoding and distance | No map or geocoding budget yet | Weak location relevance until Phase 4 |
| ADR-07 | Docker Compose for deployment | Kubernetes, PaaS | Simple, reproducible, cheap | Single host; needs a plan for HA |

---

## 6. Low-Level Design (LLD)

### 6.1 Backend Module Structure

```
backend/
├── app/
│   ├── main.py                 # App factory: middleware, routers, error handlers, /health
│   ├── dependencies.py         # Auth dependencies: get_current_donor / requester / either
│   ├── rate_limit.py           # Login and code-request rate limiter (Redis or file)
│   ├── api/v1/
│   │   ├── router.py           # Mounts all endpoint modules under /api/v1
│   │   └── endpoints/
│   │       ├── auth.py             # Donor signup, login, refresh, logout, OTP, reset
│   │       ├── requester_auth.py   # Requester equivalents of the above
│   │       ├── donors.py           # Donor profile, notifications, matching feed
│   │       ├── requesters.py       # Requester profile and notifications
│   │       ├── requests.py         # Blood requests, donor search, notify, status
│   │       ├── donor_requests.py   # Donor offers: send, accept, reject, complete
│   │       └── chat.py             # Threads and messages
│   ├── core/
│   │   ├── config.py           # Environment settings and validation
│   │   ├── database.py         # Engine, session factory, retry dependency
│   │   ├── security.py         # Password hashing, JWT create/decode, token blacklist
│   │   ├── phone.py            # +92 phone normalisation and variants
│   │   └── utils.py            # UUID column helper (PostgreSQL and SQLite)
│   ├── crud/                   # Database read/write functions per entity
│   ├── models/                 # SQLAlchemy ORM models
│   ├── schemas/                # Pydantic request/response models and enums
│   └── services/
│       └── matching.py         # Blood compatibility, donor search, request search
├── alembic/                    # Migration environment (no revisions yet)
├── requirements.txt
└── Dockerfile
```

### 6.2 Data Model

#### 6.2.1 Entity Relationship Summary

```
donors 1 ──< donor_requests >── 1 blood_requests 1 ──< donor_requests >── 1 requesters
  │                                   │                                       │
  │                                   └──< chat_threads >── (donor, requester) │
  │                                             │                             │
  └──< notifications >──────────────────────────┴─────< messages              │
                                                                              │
requesters 1 ──< blood_requests                    requesters 1 ──< notifications
verification_codes (phone, purpose, role) — independent table
```

#### 6.2.2 Tables

**donors**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | integer | no | auto | Primary key |
| public_id | UUID (PostgreSQL) / string(36) | no | generated | Exposed in APIs; unique |
| name | string | no | — | |
| age | integer | no | — | |
| gender | string | no | — | |
| blood_group | string | no | — | Indexed |
| phone_number | string | no | — | Unique, indexed; stored as +92 format |
| address | string | no | — | Used for keyword matching |
| hashed_password | string | no | — | bcrypt |
| weight | float | yes | — | |
| health_status | string | yes | — | |
| last_donation_date | date | yes | — | Drives cooldown |
| available_to_donate | boolean | — | true | |
| eligible_status | boolean | — | true | |
| phone_verified | boolean | — | false | |

**requesters**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id, public_id | as donors | | | |
| name | string | no | — | |
| phone_number | string | no | — | Unique, indexed |
| address | string | no | — | |
| hashed_password | string | no | — | bcrypt |
| phone_verified | boolean | — | false | |

**blood_requests**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id, public_id | as donors | | | |
| requester_id | FK → requesters.id | no | — | Indexed |
| blood_type | string | no | — | Indexed |
| address | string | no | — | |
| hospital | string | no | — | |
| units_needed | integer | no | 1 | Decremented by completed donations |
| urgency | string | no | NORMAL | CHECK: CRITICAL, URGENT, NORMAL |
| patient_context | string | yes | — | Free-text, optional |
| status | string | no | PENDING | Indexed. CHECK: PENDING, FULFILLED, CLOSED |
| created_at, updated_at | datetime | no | now (UTC) | `updated_at` set on update |

**donor_requests**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id, public_id | as donors | | | |
| blood_request_id | FK → blood_requests.id | no | — | Indexed |
| requester_id | FK → requesters.id | no | — | Indexed |
| donor_id | FK → donors.id | no | — | Indexed |
| status | string | no | PENDING | Indexed. CHECK: PENDING, ACCEPTED, REJECTED, COMPLETED |
| completed_at | datetime | yes | — | |
| created_at, updated_at | datetime | no | now (UTC) | |

Constraint: `UNIQUE (donor_id, blood_request_id)`.

**chat_threads**

| Column | Type | Null | Notes |
|---|---|---|---|
| id, public_id | as donors | | |
| donor_id | FK → donors.id | no | Indexed |
| requester_id | FK → requesters.id | no | Indexed |
| blood_request_id | FK → blood_requests.id | no | Indexed |
| created_at | datetime | yes | |

Constraint: `UNIQUE (donor_id, requester_id, blood_request_id)`.

**messages**

| Column | Type | Null | Notes |
|---|---|---|---|
| id | integer | no | Primary key |
| thread_id | FK → chat_threads.id | no | Indexed; deleting a thread deletes its messages |
| sender_id | integer | yes | donor.id or requester.id; null for system messages |
| sender_role | string | no | CHECK: donor, requester, system |
| content | text | no | |
| is_read | boolean | no | false |
| created_at | datetime | yes | Indexed |

**notifications**

| Column | Type | Null | Notes |
|---|---|---|---|
| id | integer | no | Primary key |
| donor_id | FK → donors.id | yes | Indexed |
| requester_id | FK → requesters.id | yes | Indexed |
| title | string(200) | no | |
| message | text | no | |
| type | string(50) | no | e.g. `request`, `chat_message` |
| blood_request_id | FK → blood_requests.id | yes | Indexed |
| is_read | boolean | no | false |
| created_at | datetime | no | Indexed |

CHECK: exactly one recipient (`donor_id` or `requester_id`) must be set.

**verification_codes**

| Column | Type | Null | Notes |
|---|---|---|---|
| id | integer | no | Primary key |
| phone_number | string | no | Indexed |
| code | string | no | 6-digit code |
| purpose | string | no | `signup` or `reset` |
| role | string | no | CHECK: donor, requester |
| expires_at | datetime | no | 2 minutes after creation |
| used | boolean | no | false; set true on successful verification |
| created_at | datetime | no | |

### 6.3 API Specification (summary)

All endpoints are prefixed with `/api/v1`. Full schemas are available at `/docs` on the running backend.

**Health**

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | none | Liveness check (outside `/api/v1`) |

**Donor authentication — `/auth`**

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/auth/signup` | none | Create donor; returns a verification code (see Section 7) |
| POST | `/auth/login` | none | Form login; sets access and refresh cookies |
| POST | `/auth/refresh` | refresh cookie | Issue new access token |
| POST | `/auth/logout` | cookie | Blacklist tokens and clear cookies |
| POST | `/auth/forgot-password` | none | Create reset code for a registered phone |
| POST | `/auth/verify-reset-code` | none | Check reset code |
| POST | `/auth/reset-password` | none | Verify code and set new password |
| POST | `/auth/verify-phone` | none | Verify signup code; sets `phone_verified` |

**Requester authentication — `/requester-auth`**: same set of eight endpoints as `/auth`, for requesters.

**Donor profile and notifications — `/donors`**

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/donors/me` | donor | Own profile |
| PATCH | `/donors/me` | donor | Update profile and availability |
| GET | `/donors/me/notifications` | donor | List notifications |
| GET | `/donors/me/notifications/unread-count` | donor | Unread count |
| PATCH | `/donors/me/notifications/{id}/read` | donor | Mark one as read |
| POST | `/donors/me/notifications/read-all` | donor | Mark all as read |
| GET | `/donors/me/matching-requests` | donor | Blood requests matching this donor's group |

**Requester profile and notifications — `/requesters`**: `GET /me`, `PATCH /me`, and the same four notification endpoints as donors.

**Blood requests — `/requests`**

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/requests` | requester | Create blood request |
| GET | `/requests/me` | requester | Own requests (`limit` 1–100, `offset`) |
| GET | `/requests/{id}/available-donors` | requester (owner) | Compatible, eligible donors |
| POST | `/requests/{id}/notify-donors` | requester (owner) | Notify selected donors who have a donor request |
| PATCH | `/requests/{id}/status` | requester (owner) | Set FULFILLED or CLOSED |

**Donor requests — `/donor-requests`**

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/donor-requests` | requester | Send donor request (query: blood request ID and donor ID) |
| GET | `/donor-requests/incoming` | donor | Pending offers |
| GET | `/donor-requests/accepted` | donor | Accepted offers |
| GET | `/donor-requests/connections` | donor | Connected donors |
| PATCH | `/donor-requests/{id}/accept` | donor | Accept; creates chat thread |
| PATCH | `/donor-requests/{id}/reject` | donor | Reject |
| PATCH | `/donor-requests/{id}/complete` | donor | Complete donation (BR-06, BR-07) |

**Chat — `/chat`**

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/chat/threads` | donor or requester | Get or create thread for a blood request |
| GET | `/chat/threads` | donor or requester | List own threads |
| POST | `/chat/threads/{thread_id}/messages` | participant | Send message |
| GET | `/chat/threads/{thread_id}/messages` | participant | Read message history |

**Error format.** All errors return JSON `{"detail": "..."}`. Common codes: 400 (validation or business rule), 401 (not authenticated), 403 (role or ownership), 404 (not found), 413 (body too large), 422 (schema validation), 429 (rate limit), 500 (unexpected).

### 6.4 Key Sequences

**A. Donor signup and phone verification**

1. Client posts name, age, gender, blood group, phone, address, and password to `POST /auth/signup`.
2. Backend checks the IP and phone rate limits, rejects duplicate phones (400), and creates the donor with `phone_verified = false`.
3. Backend generates a 6-digit code, stores it in `verification_codes` (10-minute expiry, replacing older codes for the same phone and purpose), and returns it in the response (temporary; see Section 7).
4. Client posts the code to `POST /auth/verify-phone`. Backend compares it using constant-time comparison, marks the code used, and sets `phone_verified = true`.
5. Protected endpoints now accept the donor (BR-10).

**B. Blood request to donation**

```
Requester                 Backend                          Donor
   │ POST /requests ───────►│ create PENDING request           │
   │ GET /requests/{id}/    │ filter: compatible group,        │
   │   available-donors ───►│ eligible, available, cooldown    │
   │ POST /donor-requests ─►│ create donor request PENDING ───►│ notification
   │                        │                                  │ GET /donor-requests/incoming
   │                        │◄── PATCH /accept ─────────────────│
   │                        │ create chat thread               │
   │ POST /chat/threads ───►│ (get-or-create, idempotent)      │
   │ messages ◄────────────►│ message notifications            │◄──► messages
   │                        │                                  │ PATCH /complete
   │                        │ units_needed -= 1 (atomic)       │
   │                        │ if units == 0 → FULFILLED        │
   │                        │ system message to all threads    │
```

**C. Donation completion (BR-06, BR-07)**

1. Load the donor request; check it belongs to the caller and has status ACCEPTED.
2. Lock the blood request row (`SELECT … FOR UPDATE`) and check it is still PENDING.
3. Set the donor request to COMPLETED and record `completed_at`; set the donor's `last_donation_date` to now.
4. Decrement `units_needed` with a guarded SQL `UPDATE` (only when greater than zero).
5. If the value reaches zero, set the request to FULFILLED. Commit.

**D. Login and token refresh**

1. Login verifies phone and password; the rate limiter counts the attempt per IP (5 attempts per 5 minutes).
2. On success, the backend issues a 30-minute access token and a 7-day refresh token (separate signing keys), and sets both as httpOnly cookies. The refresh cookie is scoped to `/api/v1/auth/refresh`.
3. Every state-changing request must echo the `csrf_token` cookie value in the `X-CSRF-Token` header.
4. The frontend retries GET requests on network errors and 5xx responses (up to two server retries and one network retry), with a 30-second timeout.

**E. Chat message**

1. Verify the caller is a participant of the thread (BR-08); otherwise return 403.
2. Store the message with `sender_role`.
3. Create a notification for the other party with a preview of up to 100 characters (BR-09).

### 6.5 Frontend Design

**Routes**

| Path | Access | Page |
|---|---|---|
| `/` | public | Landing page |
| `/login`, `/signup`, `/forgot-password`, `/verify-phone` | public | Authentication pages |
| `/dashboard` | any signed-in user | Redirects to the role-specific dashboard |
| `/dashboard/donor` (+ `profile`, `requests`, `history`, `chats`) | donor only | Donor dashboard and sub-pages |
| `/dashboard/requester` (+ `profile`, `requests`, `chats`) | requester only | Requester dashboard and sub-pages |
| `/search` | signed-in user | Donor search |
| `/chat/:chatId` | signed-in user | Chat thread |
| `*` | public | Not-found page |

**Structure**

- `src/App.tsx`: route table, role guards (`ProtectedRoute`, `AuthRequired`), error boundary, lazy-loaded pages.
- `components/auth/auth-context.tsx`: holds the current role and loading state for the whole app.
- `lib/api.ts`: shared fetch wrapper with timeouts, retries, error classes, and CSRF header injection.
- `lib/requests.ts`, `lib/auth-client.ts`: feature-level API calls.
- `components/ui/`: navbars, modals, forms, and layout shells; `components/sections/`: landing-page sections.
- `vite.config.ts`: code-splits React, motion, and icon libraries into separate bundles; proxies `/api` in development.

### 6.6 Matching Algorithm

```
find_matching_donors(request):
    groups  = BLOOD_COMPATIBILITY[request.blood_type]
    cutoff  = today − 120 days
    donors  = SELECT * FROM donors
              WHERE blood_group IN groups
                AND eligible_status = true
                AND available_to_donate = true
                AND (last_donation_date IS NULL OR last_donation_date <= cutoff)
    sort donors by |words(request.address) ∩ words(donor.address)|, descending
    return donors
```

The reverse lookup (`find_matching_requests_for_donor`) works the same way for a donor's matching feed, using `DONOR_CAN_SUPPLY` and only PENDING requests.

**Known limitation:** the location score counts shared words. It does not understand districts, spelling variants, or distance. Phase 4 replaces it with geocoded distance.

---

## 7. Security Design

### 7.1 Controls in Place

| Area | Control |
|---|---|
| Passwords | bcrypt hashing via passlib |
| Sessions | Short-lived access token (30 min), refresh token (7 days), httpOnly cookies, role claim checked on every request |
| CSRF | Double-submit cookie on all non-GET methods |
| Transport and headers | HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, CSP `default-src 'self'`, strict referrer policy |
| Input | Pydantic validation, enum-constrained fields, DB CHECK constraints, 1 MB body limit, chunked uploads rejected |
| Errors | Global handler returns generic 500 text; detailed errors go to logs |
| Authorisation | Ownership checks on requests and donor requests; participant-only chat |
| Abuse | Per-IP rate limit on auth endpoints; per-phone limit on signup |
| Database | Parameterised queries via SQLAlchemy; row lock on donation completion |

### 7.2 Known Security Gaps and Planned Fixes

| # | Gap | Severity | Planned fix | Phase |
|---|---|---|---|---|
| S-01 | Signup returns the verification code in the API response. Anyone can verify any phone number. | **High** | Send OTP by SMS only; remove the field from responses | 2 |
| S-02 | No SMS gateway, so real verification and password reset are not possible yet | **High** | Integrate an SMS provider (Pakistan-compatible); add delivery logging | 2 |
| S-03 | Logout blacklist is in memory only. Revoked tokens work again after restart and across workers. | Medium | Store revoked token IDs in Redis or the database | 2 |
| S-04 | Rate limiter falls back to a file in the system temp directory. The `redis` client is not listed in `requirements.txt`, so Redis is never used by default. | Medium | Add `redis` to requirements; set `REDIS_URL` in all environments | 2 |
| S-05 | `docker-compose.yml` sets a default `SECRET_KEY` and does not pass `REFRESH_SECRET_KEY`, which the settings class requires | **High** if deployed as-is | Require secrets from an env file or secret store; remove defaults | 2 |
| S-06 | `COOKIE_SECURE` defaults to false | Medium | Set true in staging/production (HTTPS only) | 2 |
| S-07 | No `.dockerignore` in backend, so local `.env` files can be copied into the image | Medium | Add `.dockerignore` excluding `.env`, `.venv`, `__pycache__` | 2 |
| S-08 | Security headers and CSP are set on the API; the Nginx container does not set them for static files | Low | Add the same headers in `nginx.conf` | 2 |
| S-09 | Password rules differ between signup and reset | Low | Single shared password policy | 2 |
| S-10 | Tables are created at startup with `create_all`, bypassing migrations | Medium | Generate baseline Alembic revision; remove `create_all` in production | 2 |

### 7.3 Privacy

- Personal data: name, phone, address, age, gender, blood group, and health notes.
- Chat hides the other party's phone number (FR-CHAT-04).
- A retention period and deletion process must be agreed with the Center (Section 13). The Platform must support account deletion once defined.

---

## 8. Testing Strategy

### 8.1 Current State

- No automated test suite is in the repository. The `tests/` folder is ignored by git and no test files exist.
- Verification so far has been manual, through the Swagger UI at `/docs` and by `curl` as described in the backend README.
- Frontend has TypeScript type checking (`npm run lint`) and a production build (`npm run build`).

### 8.2 Test Levels (target)

| Level | Scope | Tools | Owner | Phase |
|---|---|---|---|---|
| Unit | Blood compatibility, cooldown logic, phone normalisation, password rules, state transitions (donor request, request status) | pytest | Dev | 2 |
| Integration | API flows against a real PostgreSQL container: signup → verify → login, request → accept → complete, chat permissions | pytest + httpx + test DB | Dev | 2 |
| Security | Auth bypass, role separation, ownership checks, CSRF, rate limit, body-size limit | pytest; OWASP ZAP baseline scan | Dev | 2 and 3 |
| Frontend unit | Components and API client | Vitest + Testing Library | Dev | 3 |
| End-to-end | Donor and requester main journeys in a browser | Playwright | Dev | 3 |
| Performance | Donor search and login under load (100 concurrent users) | k6 or Locust | Dev | 3 |
| User acceptance | Realistic scenarios with Center staff and pilot users | Scripted scenarios, feedback form | Center + Dev | 5 |

### 8.3 Entry and Exit Criteria

- **Entry to system testing:** code merged to the release branch; all unit tests pass; build succeeds.
- **Exit from system testing:** no open Critical or High defects; all Phase 2 requirements verified; security scan has no High findings.
- **Exit from UAT:** Center staff sign off on the scenarios in Section 4.

### 8.4 Defect Severity

| Severity | Definition | Target fix time |
|---|---|---|
| Critical | Data loss, security breach, or the platform is unusable for a core journey | Same day |
| High | Core journey broken with no workaround | 2 working days |
| Medium | Feature partly broken with a workaround | Next iteration |
| Low | Cosmetic or minor issue | Backlog |

---

## 9. Deployment Plan

### 9.1 Environments

| Environment | Purpose | Hosting (proposed) | Data |
|---|---|---|---|
| Development | Individual developer work | Local Docker Compose | Synthetic |
| Staging | Integration, testing, UAT | Single Linux VM with Docker Compose (or equivalent PaaS) | Synthetic and pilot test data |
| Production | Live users | Linux VM with Docker Compose, HTTPS reverse proxy, managed backups | Real personal and health data |

Hosting choice (VM versus managed platform) is to be confirmed by the budget decision in Section 13.

### 9.2 Infrastructure Requirements (production)

| Item | Minimum |
|---|---|
| CPU / RAM | 2 vCPU, 4 GB RAM |
| Storage | 40 GB SSD (database plus logs) |
| Operating system | Ubuntu 22.04 LTS or later, with Docker Engine and Compose plugin |
| Network | Public IPv4, ports 80 and 443 open; 5432 closed to the public |
| Domain and TLS | Domain name and TLS certificate (Let's Encrypt) |
| Third-party | SMS gateway account; optional Redis container |

### 9.3 Configuration

| Variable | Service | Required | Purpose | Notes |
|---|---|---|---|---|
| `DATABASE_URL` | backend | yes | PostgreSQL connection | `postgresql://user:pass@postgres:5432/db` |
| `SECRET_KEY` | backend | yes | Access-token signing key | 32+ random bytes; never shared |
| `REFRESH_SECRET_KEY` | backend | yes | Refresh-token signing key | Must differ from `SECRET_KEY` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | no | Access token lifetime | Default 30 |
| `REFRESH_TOKEN_EXPIRE_MINUTES` | backend | no | Refresh token lifetime | Default 10080 (7 days) |
| `CORS_ORIGINS` | backend | no | Allowed browser origins | JSON list; production domain only |
| `COOKIE_SECURE` | backend | yes in prod | Cookies over HTTPS only | `true` in production |
| `COOKIE_DOMAIN` | backend | no | Cookie domain | Set when using subdomains |
| `REDIS_URL` | backend | recommended | Shared rate limiter | Requires `redis` package |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | postgres | yes | Database bootstrap | Strong password in production |
| `VITE_API_URL` | frontend (build and dev) | no | Backend URL for dev proxy | Default `http://localhost:8000` |
| `SMS_*` (to be defined) | backend | Phase 2 | SMS gateway credentials | Stored as secrets |

Secrets are supplied through an untracked env file or the hosting provider's secret store. They are never committed to git.

### 9.4 Release Procedure

**Pre-release checklist**

1. All Phase deliverables for the release are merged; tests pass.
2. `requirements.txt` and `package-lock.json` are up to date.
3. Database backup taken and verified (restore test).
4. Migration reviewed (`alembic upgrade head --sql` output read by a second person).
5. Release notes written; Center staff informed of planned downtime.

**Steps (staging, then production)**

1. Pull the tagged release onto the host.
2. Create or update the `.env` file with the required variables from Section 9.3.
3. Run `docker compose build`.
4. Run database migrations: `docker compose run --rm backend alembic upgrade head`.
5. Run `docker compose up -d`.
6. Smoke test:
   - `GET /health` returns `{"status": "ok"}`.
   - Donor signup, verify, login, and profile read succeed.
   - Requester signup, request creation, donor search, and donor request succeed.
   - Chat message round-trip succeeds between two test accounts.
7. Monitor logs for 30 minutes.
8. Announce the release.

**Rollback**

1. Stop the new containers: `docker compose down` (volumes are kept).
2. Redeploy the previous tag: `git checkout <previous-tag>` and `docker compose up -d --build`.
3. If the migration was destructive, restore the database from the pre-release backup.
4. Record the incident and root cause in the issue log.

### 9.5 Operations

| Topic | Approach |
|---|---|
| Backups | Daily `pg_dump` (or managed snapshot), kept 14 days, one copy off the host |
| Logs | Container logs with rotation; forward to a hosted log service in Phase 3 |
| Health | `/health` checked every minute by an uptime monitor; alert on two consecutive failures |
| Metrics | Request rate, error rate, p95 latency, database connections (Phase 3) |
| Patching | OS and Docker security updates monthly; Python and Node dependency review monthly |
| Access | SSH key-only access; database port not public |

---

## 10. Phased Build Plan

Durations are planning estimates for a small team working part-time to full-time. They will be refined after Phase 2 planning.

### 10.1 Phase Overview

| Phase | Name | Goal | Estimated duration | Status |
|---|---|---|---|---|
| 0 | Foundation | Repository, backend scaffold, React app, Docker setup | 1 week | Done |
| 1 | Core MVP | Auth, profiles, blood requests, matching, donor requests, chat, notifications, dashboards | 6–8 weeks | Done (core flows working locally) |
| 2 | Security and Data Hardening | Close all High and Medium gaps in Section 7; add tests and migrations | 3–4 weeks | **Next** |
| 3 | Operational Readiness | Staging, CI/CD, monitoring, backups, security scan, performance test | 2–3 weeks | Planned |
| 4 | Feature Enhancements | Real-time chat, geographic matching, admin panel, Urdu interface | 4–6 weeks | Planned |
| 5 | Pilot and Rollout | Pilot with Center staff and selected donors/requesters; go-live | 3–4 weeks | Planned |
| 6 | Post-launch Support | Bug fixing, feedback-driven improvements, monthly releases | Ongoing | Planned |

### 10.2 Phase Details

#### Phase 0 — Foundation (Done)

- Repository structure with `backend/`, `frontend/`, `docs/`, and Docker Compose.
- FastAPI application with middleware, configuration, database session handling, and health check.
- Vite + React + React Router frontend, migrated from an earlier Next.js prototype.
- Docker files for backend (Python 3.12) and frontend (Nginx).

**Exit criteria met:** the stack starts locally and the health endpoint responds.

#### Phase 1 — Core MVP (Done)

- Donor and requester registration, login, refresh, logout, and password reset (with a temporary code response).
- Donor and requester profiles, availability toggle, and notification centre.
- Blood request creation, donor search with compatibility and cooldown rules, and notify-donor flow.
- Donor request lifecycle: send, accept, reject, complete with unit decrement and auto-fulfilment.
- Chat threads and messages with participant-only access and system messages on fulfilment.
- Role-based dashboards, search page, chat page, and landing page.

**Exit criteria met:** every journey in Section 6.4 can be completed manually on a local stack.
**Known gaps carried forward:** Section 7.2.

#### Phase 2 — Security and Data Hardening (Next, 3–4 weeks)

| Work item | Addresses | Deliverable |
|---|---|---|
| Integrate SMS gateway for signup and reset codes; remove code from responses | S-01, S-02 | Codes delivered by SMS only |
| Move token revocation and rate limiting to Redis; add `redis` dependency | S-03, S-04 | Shared, persistent revocation and limits |
| Remove default secrets from compose; add `.env.example` checks at startup | S-05 | Startup fails clearly if secrets are missing |
| Set secure cookie flags for HTTPS; tighten CORS to production domain | S-06 | Production-safe config |
| Add `.dockerignore` for backend and frontend | S-07 | No secrets in images |
| Add security headers to Nginx | S-08 | Headers on all responses |
| Unify password policy | S-09 | One shared validator |
| Create Alembic baseline; stop `create_all` in production | S-10, NFR-MNT-02 | Versioned schema |
| Write unit and integration tests for matching, state transitions, auth, and chat permissions | NFR-TST-01 | Test suite in CI-ready form (≥ 70% line coverage on services and endpoints) |
| Audit every endpoint for data exposure | NFR-PRIV-01 | Audit note |

**Phase 2 exit criteria:** all High and Medium items closed; test suite green; security review signed off.

#### Phase 3 — Operational Readiness (2–3 weeks)

- Provision staging VM; configure HTTPS and domain.
- CI pipeline: lint, type check, unit and integration tests, image build on every merge.
- CD to staging on merge to the release branch; manual approval for production.
- Automated database backups with restore test.
- Uptime monitoring, error tracking, and log retention.
- OWASP ZAP scan and a fixing pass on findings.
- Load test for NFR-PERF-01 and NFR-PERF-02.
- Frontend unit tests and Playwright end-to-end tests for the main journeys.

**Phase 3 exit criteria:** staging is stable for one week; performance targets met; no open High security findings.

#### Phase 4 — Feature Enhancements (4–6 weeks, scope to confirm)

| Feature | Requirement link | Notes |
|---|---|---|
| Real-time chat and notifications (WebSocket or Server-Sent Events) | FR-CHAT-05 | Replaces periodic refresh |
| Geographic matching by distance using geocoded addresses | FR-MAT-03 | Needs a geocoding provider and budget |
| Admin panel for Center staff: verify accounts, moderate requests, see reports | FR-ADM-01 to FR-ADM-03 | Adds an `admin` role |
| Urdu interface and language switch | NFR-USE-02 | Translation files and right-to-left layout |
| Installable mobile experience (PWA) | NFR-USE-01 | Manifest, service worker, offline page |
| Center blood-stock visibility (proposed) | To be confirmed | Only if the Center requests it |
| Reminder workflow for regular-transfusion patients (proposed) | To be confirmed | Depends on the Center's clinical process and consent rules |

#### Phase 5 — Pilot and Rollout (3–4 weeks)

1. **Week 1:** Pilot setup with 20–30 donors and 5–10 requesters; training session for Center staff.
2. **Weeks 2–3:** Live pilot; daily triage of issues; weekly review with Center management.
3. **Week 4:** Fix pilot findings; sign-off; production go-live with the release procedure in Section 9.4.

**Pilot success criteria:** at least 80% of requests get a response from a donor within a working day; zero Critical open defects; positive feedback from Center staff.

#### Phase 6 — Post-launch Support (ongoing)

- Monthly release cycle with release notes.
- Bug triage: Critical fixes within the same day, High within two working days.
- Quarterly review of security, dependencies, and privacy compliance.
- Backlog reviewed with the Center each month.

### 10.3 Milestones

| Milestone | Target (relative to Phase 2 start) | Evidence |
|---|---|---|
| M1: Security baseline closed | Week 4 | Section 7.2 items S-01 to S-10 closed |
| M2: Staging live | Week 6 | Staging URL, smoke test passed |
| M3: Release candidate 1 | Week 8 | Test reports, security scan, signed-off checklist |
| M4: Pilot live | Week 10 | Pilot kickoff notes |
| M5: Production go-live | Week 14 | Release notes, post-go-live review |

---

## 11. Risks and Mitigations

| # | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R-01 | Verification codes exposed in API responses lead to fake accounts | High (today) | High | Phase 2 SMS integration; block production deployment until fixed | Dev |
| R-02 | Donors or requesters share false or stale information | Medium | High | Center verification (FR-ADM-01); donor availability reminders | Center + Dev |
| R-03 | Misuse of personal and health data | Medium | High | Privacy review, retention policy, least-privilege access, audit logs | Dev + Center |
| R-04 | SMS provider cost or delivery problems in Pakistan | Medium | Medium | Choose provider with local coverage; delivery logging; fallback contact channel | Dev |
| R-05 | Single-server outage during urgent need | Medium | High | Backups, documented rollback, uptime alerts; plan for second host in Phase 6 | Dev |
| R-06 | Regression bugs as features grow (no tests today) | High | Medium | Phase 2 test suite and CI gate | Dev |
| R-07 | Schema drift between environments (tables created at startup) | Medium | Medium | Alembic baseline and migration review (S-10) | Dev |
| R-08 | Weak location matching misses nearby donors | High | Medium | Phase 4 geographic matching; interim manual review by Center | Dev + Center |
| R-09 | Small team capacity slips the timeline | Medium | Medium | Scope cut list agreed in advance (Phase 4 items are optional) | Management |
| R-10 | Unclear ownership of medical responsibility for matches | Medium | High | Disclaimer in UI; Center makes final decisions; legal review | Center + Legal |

---

## 12. Maintenance and Support

- **Support channels:** a single support contact at the Center; issues logged in the team's issue tracker.
- **Severity and response:** Critical within 4 hours in working time; High within 2 working days; Medium and Low in the monthly release.
- **Release cadence:** monthly minor releases; security patches as needed.
- **Dependency review:** monthly check of Python and npm packages for known vulnerabilities.
- **Documentation upkeep:** this report is updated at the end of each phase. API documentation is generated from code.
- **Knowledge transfer:** the backend README and this report are the onboarding material for new developers.

---

## 13. Open Questions for Stakeholders

| # | Question | Why it matters | Needed by |
|---|---|---|---|
| Q1 | Which SMS provider will the Center use, and who pays for messages? | Blocks S-01 and S-02 | Start of Phase 2 |
| Q2 | Will hosting be a self-managed VM or a managed platform? Who pays? | Shapes deployment plan (Section 9) | Start of Phase 3 |
| Q3 | What is the data retention period for donor health information, and who may delete an account? | NFR-PRIV-02 and privacy design | Phase 2 |
| Q4 | Should donors and requesters be verified by Center staff before appearing in search? | FR-ADM-01 and risk R-02 | Phase 2 |
| Q5 | Is the 120-day donation cooldown and eligibility rule confirmed by the Center's medical team? | Business rule BR-04 | Phase 2 |
| Q6 | Which blood groups and units can the Center itself supply, and should the Platform show Center stock? | Scope of Phase 4 features | Phase 4 planning |
| Q7 | Is real-time chat required for the pilot, or is refresh-based chat acceptable? | Phase 4 priority | Phase 4 planning |
| Q8 | Which languages must be supported at launch? | NFR-USE-02 | Phase 4 planning |
| Q9 | What is the exact name and spelling to display publicly? | Branding in UI and reports | Before pilot |

---

## 14. Appendices

### Appendix A — Glossary

See Section 1.3.

### Appendix B — Repository Layout

```
Blood-Coord/
├── backend/            FastAPI service (see Section 6.1)
├── frontend/           React + Vite SPA (see Section 6.5)
├── docs/               This report and supporting plans
│   └── superpowers/plans/   Implementation plans, e.g. backend security fixes
├── docker-compose.yml  postgres, backend, frontend services
├── README.md           Project summary
└── .gitignore          Excludes .venv, .env, node_modules, dist, logs
```

### Appendix C — Current Known Limitations (summary)

1. Verification codes are shown to the client; no SMS delivery.
2. No automated tests.
3. Chat is not real-time.
4. Location matching uses keyword overlap, not distance.
5. Token revocation and rate limiting are not shared across processes.
6. Schema is created at startup instead of through migrations.
7. Compose file needs secret handling before any deployment.
8. Interface is English only.

### Appendix D — Document Change Log

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0 | 31 October 2026 | Development team | First complete draft: SDLC, requirements, HLD, LLD, security, testing, deployment, phased plan |
