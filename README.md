<img src="frontend/static/logo.svg" alt="SwachhLoop SI logo" width="96">

# SwachhLoop SI

**An Autonomous Multi-Agent System for Closed-Loop Smart Civic Waste Management**

> Final-Year B.Tech AI Project  
> 🚧 **Active development**

SwachhLoop SI is a civic waste-management platform designed to close the loop from waste reporting to verified resolution.

---

## The Name

*Swachh* means clean, the *loop* is a report followed until the place is clean, and **SI** stands for **Super Intelligence**. The name is our ambition; [AI Components](#ai-components) describes what is built today.

---

## The Logo

One unbroken line, like one report followed to its end:

- The **dot** is the reported place.
- The **four curves** are the four stages: report, assign, clean, approve.
- Together they turn back on themselves like a **loop** and form an **S**, for *Swachh* (clean).
- The line ends in a **leaf**: the clean place.

It is burgundy with a green leaf on light pages, white with a rose leaf on dark ones, and white on a burgundy tile as the browser icon. `python scripts/draw_logo.py` draws all versions.

---

## Core Workflow

**Report → Validate → Classify → Prioritize → Locate → Optimize → Collect → Verify → Resolve / Escalate**

---

## Table of Contents

- [Project Overview](#project-overview)
- [Roles](#roles)
- [Architecture](#architecture)
- [AI Components](#ai-components)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Environment Configuration](#environment-configuration)
  - [Running the Backend](#running-the-backend)
  - [Running the Frontend](#running-the-frontend)
- [Development Workflow](#development-workflow)
- [Development Phases](#development-phases)
- [Project Principle](#project-principle)
- [Deployment Settings](#deployment-settings)
- [Repository Workflow](#repository-workflow)

---

## Project Overview

SwachhLoop SI digitizes the civic waste management lifecycle:

1. **Citizens** report waste via a web interface with a photo taken on the spot.
2. **AI agents** classify waste type, assess urgency, and route cleanup tasks.
3. **Cleaners** receive optimized task assignments and submit completion proof.
4. **Municipal Staff** oversee the pipeline and escalate issues. Reports that miss their deadline are escalated automatically.
5. **AI** verifies cleanup completion via before/after image comparison.
6. **Citizens** can reopen a report with a new photo if the waste is still there. Rechecking is optional.

The system is designed as a closed-loop: a complaint raised by a citizen is automatically tracked until verified resolution.

---

## Roles

- **Citizen** — report waste, track complaints, view nearby issues and awareness content.
- **Cleaner** — receive assigned cleaning tasks, navigate to locations, submit after-cleanup evidence.
- **Municipal Staff** — manage complaints, priorities, tasks, maps, routes, escalations and analytics.
- **Admin** — manage users, knowledge base, AI monitoring, audit logs and system settings.

---

## Architecture

```text
One Website
    ↓
Authentication / Role Detection
    ├── Citizen Dashboard
    ├── Cleaner Dashboard
    ├── Municipal Dashboard
    └── Admin Dashboard
            ↓
       FastAPI Backend
            ↓
        Service Layer
            ↓
       Database / Storage
            ↓
        AI / Agent Layer
```

See [`docs/architecture.md`](docs/architecture.md) for the full architecture diagram.

---

## AI Components

**No trained AI model is connected yet.** What runs today:

| Feature | Current implementation |
|---------|------------------------|
| Complaint analysis | English keyword rules; suggests a waste type and urgency on new reports |
| Photo waste detection | Placeholder based on image shape; its output is **not** stored or shown |
| Cleanup verification | Staff compare the before and after photos. The API's pixel-difference score is experimental |
| Knowledge search | Keyword search over `data/knowledge_base.json` |
| Route optimization | Nearest neighbour over straight-line distance, API only |
| LangGraph workflows | Wrap the services above; reachable through `/api/ai/workflow/run` |

The Gemini and OpenAI settings select classes that do not call those providers yet.
The scores from `evaluations/` use synthetic, plain-colour images. They check the
code's behaviour and are **not** a measure of real-world accuracy.

Planned: a vision model for detection and verification, an LLM for multilingual
complaints, and road-based routing.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Streamlit |
| Backend API | FastAPI + Uvicorn |
| Data validation | Pydantic v2 |
| Configuration | pydantic-settings + python-dotenv |
| Database | SQLite (default) or PostgreSQL, SQLAlchemy (async) |
| Workflows | LangGraph |
| Development | Python 3.11+, ruff, pytest |

---

## Project Structure

```
SwachhLoop-AI/
├── backend/
│   ├── main.py                  # FastAPI entry point
│   ├── core/config.py           # All settings (reads from .env)
│   ├── api/
│   │   ├── routes/health.py     # /health and /status endpoints
│   │   └── dependencies.py      # Shared dependencies (auth, db)
│   ├── models/schemas.py        # Shared Pydantic schemas
│   ├── services/                # AI service interfaces (ABCs — Phase 3/4)
│   │   ├── waste_detector.py
│   │   ├── complaint_analyzer.py
│   │   ├── route_optimizer.py
│   │   └── cleanup_verifier.py
│   └── db/session.py            # Async DB session factory
│
├── frontend/
│   ├── app.py                   # Streamlit entry point + role selector
│   ├── components/              # Shared UI components (Phase 2+)
│   └── pages/
│       ├── citizen.py
│       ├── cleaner.py
│       ├── municipal_staff.py
│       └── admin.py
│
├── docs/architecture.md         # Full architecture diagram + design principles
├── .env.example                 # Environment variable template (copy to .env)
├── requirements.txt             # Runtime dependencies
├── requirements-dev.txt         # Development/test dependencies
└── README.md
```

---

## Getting Started

### Prerequisites

- Python **3.11+**
- pip
- (Phase 2+) PostgreSQL 15+

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/ik4rthik/SwachhLoop-AI.git
cd SwachhLoop-AI

# 2. Create and activate a virtual environment
python -m venv venv

# On Windows (PowerShell):
venv\Scripts\Activate.ps1

# On macOS / Linux:
source venv/bin/activate

# 3. Install runtime dependencies
pip install -r requirements.txt

# 4. (Optional) Install development dependencies
pip install -r requirements-dev.txt
```

### Environment Configuration

```bash
# Copy the template
cp .env.example .env

# The defaults work for local development, including one demo account per role.
```

Key variables in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | `development` | Environment name |
| `DEBUG` | `false` | Log SQL statements, including their values |
| `BACKEND_PORT` | `8000` | FastAPI server port |
| `FRONTEND_PORT` | `8501` | Streamlit port |
| `DATABASE_URL` | (see `.env.example`) | PostgreSQL connection string |
| `SECRET_KEY` | (blank) | Signs logins. Blank uses a temporary key; **production refuses to start without one** |
| `SEED_DEMO_USERS` | `true` in `.env.example`, otherwise off | Create demo accounts (password `demo123`) |
| `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` | (blank) | Create the first real administrator |
| `DEMO_MODE` | `false` | Frontend only: show sample data without a backend; nothing is saved |

### Running the Backend

```bash
# From the project root (with venv activated):
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:

| URL | Description |
|-----|-------------|
| http://localhost:8000 | API root |
| http://localhost:8000/health | Health check endpoint |
| http://localhost:8000/status | Detailed status |
| http://localhost:8000/docs | Interactive Swagger UI |
| http://localhost:8000/redoc | ReDoc documentation |

### Running the Frontend

```bash
# In a separate terminal (with venv activated):
streamlit run frontend/app.py
```

The UI will open at **http://localhost:8501**.

> **Note:** The frontend and backend are independent processes.  
> Start the backend first so the Admin dashboard's health check works.

---

## Development Workflow

```bash
# Run linter
ruff check .

# Auto-fix linting issues
ruff check --fix .

# Run tests
pytest

# Run tests with async support
pytest --asyncio-mode=auto
```

### Typical development loop

1. Create or modify a file in `backend/` or `frontend/`
2. The backend auto-reloads (`--reload` flag in uvicorn)
3. The frontend auto-reloads when you save a file (Streamlit default)
4. Run `ruff check .` before committing

---

## Development Phases

| Phase | Status | Description |
|-------|--------|-------------|
| **Phase 1** | ✅ Complete | Project foundation, structure, config, API skeleton, service interfaces |
| **Phase 2** | ✅ Complete | Unified frontend — design system, auth UI, role dashboards, complaint forms, mock layer |
| **Phase 3** | ✅ Complete | Backend, Authentication, Database & API Integration (RBAC, SQLite/PostgreSQL, 56 tests) |
| **Phase 4** | ✅ Complete | AI Services & LangGraph Multi-Agent Workflows (Kalady domain, CV, NLP, Routing, RAG, 93 tests) |
| **Phase 5** | ✅ Complete | Evaluation Framework, AI Guardrails, RAG Grounding & Hardening (offline runner) |

### Phase 1 Deliverables ✅
- Project structure and clean service boundaries
- Environment configuration (`pydantic-settings`)
- Dependency management (`requirements.txt`)
- Git/GitHub workflow established
- FastAPI backend with `/health`, `/status` endpoints
- Streamlit frontend with role-based routing skeleton
- AI service interface contracts (abstract base classes)
- Full documentation (README + `docs/architecture.md`)

### Phase 2 Deliverables ✅
- Glassmorphic design system (`frontend/components/design_system.py`)
- Public landing page with CTA workflow strip and role showcases (`frontend/pages/landing.py`)
- Authentication UI with 1-click role quick-fill demo mode (`frontend/pages/login.py`)
- 4 Role-based dashboards: Citizen, Cleaner, Municipal Staff, Admin (`frontend/pages/`)
- Complaint submission form with a live camera photo, the current location, urgency tagging, and live preview
- Interactive status timelines, KPI cards, and SVG prototype maps
- Mock data engine (`frontend/data/mock_data.py`) and API service client (`frontend/services/api_client.py`)
- UI/UX Design System documentation ([`docs/ui-ux.md`](docs/ui-ux.md))

### Phase 3 Deliverables ✅
- **JWT Authentication & Authorization**: Bcrypt password hashing, HS256 tokens, strict public registration restricted to citizens, admin endpoint (`POST /api/admin/users`) for privileged accounts.
- **Role-Based Access Control (RBAC)**: Complete server-side isolation — citizens cannot view or update other citizens' complaints; cleaners can only view/update tasks and complaints assigned to them; staff and admins manage the lifecycle.
- **Relational Database & Persistence**: Async SQLAlchemy ORM schemas (`users`, `complaints`, `cleaning_tasks`, `notifications`, `audit_logs`), SQLite default with seamless PostgreSQL compatibility, automatic startup migration/seeding.
- **Full REST API Suite**: Complaint submission (multipart/form-data), status progression, cleaner task assignment, task evidence uploads, admin user management, system health checks, municipal statistics, and immutable audit logging.
- **Frontend-Backend Integration**: Streamlit `frontend/services/api_client.py` fully connected to real FastAPI endpoints with JWT token forwarding, dynamic cleaner assignment in Municipal dashboard, and admin user creation UI.
- **Automated Test Suite**: 56 unit/integration tests (`pytest`) covering authentication security, role isolation, complaint lifecycles, cleaner task syncing, admin operations, audit trails, and restart persistence.
- **Backend Documentation**: Comprehensive API and architecture documentation in [`docs/phase3_backend.md`](docs/phase3_backend.md).

### Phase 4 Deliverables ✅
- **Modular AI Services**: Concrete implementations for `WasteDetectorService`, `ComplaintAnalyzerService`, `RouteOptimizerService`, and `CleanupVerifierService`, with deterministic local fallbacks and pluggable Gemini/OpenAI vision/LLM providers.
- **Hierarchical LangGraph Multi-Agent Architecture**: Parent orchestrator graph routing tasks to 4 specialized subgraphs:
  - *Complaint Processing Subgraph*: Computer vision waste detection + NLP semantics focused on Kalady, Kerala landmarks, ambiguity validation, and urgency assignment.
  - *Collection & Logistics Subgraph*: Geospatial TSP routing with Haversine metrics and operational single-shift feasibility checks.
  - *Cleanup Verification & Escalation Subgraph*: Visual differencing for before/after evidence with strict escalation governance for low-confidence or failed cleanups.
  - *Public Awareness & RAG Subgraph*: Grounded civic guidance with bilingual support (English and Malayalam) referencing official Kalady Grama Panchayat waste rules (`data/knowledge_base.json`).
- **REST API Endpoints (`/api/ai/*`)**: Fully validated and role-protected endpoints for waste detection, complaint analysis, route optimization, cleanup verification, bilingual awareness, and workflow execution.
- **Comprehensive Test Suite**: 93 total automated tests (37 Phase 4 tests + 56 Phase 3 tests) passing with 100% success rate.
- **AI Documentation**: Full architecture diagrams, state schema, provider switching instructions, and limitations in [`docs/phase4_ai_agents.md`](docs/phase4_ai_agents.md).

### Phase 5 Deliverables ✅
- **Reusable AI Evaluation Framework**: Offline, reproducible benchmark suite in `evaluations/` evaluating complaint classification, waste computer vision, geospatial route constraints, cleanup verification, bilingual RAG grounding, and multi-agent workflows without requiring external paid credentials.
- **Machine-Readable Evaluation Reports**: CLI runner (`python -m evaluations.runner`) generating structured JSON reports (`evaluations/reports/evaluation_report.json`) with metric definitions, confidence intervals, and per-class breakdowns.
- **Defensive AI Guardrails**: Strict payload boundaries, image byte & decompression-bomb verification, geographic coordinate constraint validation, and adversarial prompt-injection heuristics (`backend/core/guardrails.py`).
- **RAG Grounding & Reliability**: Decoupled retrieval and generation, relevance score thresholding, token overlap grounding metrics, civic stopword filtering, and explicit insufficient-context uncertainty fallbacks for English and Malayalam.
- **Resilience & Fault Tolerance**: Bounded exponential backoff retries for transient AI provider failures, configurable timeouts, LangGraph recursion bounds, and graceful fallbacks.
- **Privacy & Security Hardening**: Automated PII masking (Indian mobile numbers, email addresses, Aadhaar identity tokens) in server logs and audit trails, without leaking stack traces or credentials to clients.
- **100% Passing Automated Tests**: 154 total automated tests (61 new Phase 5 tests + 93 existing tests) passing with 100% success rate.
- **Hardening Documentation**: Complete Phase 5 architecture, metric definitions, and operational guide in [`docs/phase5_evaluation_and_hardening.md`](docs/phase5_evaluation_and_hardening.md).

---

## Project Principle

SwachhLoop SI is not just a complaint-reporting application. Its objective is a **closed-loop civic workflow** where reported waste is processed, assigned, collected, verified and resolved with accountability.

---

## Complaint Lifecycle

`SUBMITTED → VALIDATED → ASSIGNED → CLEANING → VERIFICATION → RESOLVED`

The rules live in `backend/services/complaint_workflow.py`; the API rejects any other
change with `409`.

- A report needs a live camera photo, a description and a place: the current location,
  a typed address or GPS coordinates.
- Reports, reopened reports and finished cleanups all need the live photo. A photo from
  the device can be added, but it is stored and labelled separately and never replaces it.
- The website offers only the camera for the live photo. The server cannot prove that a
  picture sent straight to the API is live, so staff still compare the photos.
- Camera and location work only on an `https` address (or `localhost`). A location that
  is only known to within more than 500 m is refused.
- A cleaner must start the task and take an after-photo before finishing it.
- Only staff can resolve a complaint, and only after that photo exists. They can also
  send it back, which discards the photo and asks the cleaner for a new one.
- Photos are decoded and saved again as JPEG, which removes hidden data such as GPS.
  The API gives out signed links that stop working within an hour.

---

## Deployment Settings

The backend and frontend are two services (on Render, two Web Services).

| Service | Variable | Value |
|---------|----------|-------|
| Backend | `APP_ENV` | `production` |
| Backend | `SECRET_KEY` | output of `python -c "import secrets; print(secrets.token_hex(32))"` |
| Backend | `DATABASE_URL` | Supabase's *Session pooler* connection string |
| Backend | `STORAGE_BACKEND` | `supabase` |
| Backend | `SUPABASE_URL`, `SUPABASE_SECRET_KEY` | your project's URL and secret key |
| Backend | `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD` | your administrator |
| Frontend | `APP_ENV` | `production` |
| Frontend | `API_BASE_URL` | the backend's public URL |

[`docs/supabase_setup.md`](docs/supabase_setup.md) explains the Supabase values step by step.
Without them the backend keeps its data and photos in local files, which a free Render
instance erases when it restarts. Database tables are created and updated automatically
when the backend starts.

Login limits are counted in memory, so run a single backend worker.

---

## Repository Workflow

Use feature branches and pull requests. Keep commits focused and avoid mixing unrelated changes. Backend, frontend and AI components should communicate through defined interfaces rather than tightly coupling implementation details.

The project follows a **local-first MVP approach**. Cloud services, WhatsApp integration and MCP are outside the initial MVP scope.
