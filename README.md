# Project Thoth

> A human-governed AI knowledge system that captures expert know-how, publishes only approved knowledge, and routes unanswered questions to the right subject-matter expert.

**Portfolio project:** T-Mobile x GIX hackathon proof of concept  
**Outcome:** 96.7 / 100 on the final capability benchmark  
**Stack:** Next.js, FastAPI, PostgreSQL, Supabase pgvector, OpenRouter

## Why this product exists

Important operational knowledge is often fragmented across people, documents, and chat threads. Employees either spend time finding the right expert or accept an answer without knowing whether it is current and approved.

Project Thoth turns that problem into a governed knowledge lifecycle:

```mermaid
flowchart LR
    A[SME onboarding] --> B[Structured interview]
    B --> C[Material ingestion]
    C --> D[Knowledge synthesis]
    D --> E[SME review]
    E --> F[Admin approval]
    F --> G[Approved knowledge base]
    G --> H[Grounded answer + attribution]
    G --> I[Clarify ambiguous question]
    G --> J[Route to SME or admin]
```

The key product decision was to optimize for **trust, traceability, and safe escalation**, not for answering every question.

## What the prototype demonstrates

| Product capability | What a user can do |
|---|---|
| Capture expertise | Create an SME profile, run a structured interview, and upload supporting material |
| Govern knowledge | Synthesize a draft, edit it, and pass it through SME and admin approval |
| Retrieve safely | Ask questions against approved knowledge only, with source attribution and a disclaimer |
| Handle uncertainty | Receive a clarifying question when intent is vague |
| Escalate intelligently | Route a question to one or more relevant SMEs, or to an administrator when no match exists |
| Evaluate objectively | Exercise the same workflow through a standardized 17-endpoint benchmark API |

## Evidence and results

The final benchmark covered all eight required capabilities. The system scored **96.7 / 100**, including full credit for onboarding, interview, material upload, synthesis, approval, grounded Q&A, and clarification. Routing scored 5 / 6 because one benchmark prompt had conflicting expected behavior across two sections.

See [benchmark results](docs/benchmark-results.md) for the score breakdown and the trade-off behind the one missed routing case.

## My contribution

**Sienna Zhang - Backend & AI lead / system integrator**

- Built and integrated the FastAPI backend and the 17 benchmark endpoints.
- Implemented the LLM-backed interview, synthesis, grounded Q&A, clarification, and routing flows.
- Connected persistent knowledge storage and vector retrieval through Supabase and pgvector.
- Added automated benchmark and quality-evaluation scripts, then used failures to tighten retrieval and routing behavior.
- Integrated team branches, fixed API-contract gaps, and prepared deployment configuration.

This was a four-person team project. See [credits and project notice](NOTICE.md) for the full team and scope statement.

## Architecture at a glance

```mermaid
flowchart TB
    UI[Next.js role-based UI] --> API[FastAPI REST API]
    API --> WF[Interview and approval workflows]
    API --> QA[Query decision engine]
    WF --> LLM[OpenRouter LLMs]
    WF --> DB[(Supabase PostgreSQL)]
    QA --> VEC[pgvector retrieval]
    VEC --> DB
    QA --> LLM
    QA --> OUT[Answer / Clarification / Routing]
```

Three interfaces separate responsibilities:

- **Employee:** asks questions and sees approved, attributed answers.
- **SME:** contributes expertise and reviews synthesized knowledge.
- **Administrator:** performs the final publication gate and handles unmatched escalations.

For the data model and decision logic, read [architecture](docs/architecture.md). The benchmark contract is in [API specification](docs/api-specification.md).

## Repository structure

```text
.
|-- frontend/            # Next.js interfaces for employees, SMEs, and admins
|-- backend/             # FastAPI application, domain routers, AI and retrieval logic
|   `-- tests/           # Unit and behavior tests for all core capabilities
|-- database/            # PostgreSQL schema and pgvector search function
|-- scripts/             # Benchmark and LLM quality-evaluation utilities
|-- docs/                # Architecture, setup, benchmark evidence, and case study
`-- render.yaml          # Backend deployment blueprint
```

## Run locally

Prerequisites: Python 3.11+, Node.js 18+, a Supabase project with pgvector, and an OpenRouter API key.

```bash
# Database: run database/schema.sql in the Supabase SQL editor

# Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8000

# Frontend, in another terminal
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Open `http://localhost:3000`; API documentation is available at `http://localhost:8000/docs`.

Detailed environment variables and database setup are documented in [setup](docs/setup.md).

## Test

```bash
cd backend
pytest -q
```

The tests mock external services and cover authentication, SME onboarding, interviews, materials, knowledge approval, clarification, grounded answers, and routing.

## Prototype boundaries

This repository is an educational proof of concept, not a production T-Mobile system. A production release would need tenant isolation, row-level security, enterprise identity, encrypted secret management, audit retention, content lifecycle policies, observability, and formal model-risk evaluation. The current database setup prioritizes rapid demonstration and must not be used with sensitive enterprise data.

Read the fuller product narrative in [portfolio case study](docs/portfolio-case-study.md).

