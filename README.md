# IT Support Agentic RAG Chatbot

A chat assistant for IT support. It answers from three places and **decides by itself which one to use**:

1. **Your documents** (policies, how-to guides) stored in a local vector database.
2. **Your PostgreSQL database** (tickets, assets, licences) for live facts and counts. Optional.
3. **The web** (DuckDuckGo) as a fallback when the documents are not enough.

The brain can be a **local model** (Ollama, free and private) or **Claude, OpenAI or Groq**. You switch with one line in `.env`.

Everything is wrapped in login, guardrails, rate limits and an admin **usage dashboard**, and it ships with **evals** (test questions with expected answers) and **88 automated tests**.

---

## Contents

1. [What it does](#what-it-does)
2. [How a question is answered](#how-a-question-is-answered)
3. [Tech stack](#tech-stack)
4. [Folder structure](#folder-structure)
5. [Quick start](#quick-start)
6. [Configuration (`.env`)](#configuration-env)
7. [Using the app](#using-the-app)
8. [Database add-on (PostgreSQL)](#database-add-on-postgresql)
9. [Security and guardrails](#security-and-guardrails)
10. [Usage dashboard](#usage-dashboard)
11. [Evals and tests](#evals-and-tests)
12. [API reference](#api-reference)
13. [Production checklist](#production-checklist)
14. [Known limits](#known-limits)
15. [Troubleshooting](#troubleshooting)

---

## What it does

- **Agentic RAG.** Plain RAG always does *search, then answer*. This app **judges** what it found and changes course: it grades the evidence, falls back to the web, rewrites a weak query and retries, and escalates honestly when nothing works.
- **Three sources, chosen per question.** "How do I set up the VPN?" goes to documents. "How many tickets are still open?" goes to the database. "Hello" gets a friendly reply with no search at all.
- **Visible reasoning.** A collapsible **Decision path** panel shows every step the agent took for each answer, and the answer shows its sources (for database answers, the exact SQL).
- **Switchable model.** Local Ollama by default; Claude, OpenAI or Groq by changing a flag.
- **Safe by design.** Login with roles, signed tokens, rate limits, input and output guardrails, a read-only database login, validated uploads and security headers.
- **Measurable.** Token, cost and speed tracking, thumbs up or down on answers, an admin dashboard and a repeatable eval suite.

## How a question is answered

```
Browser (React + TypeScript)
   |  sign-in token
   v
FastAPI  ->  rate limit  ->  service.ask()
                              1. Input guardrails   length, prompt injection, secrets, card numbers
                              2. The agent (LangGraph)
                                    Router decides:  DIRECT | KB | DB
                                    KB:  search documents -> grade -> (weak) web search -> grade
                                                          -> (weak) rewrite query, retry once -> else escalate
                                    DB:  model writes SQL -> safety check -> run read-only
                                                          -> (error) one retry -> else fall back to documents
                              3. Output guardrails  prompt leaks, secrets  (+ optional groundedness check)
                              4. Record             who, source, time, tokens, cost
```

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| Agent | LangGraph |
| Models | Ollama (default), Anthropic Claude, OpenAI, Groq |
| Embeddings | `nomic-embed-text` through Ollama (always local) |
| Vector database | Chroma (stored in a local folder) |
| Web search | DuckDuckGo (`ddgs`, no API key) |
| Database add-on | PostgreSQL, `psycopg`, `sqlglot` (checks the model's SQL) |
| Documents | `pypdf`, `python-docx`, plain text and Markdown |
| Auth | scrypt password hashing (standard library), JWT (`pyjwt`) |
| Usage data | SQLite (`usage.db`) |
| Frontend | React, TypeScript, Vite, `react-markdown` |
| Tooling | `uv` (Python), `npm` (frontend), `pytest` (tests) |

## Folder structure

```
Rag-Application/
  README.md
  backend/
    src/backend/               the Python package
      __init__.py
      config.py                every setting, read from .env
      llm.py                   one door to Ollama / Claude / OpenAI / Groq, counts tokens
      usage.py                 per-question token and cost counter
      guardrails.py            input and output checks
      security.py              login, roles, rate limits, upload checks, security headers
      store.py                 SQLite: users, usage, guardrail events, feedback, eval results
      service.py               guardrails -> agent -> guardrails -> metrics
      workflow.py              the LangGraph agent
      db.py                    PostgreSQL schema description, SQL safety checks, read-only runner
      vectorstore.py           Chroma knowledge base
      websearch.py             DuckDuckGo fallback
      ingestion.py             read and chunk documents
      evals.py                 eval runner
      main.py                  FastAPI endpoints
    data/sample_kb/            demo documents
    evals/cases.jsonl          eval cases
    sql/                       test data for PostgreSQL (optional)
    tests/                     pytest suites
    run.py                     start the server
    ingest_sample_kb.py        load the demo documents
    create_user.py             create users from the command line
    requirements.txt  pyproject.toml  uv.lock  .python-version  .env
    chroma_db/  uploads/  usage.db        created automatically
  frontend/
    index.html  package.json  vite.config.ts  tsconfig*.json
    src/
      main.tsx  App.tsx  api.ts  auth.ts  labels.ts  types.ts  index.css
      components/
        Chat.tsx  Login.tsx  Dashboard.tsx  charts.tsx
        Sidebar.tsx  Message.tsx  TracePanel.tsx  UploadForm.tsx  UploadModal.tsx
```

## Quick start

**You need:** Python 3.10+, Node.js 20.19+ (or 22.12+), [uv](https://docs.astral.sh/uv/), and [Ollama](https://ollama.com). PostgreSQL is optional.

### 1. Models

```bash
ollama pull qwen2.5:7b          # chat model (use llama3.2:3b on a small machine)
ollama pull nomic-embed-text    # embeddings
```

### 2. Backend

```bash
cd backend
uv add -r requirements.txt      # installs everything and records it in pyproject.toml / uv.lock
```

Create `backend/.env` (full list in [Configuration](#configuration-env)):

```env
USE_LOCAL=true
OLLAMA_MODEL=qwen2.5:7b

JWT_SECRET=paste-a-generated-secret-here
ADMIN_USERNAME=admin
ADMIN_PASSWORD=choose-at-least-10-characters
```

Generate the secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Load the demo documents and start the API:

```bash
uv run python ingest_sample_kb.py
uv run python run.py            # http://127.0.0.1:8000
```

The first start creates the admin user from `ADMIN_USERNAME` and `ADMIN_PASSWORD`.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

Open http://localhost:5173 and sign in as the admin.

### 4. Optional: one port for everything

```bash
cd frontend && npm run build
cd ../backend && uv run python run.py     # UI and API both at http://127.0.0.1:8000
```

### Add more users

```bash
cd backend
uv run python create_user.py alice --role user
uv run python create_user.py bob --role admin
```

## Configuration (`.env`)

Everything is read from `backend/.env` once at startup. **Restart the backend after changing it.**

### Choose the model (set exactly one to `true`)

| Setting | Default | Meaning |
|---|---|---|
| `USE_LOCAL` | `true` if nothing is set | Ollama on your machine |
| `USE_CLAUDE` | `false` | Anthropic Claude (needs `ANTHROPIC_API_KEY`) |
| `USE_OPENAI` | `false` | OpenAI (needs `OPENAI_API_KEY`) |
| `USE_GROQ` | `false` | Groq (needs `GROQ_API_KEY`) |
| `OLLAMA_HOST` | `http://localhost:11434` | Where Ollama runs |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Local chat model |
| `OLLAMA_THINK` | empty | `false` turns off "thinking" on reasoning models (faster) |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Always runs on Ollama. Changing it means deleting `chroma_db/` and re-ingesting |
| `ANTHROPIC_MODEL` | `claude-haiku-5-5` | Claude model |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Groq model |

Two flags on at once, or a cloud flag without its key, stops the app at startup with a clear message.

### Agent

| Setting | Default | Meaning |
|---|---|---|
| `MAX_RETRIES` | `1` | How many times a weak search may be rewritten and retried |
| `TOP_K` | `4` | Document chunks retrieved per question |
| `CHROMA_DIR` | `./chroma_db` | Where the vector database is stored |

### Database (leave `DATABASE_URL` empty to switch it off)

| Setting | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | empty | `postgresql://USER:PASSWORD@HOST:PORT/DATABASE` |
| `DB_ALLOWED_TABLES` | `employees,assets,tickets,software_licenses` | The only tables the model may query |
| `DB_MAX_ROWS` | `50` | Most rows any query may return |
| `DB_TIMEOUT_MS` | `5000` | How long a query may run |
| `MAX_SQL_RETRIES` | `1` | Rewrites allowed after a rejected or failed query |

### Security

| Setting | Default | Meaning |
|---|---|---|
| `JWT_SECRET` | **required** | Signs sign-in tokens. At least 32 characters. The app will not start without it |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | `admin`, none | Used once to create the first admin when no users exist |
| `TOKEN_TTL_MINUTES` | `480` | How long a sign-in lasts |
| `RATE_LIMIT_PER_MINUTE` | `20` | Questions per user per minute |
| `LOGIN_MAX_FAILURES` | `5` | Failed logins per address and username per 15 minutes |
| `MAX_UPLOAD_MB` | `10` | Largest uploaded document |
| `CORS_ORIGINS` | the two local dev addresses | Websites allowed to call the API |
| `ENABLE_DOCS` | `false` | Interactive `/docs` page. Keep off outside your own machine |

### Guardrails and usage

| Setting | Default | Meaning |
|---|---|---|
| `GUARDRAILS` | `true` | Master switch |
| `MAX_QUESTION_CHARS` | `1000` | Longest accepted question |
| `BLOCK_PROMPT_INJECTION` | `true` | Block messages that try to override the instructions |
| `REDACT_SENSITIVE` | `true` | Remove card numbers, keys and passwords from input and output |
| `GROUNDEDNESS_CHECK` | `false` | Ask the model whether the sources support each answer (one extra model call per answer) |
| `STORE_QUESTIONS` | `true` | Keep a redacted copy of each question for the dashboard |
| `COST_PER_MILLION_INPUT`, `COST_PER_MILLION_OUTPUT` | `0` | Your provider's prices in dollars, for the cost estimate |

## Using the app

- **Sign in.** Everything needs a login. There are two roles:

  | | user | admin |
  |---|---|---|
  | Ask questions, rate answers | yes | yes |
  | See the decision path and sources | yes | yes |
  | Upload documents | no | yes |
  | Usage dashboard | no | yes |

- **Ask a question.** The answer shows a coloured badge for where it came from (Private KB, Database, External web, Direct, Blocked) and the **Decision path** panel on the right lists each step. Click any earlier answer to see its path. Use 👍 or 👎 to rate it.
- **Upload documents (admin).** Use **＋ Documents** or the 📎 button. PDF, Word, text and Markdown files are split into chunks, embedded and searchable straight away.
- **Switch models.** Change the `USE_*` flags in `.env`, restart the backend. The sidebar shows the active model.

## Database add-on (PostgreSQL)

1. In pgAdmin 4, create a database named `it_support`.
2. In its Query Tool run `sql/it_support_seed.sql` (tables and test data), then `sql/it_support_readonly_role.sql` (a login that can only read those four tables).
3. Add to `.env`:

   ```env
   DATABASE_URL=postgresql://copilot_ro:copilot_ro_pass@localhost:5432/it_support
   ```

4. Restart. The sidebar should say **Database connected**. Try *"How many tickets are still open, by priority?"* (with the test data: 17 open, P1 2, P2 7, P3 8).

How it stays safe: the model only writes a query. Before it runs, the code checks that it is **one `SELECT`**, uses only allowed tables, has no risky functions, and has a row limit. It then runs in a **read-only transaction** with a timeout, using a login that has no write rights at all. Use your own read-only login and a short table list for real data.

## Security and guardrails

**Security**

- Passwords are hashed with scrypt. Wrong user and wrong password give the same message. Repeated failures lock the login for 15 minutes.
- Sign-in tokens are signed, expire, and the user's role and active status are re-checked in the database on every request, so disabling a user works immediately.
- Per-user rate limit on questions. Admin-only upload and dashboard.
- Uploads: admin only, size limit, allowed types only, the file's real first bytes must match its type, unique stored names.
- Security headers on every response, strict CORS, `/docs` closed by default.
- Errors shown to users are generic. Details go to the server log.

**Guardrails**

- *Input:* empty or over-long messages, prompt-injection patterns (including tricks with invisible or full-width characters), and removal of secrets, card numbers (Luhn-checked) and SSN-like numbers before anything reaches the model or the web search.
- *Output:* answers that contain our internal prompt text are withheld; secrets and card numbers are redacted.
- *Optional groundedness check:* a second model call asks whether the answer is supported by the sources, and adds a warning if not.
- Stored questions also have emails and phone numbers removed.

These checks are **heuristics**. They stop common problems, but a determined attacker can phrase around a pattern. They are one layer next to login, the read-only database and output checks, not a guarantee.

## Usage dashboard

Admins open **Dashboard** from the chat header. It shows, for the last 7 or 30 days:

- questions, active users, average and 95th-percentile response time
- tokens used (in and out), model calls and an estimated cost
- questions blocked by guardrails, and errors
- where answers came from, and average speed per source
- guardrail and security events (blocked, redacted, failed logins, uploads)
- top users, recent questions (redacted), and the share of helpful ratings
- the latest eval results, failing cases, and the trend across runs

Data is stored in `backend/usage.db` (SQLite). Eval runs are not counted as usage.

## Evals and tests

**Tests** need no model and no database:

```bash
cd backend
uv run pytest -q          # 88 tests: guardrails, SQL safety, login and roles, rate limits,
                          # uploads, token counting, metrics, eval runner
```

**Evals** run real questions through the real pipeline and check the results. Load the demo documents (and the test database) first:

```bash
uv run python -m backend.evals                        # all cases
uv run python -m backend.evals --category database    # one category
uv run python -m backend.evals --judge                # also check groundedness (extra model calls)
uv run python -m backend.evals --label "after-model-change"
```

Each case in `backend/evals/cases.jsonl` is one JSON line:

```json
{"id":"kb-vpn","category":"documents","question":"How do I connect to the company VPN from home?","expect_source":"private_kb","must_include":["vpn.novaretail.example","MFA"]}
```

| Field | Meaning |
|---|---|
| `expect_source` | The source the answer must come from (a name or a list) |
| `forbid_source` | Sources that must not be used |
| `must_include` | Text the answer must contain (`a\|b` means either) |
| `must_not_include` | Text the answer must not contain |
| `pad_to` | Pad the question to N characters (to test the length limit) |

The command exits with status 1 when the pass rate is below `--min-pass` (default 0.8), so it can gate a release. Results are saved and appear in the dashboard. Run the evals **whenever you change the model, the prompts or the documents**.

## API reference

| Method and path | Who | Purpose |
|---|---|---|
| `GET /api/healthz` | anyone | Is the server up |
| `POST /api/auth/login` | anyone | `{username, password}` returns a token |
| `GET /api/auth/me` | signed in | Current user and role |
| `GET /api/health` | signed in | Model, Ollama, knowledge base and database status |
| `POST /api/chat` | signed in | `{question}` returns answer, source, decision path, citations, request id |
| `POST /api/feedback` | signed in | `{request_id, rating: 1 or -1}` for your own answers |
| `POST /api/ingest` | admin | Upload a document (multipart `file`) |
| `GET /api/admin/metrics?days=7` | admin | Dashboard data |

Send the token as `Authorization: Bearer <token>`.

## Production checklist

- [ ] A long random `JWT_SECRET`, `.env` never committed, strong admin password
- [ ] Serve over **HTTPS** (put the app behind a reverse proxy such as nginx or Caddy)
- [ ] `CORS_ORIGINS` lists only your real site; `ENABLE_DOCS=false`
- [ ] A **read-only** database login and a short `DB_ALLOWED_TABLES`; use views to hide private columns
- [ ] Set `COST_PER_MILLION_*` if you use a paid model
- [ ] Run `uv run pytest` and the evals before each release
- [ ] Back up `usage.db`, `chroma_db/` and `uploads/`
- [ ] Review the dashboard for blocked questions and failed logins

## Known limits

- **Model quality decides answer quality.** A small local model can write weak SQL and misjudge evidence. The retry loop helps but cannot fix a weak model. Use a larger model or Claude for the database route if needed.
- **Guardrails are pattern based** (see above).
- **Rate limits and login lockouts live in memory.** They reset on restart and are per process, so they are not shared if you run several workers. Behind a reverse proxy, the client address seen by the app is the proxy's unless you configure forwarding.
- **No per-user data filtering.** Everyone who can sign in can ask about everything in the allowed database tables, so questions like "my tickets" are not supported. Expose only data all users may see.
- **The sign-in token is kept in the browser tab's `sessionStorage`**, which JavaScript on the page can read. React escapes content by default, but avoid adding code that inserts raw HTML.
- **SQLite** is fine for a team's usage data. At large scale move users and metrics to PostgreSQL.
- The audit trail keeps the first 220 characters of generated SQL in the decision path. The full SQL is shown with the answer but is not stored.
- Scanned PDFs without text need OCR before upload.

## Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| App will not start: `JWT_SECRET is missing...` | Add a 32+ character `JWT_SECRET` to `.env` |
| App will not start: `No users exist yet...` | Set `ADMIN_PASSWORD` (10+ characters) for the first start |
| `Set only ONE of USE_LOCAL / ...` | Two model flags are `true`. Turn one off |
| Cannot sign in, or `429 Too many failed attempts` | Wrong password, or locked for 15 minutes after repeated failures. Restart the backend to clear it in development |
| Every request returns 401 after a while | The token expired. Sign in again |
| Red Ollama dot, answers fail | Start Ollama and check `ollama list` shows both models |
| `ModuleNotFoundError: No module named 'backend'` | Run with `uv run ...`, not plain `python` |
| `cannot import name 'db' from 'backend'` | `db.py` is missing from `backend/src/backend/` |
| Database shows "offline" | Check PostgreSQL is running, the URL, the password, and port 5432 |
| `permission denied for table ...` | Re-run `sql/it_support_readonly_role.sql` after re-running the seed script |
| Everything falls back to documents or the web | The knowledge base is empty (run `ingest_sample_kb.py`), or the model judged the evidence weak |
| `npm create vite` or `npm install` fails | Check `node --version` is 20.19+ |
| Browser shows a CORS error | Use `npm run dev` (it proxies `/api`), or add your site to `CORS_ORIGINS` |
| Evals fail on documents or database cases | Load the demo documents and the test database first |

---

**Docs:** the build guide that explains every file, line by line, lives alongside this project. Part 9 covers security, guardrails, the dashboard and evals.
