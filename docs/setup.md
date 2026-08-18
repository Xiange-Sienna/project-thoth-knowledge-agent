# Local setup

## Prerequisites

- Python 3.11 or later
- Node.js 18 or later
- A Supabase project with the `vector` extension available
- An OpenRouter API key

## 1. Initialize the database

Open the Supabase SQL editor and run `database/schema.sql` once. The script creates the prototype tables, indexes, and `match_approved_knowledge` vector-search function.

The included schema is intended for local evaluation. Review and enable row-level security before using it outside a disposable prototype environment.

## 2. Configure and run the backend

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Set these values in `backend/.env`:

| Variable | Purpose |
|---|---|
| `OPENROUTER_API_KEY` | Chat and embedding model access |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_KEY` | Supabase API key for the local prototype |
| `BENCHMARK_API_KEY` | Shared local demo key used by the frontend and evaluation scripts (legacy variable name) |
| `ALLOWED_ORIGIN` | Frontend origin, normally `http://localhost:3000` |

Start the API:

```bash
uvicorn main:app --reload --port 8000
```

OpenAPI documentation is available at `http://localhost:8000/docs`.

## 3. Configure and run the frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Set `NEXT_PUBLIC_API_KEY` to the same local demo value used for `BENCHMARK_API_KEY`. Open `http://localhost:3000`.

## 4. Run automated tests

The unit tests mock external AI and database calls.

```bash
cd backend
pytest -q
```

## 5. Run the local capability evaluation

With the backend running, expose the same demo key to the evaluation process. The script retains its original filename for compatibility:

```bash
# macOS/Linux
export BENCHMARK_API_KEY=your-local-demo-key
python scripts/benchmark_test.py

# PowerShell
$env:BENCHMARK_API_KEY='your-local-demo-key'
python scripts/benchmark_test.py
```

Run commands from the repository root. `THOTH_BASE_URL` can override the default `http://localhost:8000/api/v1` target.
