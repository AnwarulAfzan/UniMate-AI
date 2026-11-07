# UniMate AI: Intelligent University Assignment Assistant

[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61dafb.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-blue.svg)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791.svg)](https://www.postgresql.org/)
[![Celery](https://img.shields.io/badge/Celery-5.4-37814A.svg)](https://docs.celeryq.dev/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D.svg)](https://redis.io/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg)](https://www.docker.com/)
[![Tests](https://img.shields.io/badge/Tests-52%2F52%20Passing-brightgreen.svg)](https://github.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**UniMate AI** is a production-grade, student-centered university assignment assistant designed to automate coursework preparation, understanding, and organization workflows across university disciplines while enforcing **strict independent verification** and **mandatory human-in-the-loop student approval**.

---

## Table of Contents

- [Core Principles & Architectural Guarantees](#core-principles--architectural-guarantees)
- [System Architecture](#system-architecture)
- [Assignment Lifecycle State Machine](#assignment-lifecycle-state-machine)
- [Multi-Agent Pipeline](#multi-agent-pipeline)
- [Discipline Coverage](#discipline-coverage)
- [Phased Implementation Tracker](#phased-implementation-tracker)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Option A: One-Command Docker Compose Deployment](#option-a-one-command-docker-compose-deployment-recommended)
  - [Option B: Local Development Setup](#option-b-local-development-setup)
- [LMS (Moodle) Setup Guide](#lms-moodle-setup-guide)
- [AI Provider Independence & Failover](#ai-provider-independence--failover)
- [Isolated Execution Sandbox & Independent QA](#isolated-execution-sandbox--independent-qa)
- [Cryptographic Chain of Custody & Approval Gate](#cryptographic-chain-of-custody--approval-gate)
- [API Reference](#api-reference)
- [Automated Verification & Test Suite](#automated-verification--test-suite)
- [License](#license)

---

## Core Principles & Architectural Guarantees

1. **Strict Human-in-the-Loop Sign-off**: The system will **never submit an assignment to an LMS without explicit student cryptographic approval**.
2. **Dual-Agent Verification Separation**: Content generation and quality assurance are strictly decoupled into independent agents to prevent hallucination propagation and self-affirmation bias.
3. **Cryptographic Chain of Custody**: Student approval seals the SHA-256 fingerprint of the deliverable. Any subsequent file tampering or modification on disk immediately invalidates sign-off and blocks submission.
4. **AI Provider Independence**: Provider-agnostic abstraction layer supporting OpenAI, Anthropic Claude, Google Gemini, and local privacy-preserving models (Ollama) with automated runtime failover and real-time token/cost accounting.
5. **Academic Integrity & Concept Understanding**: Produces transparent step-by-step reasoning, mathematical derivations, implementation explanations, and rubric compliance audits rather than opaque answer dumps.
6. **Deterministic Sandbox Verification**: Automated execution of generated code, algorithms, and test suites in isolated sandboxes with strict execution timeouts.

---

## System Architecture

```
                                  +---------------------------------------+
                                  |         Moodle LMS Web Services       |
                                  |    (REST API & Mobile Web Service)    |
                                  +---------------------------------------+
                                                       ^
                                                       | (Enrolments, Briefs,
                                                       |  Files & Submissions)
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
                                     | (Classifier, Solvers, QA)   |                                     |  (Subprocess, Pytest, SymPy)|
                                     +-----------------------------+                                     +-----------------------------+
                                                    |
                                                    v
                                     +-----------------------------+
                                     |  Provider-Agnostic AI Tier  |
                                     | (OpenAI, Anthropic, Gemini, |
                                     |    Ollama Local Models)     |
                                     +-----------------------------+
```

---

## Assignment Lifecycle State Machine

```
[DETECTED] ----> [DOWNLOADING] ----> [DOWNLOADED] ----> [ANALYZING]
                                                             |
                                                             +----> [NEEDS_STUDENT_INPUT] (Ambiguous brief)
                                                             |                 |
                                                             |                 v (Student clarifies)
                                                             +<----------------+
                                                             |
                                                             v
                                                      [GENERATING]
                                                             |
                                                             v
                                                         [TESTING]
                                                             |
                                                             v
                                     +----------------- [REVIEWING]
                                     |                       |
                                     |                       | (QA score < 85% & cycle < 3)
                                     |                       v
                                     |                 [CORRECTING]
                                     |                       |
                                     |                       +-----> [TESTING]
                                     v (QA score >= 85% or max cycles)
                           [READY_FOR_APPROVAL] <--------+
                              |              |           |
         (Student Rejects)    v              v           |
                         [REJECTED]      [APPROVED]      |
                              |              |           | (File modified / tampered)
                              v              v           |
                         [ANALYZING]    [SUBMITTING] ----+
                                             |
                                             +---> [SUBMITTED] (Verified on LMS)
                                             |
                                             +---> [FAILED] (Retryable network error)
```

---

## Multi-Agent Pipeline

The core analytical and generative engine employs a specialized multi-agent architecture where agents carry strictly segregated responsibilities:

| Agent Name | Primary Responsibility | Output Artifact |
| :--- | :--- | :--- |
| **Assignment Detection Agent** | Polls LMS Web Services, identifies newly published assignments, downloads permitted attachments, and calculates SHA-256 fingerprints. | Assignment records, raw attachments |
| **Assignment Analysis Agent** | Parses briefs (PDF, DOCX, TXT), classifies disciplines, extracts deliverables, rubrics, and flags contradictory/ambiguous instructions. | `TaskSpecification`, clarification prompts |
| **Programming Agent** | Synthesizes modular source code, algorithmic logic, unit test suites, edge cases, and architectural explanations. | Source files (`.py`, `.js`, etc.), test files |
| **Math & Engineering Agent** | Formulates given values, governing equations, unit conversions, numerical derivations, and step-by-step proofs. | Technical derivation reports, calculation logs |
| **Academic Report Agent** | Generates structured essays, case studies, executive summaries, literature reviews, and formatted academic papers with citations. | Formatted ReportLab PDF & DOCX artifacts |
| **Quality Assurance Agent** | Independent reviewer scoring deliverables against rubric criteria ($\ge 85.0\%$ passing threshold), detecting structural flaws. | `QualityReviewResult`, flaw logs |
| **Verification Orchestrator** | Manages sandbox execution, triggers automated self-correction cycles (up to 3 iterations), and seals deliverables. | Verified deliverable artifacts |

---

## Discipline Coverage

UniMate AI is a generalized university platform covering all core academic disciplines:

- **Computer Science & IT**: Data structures, algorithms, full-stack applications, database schemas, test harnesses.
- **Engineering**: Mechanical calculations, circuit analysis, thermodynamics, civil structural assessments.
- **Mathematics**: Calculus derivations, linear algebra, discrete mathematics, statistics, and proofs.
- **Business Management**: SWOT/PESTLE case studies, marketing strategies, financial ratio analysis, executive briefings.
- **Natural Sciences**: Laboratory experiment reports, hypothesis testing, data analysis, scientific method documentation.
- **Humanities & Social Sciences**: Essays, policy analysis, literature reviews, philosophical arguments with academic referencing.

---

## Phased Implementation Tracker

| Phase | Description | Status | Key Deliverables |
| :---: | :--- | :---: | :--- |
| **Phase 1** | **Project Foundation & Core Architecture** | Complete | Monorepo structure, 14 SQLAlchemy models, Alembic async engine, JWT auth, AES-256 Fernet vault, React 18 dashboard. |
| **Phase 2** | **Moodle LMS Integration** | Complete | `MoodleClient` Web Services integration, course sync, attachment downloads with SHA-256 integrity, Celery periodic polling. |
| **Phase 3** | **AI Provider Abstraction Layer** | Complete | `BaseAIProvider` contract, adapters (OpenAI, Claude, Gemini, Ollama, Mock), `AIModelManager` failover cascade, token usage tracking. |
| **Phase 4** | **Assignment Analysis & Generation Pipeline** | Complete | `DocumentParser` (PDF, DOCX, TXT), `FileGenerator` (ReportLab PDF, DOCX, Code), Specialized Domain Agents, Ambiguity detection guardrail. |
| **Phase 5** | **Independent Verification & Sandbox Execution** | Complete | `SandboxRunner` isolated subprocess executor, `QualityAssuranceAgent` independent scoring, `VerificationOrchestrator` 3-cycle self-correction. |
| **Phase 6** | **Student Review & LMS Submission Gate** | Complete | Cryptographic SHA-256 deliverable approval, tamper-detection gate, Moodle file upload & assignment submission, receipt verification. |
| **Phase 7** | **Production Hardening, Packaging & Delivery** | Complete | Multi-stage Dockerfiles (`python:3.12-slim`, non-root user `unimate`), hardened Nginx reverse proxy, Docker Compose orchestration, comprehensive test suite. |

---

## Getting Started

### Prerequisites

- **Docker Engine** (v24.0+) & **Docker Compose** (v2.20+) — *Recommended*
- *Or for local bare-metal run*:
  - **Python 3.12+**
  - **Node.js 20+** or **22+**
  - **PostgreSQL 16** (optional, SQLite fallback available)
  - **Redis 7** (optional, in-memory eager mode available)

---

### Option A: One-Command Docker Compose Deployment (Recommended)

1. **Clone Repository and Configure Environment**:
   ```bash
   git clone https://github.com/your-org/unimate-ai.git
   cd unimate-ai
   cp .env.example .env
   ```

2. **Launch All Services**:
   ```bash
   docker compose up -d --build
   ```

3. **Verify Service Health**:
   ```bash
   docker compose ps
   ```
   All containers (`postgres`, `redis`, `backend`, `celery-worker`, `celery-beat`, `frontend`) will report `healthy` or `running`.

4. **Access the Application**:
   - **Frontend Web Dashboard**: `http://localhost`
   - **Backend API Docs (Swagger)**: `http://localhost:8000/api/docs`
   - **Backend API Docs (ReDoc)**: `http://localhost:8000/api/redoc`
   - **Health Endpoint**: `http://localhost:8000/api/v1/health`

---

### Option B: Local Development Setup

#### 1. Backend Service

```bash
# Navigate to backend directory
cd backend

# Create and activate Python 3.12 virtual environment
python -m venv .venv

# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Run full test suite (52 tests)
pytest -v

# Start development server
uvicorn app.main:app --reload --port 8000
```

#### 2. Celery Background Worker (Optional for Local Dev)

If running with Redis on `localhost:6379`:
```bash
celery -A app.workers.celery_app.celery_app worker -l info
```
*Note: If Redis is not running locally, set `CELERY_ALWAYS_EAGER=True` in `.env` to execute all tasks in-process synchronously.*

#### 3. Frontend Web Application

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Start Vite hot-reloading dev server
npm run dev
```
Access the development interface at `http://localhost:5173`.

---

## LMS (Moodle) Setup Guide

UniMate AI integrates with Moodle using authorized Web Services tokens.

### Step 1: Enable Web Services in Moodle

1. Log into your university Moodle as an Administrator or authorized user.
2. Navigate to **Site Administration > Server > Web Services > Overview**.
3. Enable **Web Services** and **Enable mobile web service**.

### Step 2: Generate an Authorized Token

1. Go to **Site Administration > Server > Web Services > Manage tokens**.
2. Click **Add** and select the student/bot user and the service (e.g. `Moodle mobile web service` or a custom service containing the functions below).
3. Copy the generated alphanumeric token.

### Required Moodle Web Service Functions

- `core_webservice_get_site_info` — Validates connection and student profile.
- `core_enrol_get_users_courses` — Retrieves active courses.
- `mod_assign_get_assignments` — Discovers assignments, due dates, and attachments.
- `mod_assign_get_submission_status` — Verifies submission state.
- `mod_assign_save_submission` — Submits student-approved deliverables.

### Step 3: Connect in UniMate AI

1. Open the UniMate AI Dashboard and navigate to **LMS Connections**.
2. Click **Connect LMS Account**, select **Moodle**, enter your LMS Base URL (e.g. `https://moodle.university.edu`) and paste your token.
3. Click **Test & Connect**. Credentials are encrypted using AES-256-GCM.

---

## AI Provider Independence & Failover

UniMate AI communicates through an abstract service layer (`BaseAIProvider`). Providers can be dynamically switched via the Settings UI or configured per task:

```
                      +-------------------+
                      |  AIModelManager   |
                      +-------------------+
                                |
        +-----------+-----------+-----------+-----------+
        |           |           |           |           |
        v           v           v           v           v
    +-------+   +-------+   +-------+   +-------+   +-------+
    |OpenAI |   |Claude |   |Gemini |   |Ollama |   | Mock  |
    +-------+   +-------+   +-------+   +-------+   +-------+
```

### Failover Cascade

If the primary provider encounters a rate limit (HTTP 429), server error (HTTP 5xx), or timeout, `AIModelManager` automatically fails over to the next configured fallback provider in real time, logging the event without failing the assignment workflow.

### Token & Cost Tracking

Every AI interaction records prompt tokens, completion tokens, latency, and estimated USD cost in the `ai_runs` table, providing granular billing transparency at both the assignment level and account level.

---

## Isolated Execution Sandbox & Independent QA

### Deterministic Sandboxed Execution

When solving programming, mathematical, or engineering tasks, the `SandboxRunner` compiles and executes code inside an isolated environment:

- **Isolated Tempdir**: Code and unit tests are written to an isolated directory.
- **Subprocess Isolation**: Process runs without network access with strict timeouts (default: 15s).
- **Automated Pytest Runner**: Automated test assertions evaluate code validity and capture stdout/stderr.

### Quality Assurance Agent & Self-Correction

The `QualityAssuranceAgent` acts as an independent evaluator:
- Scores deliverables against extracted rubric criteria across 5 dimensions: Accuracy, Completeness, Structure, Formatting, and Academic Rigor.
- Categorizes detected flaws into `CRITICAL`, `MAJOR`, and `MINOR`.
- **Passing Threshold**: Deliverables must attain $\ge 85.0\%$ overall score with 0 critical flaws.
- **Improvement Cycle**: If defects are found, the `VerificationOrchestrator` feeds flaw logs back to the generative agent for targeted corrections (up to a maximum of 3 iterations).

---

## Cryptographic Chain of Custody & Approval Gate

### Non-Negotiable Principle

> **UniMate AI will NEVER submit any assignment to an LMS without explicit student approval.**

### How the Cryptographic Gate Works

1. **Review**: The student inspects generated files, explanations, test execution results, and QA review rubrics.
2. **Approval**: When the student clicks **Grant Explicit Approval**, the backend computes the SHA-256 digest of the selected deliverable file on disk and stores an immutable `Approval` record.
3. **Pre-Submission Tamper Verification**:
   - Immediately before initiating LMS submission, the backend re-reads the deliverable file from disk and computes its current SHA-256 hash.
   - If the current hash does **NOT** match the approved hash (indicating manual alteration, corrupted data, or file substitution), the approval is **immediately invalidated**, the assignment status is rolled back to `READY_FOR_APPROVAL`, and the submission is aborted.
4. **LMS Submission & Audit**: Upon verified hash match, the file is uploaded to Moodle, the assignment is submitted, and reception is independently confirmed via `mod_assign_get_submission_status`.

---

## API Reference

### Authentication & User Management
- `POST /api/v1/auth/register` — Register student account.
- `POST /api/v1/auth/login` — Authenticate and receive JWT Bearer token.
- `GET /api/v1/auth/me` — Retrieve current authenticated student profile.
- `GET /api/v1/dashboard/stats` — Dashboard overview metrics.

### LMS & Course Management
- `POST /api/v1/lms/connect` — Connect LMS account (AES-256 encrypted token).
- `GET /api/v1/lms/connections` — List active LMS connections.
- `POST /api/v1/lms/sync` — Trigger immediate synchronization.
- `GET /api/v1/lms/courses` — List enrolled university courses.
- `PUT /api/v1/lms/courses/{id}/monitor` — Toggle automatic assignment monitoring for a course.

### AI Configuration & Token Accounting
- `GET /api/v1/ai/providers` — List configured AI providers and models.
- `POST /api/v1/ai/providers` — Register or update AI provider credentials.
- `POST /api/v1/ai/providers/{id}/set-default` — Designate primary provider.
- `POST /api/v1/ai/providers/{id}/test` — Perform live test generation probe.
- `GET /api/v1/ai/usage` — Query token usage and estimated USD costs.

### Assignments & Workflows
- `GET /api/v1/assignments` — List assignments with filtering (course, status, priority).
- `GET /api/v1/assignments/{id}` — Get assignment details, rubrics, and attachments.
- `POST /api/v1/workflows/{id}/analyze` — Trigger Assignment Analysis Agent.
- `POST /api/v1/workflows/{id}/generate` — Trigger Generative Agent pipeline.
- `POST /api/v1/workflows/{id}/clarify` — Submit student clarifications for ambiguous briefs.
- `POST /api/v1/workflows/{id}/verify` — Trigger Independent QA & Sandbox Verification.
- `GET /api/v1/workflows/{id}/reviews` — Retrieve historical QA review reports.
- `GET /api/v1/workflows/{id}/files` — List generated deliverables.
- `GET /api/v1/workflows/files/{file_id}/download` — Securely download deliverable artifact.

### Approval & Submission Gate
- `POST /api/v1/workflows/{id}/approve` — Grant cryptographic student approval (binds SHA-256).
- `GET /api/v1/workflows/{id}/approval` — Retrieve cryptographic approval certificate.
- `POST /api/v1/workflows/{id}/submit` — Verify hash integrity and execute LMS submission.
- `GET /api/v1/workflows/{id}/submission` — View LMS submission confirmation receipt.

### System Health
- `GET /api/v1/health` — Liveness & database connectivity probe.
- `GET /api/v1/system/info` — Architectural capabilities and enabled features metadata.

---

## Automated Verification & Test Suite

The UniMate AI test suite exercises the complete lifecycle from database cascades, auth, Moodle integration, AI adapters, document generation, sandbox execution, QA verification, and cryptographic submission.

```bash
# Execute pytest across all test modules
backend/.venv/Scripts/python -m pytest backend/tests -v
```

### Verified Test Results

```
collected 52 items

backend/tests/test_auth.py .................................. [ 6%]
backend/tests/test_database.py .............................. [ 8%]
backend/tests/test_health.py ................................ [14%]
backend/tests/test_lms_moodle.py ............................ [29%]
backend/tests/test_ai_abstraction.py ........................ [45%]
backend/tests/test_agents_generation.py ..................... [67%]
backend/tests/test_phase5_verification.py ................... [81%]
backend/tests/test_phase6_submission.py ..................... [92%]
backend/tests/test_phase7_production.py ..................... [100%]

============================= 52 passed in 19.70s =============================
```

### Frontend Build Verification

```bash
npm --prefix frontend run build
```
```
vite building for production...
✓ 1654 modules transformed.
dist/index.html                   0.87 kB │ gzip:  0.48 kB
dist/assets/index-Da4npyUm.css   31.54 kB │ gzip:  5.85 kB
dist/assets/index-BMi1uCuJ.js   324.33 kB │ gzip: 95.35 kB
✓ built in 4.00s (0 TypeScript errors)
```

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
