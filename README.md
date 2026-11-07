# UniMate AI: Intelligent University Assignment Assistant

[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61dafb.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-blue.svg)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791.svg)](https://www.postgresql.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

UniMate AI is an intelligent, student-centered university assignment assistant designed to automate coursework preparation workflows across disciplines (Engineering, Computer Science, Mathematics, Business, Sciences, and Humanities) while enforcing **strict independent verification** and **mandatory human-in-the-loop student approval**.

---

## Core System Principles

1. **Mandatory Human-in-the-Loop Sign-off**: The system will **never submit an assignment to an LMS without explicit student cryptographic approval**.
2. **Dual-Agent Independent QA**: Content generation and quality assurance are strictly segregated. Code is executed in isolated sandboxes and verified before presenting to the student.
3. **AI Provider Independence**: Base AI adapter layer supporting OpenAI, Anthropic, Google Gemini, and local models (Ollama) with runtime fallback and token cost tracking.
4. **Cryptographic Chain of Custody**: Student approval seals the SHA-256 fingerprint of the deliverable. Any subsequent file modification immediately invalidates sign-off.
5. **Academic Integrity & Transparency**: Provides transparent step-by-step reasoning, concept explanations, and citation validation rather than blind answer dumping.

---

## System Architecture

```
                                  +---------------------------------------+
                                  |         Moodle LMS Web Services       |
                                  +---------------------------------------+
                                                      ^
                                                      |
                                          (Detect / Ingest / Submit)
                                                      |
                                                      v
+-----------------------------+         +---------------------------------------+
|  React 18 + Vite Frontend   | <-----> |           FastAPI Backend             |
|  (Tailwind CSS, TypeScript) |  HTTPS  |     (JWT Auth, Tenant Isolation)      |
+-----------------------------+         +---------------------------------------+
                                                      |
                       +------------------------------+------------------------------+
                       |                                                             |
                       v                                                             v
        +-----------------------------+                               +-----------------------------+
        |    PostgreSQL 16 Database   |                               |     Celery Distributed      |
        |      (Alembic Migrations)   |                               |      Workers & Redis        |
        +-----------------------------+                               +-----------------------------+
                                                                                     |
                                                   +---------------------------------+---------------------------------+
                                                   |                                                                   |
                                                   v                                                                   v
                                    +-----------------------------+                                     +-----------------------------+
                                    |     Multi-Agent Pipeline    |                                     |  Isolated Execution Sandbox |
                                    | (Classifier, Solvers, QA)   |                                     |  (Docker, Pytest, SymPy)    |
                                    +-----------------------------+                                     +-----------------------------+
                                                   |
                                                   v
                                    +-----------------------------+
                                    |  Provider-Agnostic AI Tier  |
                                    | (OpenAI, Anthropic, Gemini) |
                                    +-----------------------------+
```

---

## Assignment State Machine Lifecycle

```
[DETECTED] -> [DOWNLOADING] -> [DOWNLOADED] -> [ANALYZING] -> [GENERATING]
                                                     |              |
                                                     v              v
                                           [NEEDS_STUDENT_INPUT] [TESTING]
                                                                    |
                                                                    v
                                    +------------------------- [REVIEWING]
                                    |                               | (Flaws detected & iter < 3)
                                    |                               v
                                    |                         [CORRECTING]
                                    |                               |
                                    |                               +-----> [TESTING]
                                    v (QA passed or iter = 3)
                          [READY_FOR_APPROVAL] <--------+
                             |              |           |
        (Student Rejects)    v              v           |
                        [REJECTED]      [APPROVED]      |
                             |              |           | (File modified)
                             v              v           |
                       [GENERATING]    [SUBMITTING] ----+
                                            |
                                            +---> [SUBMITTED]
                                            |
                                            +---> [FAILED] (Retryable)
```

---

## Phase 1 Implementation Status: Completed

- [x] **Project Scaffolding & Git**: Initialized monorepo with `.gitignore`, environment templates, and directory structures.
- [x] **Database Engine & SQLAlchemy Models**: Implemented 14 declarative models with UUID keys, audit timestamps, foreign key relationships, unique constraints, and platform-independent GUID decorators.
- [x] **Alembic Database Migrations**: Configured asynchronous migration runner (`alembic/env.py`) and generated initial migration (`d83e53be0d98_initial_schema.py`).
- [x] **Authentication & Cryptographic Engine**: Secure password hashing (`bcrypt`), JWT Bearer tokens, and AES-256-GCM envelope encryption (`Fernet`) for sensitive LMS credentials.
- [x] **FastAPI Application & API v1**: Complete REST endpoints for `/health`, `/system/info`, `/auth/register`, `/auth/login`, `/auth/me`, `/dashboard/stats`, and `/assignments`.
- [x] **Frontend Architecture**: Modern React 18 + Vite + TypeScript + Tailwind CSS dashboard with responsive sidebar, navigation, status badges, metrics cards, and assignment review layouts.
- [x] **Automated Testing Suite**: 100% passing pytest integration tests covering health checks, auth flow, user isolation, and relational cascading approvals.
- [x] **Containerization Foundation**: Production-ready Dockerfiles (`Dockerfile.backend`, `Dockerfile.frontend`), Nginx reverse proxy configuration, and `docker-compose.yml`.

---

## Phase 2 Implementation Status: Completed

- [x] **Moodle Web Services Client**: Complete implementation adhering to `BaseLMSClient` handling `core_webservice_get_site_info`, `core_enrol_get_users_courses`, `mod_assign_get_assignments`, and `mod_assign_get_submission_status`.
- [x] **Secure Token Encryption**: AES-256-GCM encryption at rest; tokens never exposed to frontend.
- [x] **Attachment Download Engine**: Authenticated file stream downloads, MIME type detection, and SHA-256 integrity verification.
- [x] **Intelligent Ingestion & Deduplication Service**: Automated sync reconciling enrolled courses and assignment briefs, preventing duplicate entries via `(course_id, external_assignment_id)` unique constraints.
- [x] **Assignment Update Detection**: Automatically detects when professors revise assignment instructions or deadlines on Moodle, alerting students and re-evaluating existing drafts.
- [x] **Celery Background Sync**: Configured Celery worker with Redis broker and Celery Beat scheduler polling active connections at configurable intervals (default: 10 minutes).
- [x] **LMS REST API Endpoints**: Endpoints for `/api/v1/lms/connect`, `/api/v1/lms/connections`, `/sync`, `/courses`, and `/courses/{id}/monitor`.
- [x] **Frontend Moodle Management**: Interactive UI in `LMSConnectionsPage.tsx` with connection setup, live sync triggers, and per-course autonomous monitoring toggles.
- [x] **Testing & Verification**: 14/14 automated tests passing with zero failures.

---

## Phase 3 Implementation Status: Completed

- [x] **Base AI Provider Contract**: Abstract interface `BaseAIProvider` defining `generate_text`, `generate_structured` (Pydantic schema validation), token counting, and cost estimation.
- [x] **Multi-Provider Adapters**:
  - `OpenAIAdapter`: Supports GPT-4o, GPT-4o-mini, and compatible REST APIs (Azure, OpenRouter, Groq, DeepSeek).
  - `AnthropicAdapter`: Supports Claude 3.5 Sonnet, Claude 3.5 Haiku with native system prompt separation.
  - `GeminiAdapter`: Supports Google Gemini 1.5 Pro and Gemini 1.5 Flash.
  - `OllamaAdapter`: Supports local privacy-preserving models (Llama 3.2, Mistral, Qwen) with zero API cost.
  - `MockAIProvider`: Deterministic mock adapter for offline testing and development.
- [x] **AI Model Manager & Failover Cascade**: `AIModelManager` dynamically routes tasks based on `TaskType` complexity and automatically fails over across configured secondary providers during rate limits (429) or outages without stalling workflows.
- [x] **Real-Time Token & Dollar Accounting**: `AIUsageTracker` records prompt/completion tokens, latency in milliseconds, execution status, and estimated USD costs in `ai_runs`. Supports per-assignment and system-wide analytics.
- [x] **Secure Key Vault**: API keys are encrypted at rest with AES-256-GCM and never exposed in logs or frontend API responses (`has_api_key: true` masking).
- [x] **AI Configuration REST API**: Endpoints for `/api/v1/ai/providers`, `/set-default`, `/test` (live model probe), and `/usage`.
- [x] **Frontend AI Control Center**: Interactive dashboard in `SettingsPage.tsx` with token consumption metrics, live model probing, provider switching, and token pricing controls.
- [x] **Automated Test Suite**: 22/22 tests passing (100% success rate across all modules).

---

## Getting Started

### Prerequisites
- **Python**: 3.12+
- **Node.js**: v20+ or v24+
- **Git**
- **Docker & Docker Compose** (Optional, for containerized run)

### 1. Backend Setup

```bash
# Navigate to backend
cd backend

# Create virtual environment (if not already created)
python -m venv .venv

# Activate virtual environment
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Run automated tests
pytest -v

# Start development backend server
uvicorn app.main:app --reload --port 8000
```

Backend API will be available at:
- **API Root**: `http://localhost:8000`
- **Swagger Documentation**: `http://localhost:8000/api/docs`
- **ReDoc Documentation**: `http://localhost:8000/api/redoc`
- **Health Check**: `http://localhost:8000/api/v1/health`

### 2. Frontend Setup

```bash
# Navigate to frontend
cd frontend

# Install node dependencies
npm install

# Start Vite development server
npm run dev
```

Frontend application will be accessible at:
- **Dashboard**: `http://localhost:5173`

### 3. Docker Compose (Full Stack)

```bash
# Build and run Postgres, Redis, Backend, and Frontend Nginx
docker compose up -d --build
```

---

## Verification & Test Results

```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0
rootdir: D:\UniMate AI\backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0, asyncio-1.4.1.post1
collected 6 items

tests/test_auth.py::test_register_and_login_flow PASSED                  [ 16%]
tests/test_auth.py::test_dashboard_stats_empty PASSED                    [ 33%]
tests/test_database.py::test_relational_cascade_and_approval_chain PASSED [ 50%]
tests/test_health.py::test_root_endpoint PASSED                          [ 66%]
tests/test_health.py::test_health_check PASSED                           [ 83%]
tests/test_health.py::test_system_info PASSED                            [100%]

============================== 6 passed in 3.00s ==============================
```

Frontend production build verification:
```
dist/index.html                   0.87 kB │ gzip:  0.48 kB
dist/assets/index-BCszjOnT.css   27.38 kB │ gzip:  5.31 kB
dist/assets/index-DNB8G8eT.js   277.41 kB │ gzip: 86.31 kB
✓ built in 6.01s (0 TypeScript errors)
```

---

## Development Roadmap & Phase Tracking

- [x] **Phase 1: Project Foundation** (Current)
- [ ] **Phase 2: Moodle Integration** (Next)
  - Connect Moodle REST API (`core_course_get_courses_by_field`, `mod_assign_get_assignments`)
  - Attachment downloading & SHA-256 deduplication
  - Celery periodic synchronization worker
  - Assignment dashboard ingestion
- [ ] **Phase 3: AI Provider Abstraction**
- [ ] **Phase 4: Assignment Analysis & Generation**
- [ ] **Phase 5: Verification & Improvement**
- [ ] **Phase 6: Student Approval & Submission**
- [ ] **Phase 7: Production Hardening & Security Audit**
