# Project Thoth Architecture

## System context

Project Thoth is a three-role knowledge workflow: employees consume approved answers, subject-matter experts contribute and review knowledge, and administrators control final publication.

```mermaid
flowchart LR
    Employee --> UI[Next.js UI]
    SME --> UI
    Admin --> UI
    UI --> API[FastAPI API]
    API --> DB[(Supabase PostgreSQL)]
    API --> VEC[pgvector search]
    API --> LLM[OpenRouter models]
    VEC --> DB
```

## Backend modules

| Module | Responsibility |
|---|---|
| `routers/smes.py` | Create and retrieve SME profiles |
| `routers/interviews.py` | Manage interview sessions and follow-up turns |
| `routers/materials.py` | Ingest supporting text and files |
| `routers/knowledge.py` | Synthesize, edit, approve, reject, and publish knowledge |
| `routers/query.py` | Decide between clarification, retrieval, routing, and escalation |
| `routers/auth.py` | Protect evaluation and role-specific endpoints |
| `routers/system.py` | Health and evaluation-state maintenance |
| `db.py` | Persistence and vector-search access |
| `ai.py` | Chat and embedding model adapters |

## Knowledge lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft: synthesize
    Draft --> SMEApproved: SME approves
    Draft --> Rejected: SME rejects
    SMEApproved --> Approved: admin approves
    SMEApproved --> Rejected: admin rejects
    Approved --> [*]: searchable
```

The employee query path can retrieve only `Approved` entries. This prevents raw interviews and unreviewed synthesis from appearing in user answers.

## Query decision flow

```mermaid
flowchart TD
    Q[Question] --> A{Ambiguous?}
    A -- yes --> C[Ask clarification]
    A -- no --> D{Broad domain routing intent?}
    D -- yes --> R[Match SME expertise]
    D -- no --> E[Embed and search approved knowledge]
    E --> F{Relevant evidence?}
    F -- yes --> G[Grounded answer + sources + disclaimer]
    F -- no --> R
    R --> H{SME match?}
    H -- yes --> I[Route to SME candidates]
    H -- no --> J[Escalate to administrator]
```

## Data model

Core entities are `smes`, `interviews`, `interview_turns`, `materials`, `knowledge_entries`, `query_sessions`, and `query_logs`. `knowledge_entries.embedding` is indexed through pgvector and searched by `match_approved_knowledge`.

## Model strategy

- A higher-capability chat model handles interview follow-ups, synthesis, and grounded answers.
- A smaller model handles lightweight classification where appropriate.
- A dedicated embedding model converts approved knowledge and questions into 1,536-dimensional vectors.
- Each LLM-backed evaluation response records token usage so cost can be considered alongside quality.

## Security boundary

The current implementation is a prototype. The database schema and demo-key flow are optimized for a time-boxed demonstration. Production use requires SSO, authorization policies, row-level security, tenant isolation, managed secrets, audit retention, data-classification controls, and ongoing adversarial evaluation.
