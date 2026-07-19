# CardiacGPT - Live Vertex Run Runbook (ADK migration, post-Step 8)

Run the migrated backend against **real Vertex AI (project `cardiacgpt-dev`)** and
**real Postgres**, then exercise `/ws/voice-chat/{user_id}` for both clinician roles.

> **Why this runs on your Mac, not in the Claude session:** the Claude sandbox has
> no GCP credentials, is network-firewalled from `*.googleapis.com` (Vertex/OAuth
> return 403), and can't execute your macOS `.venv`. All steps below were designed
> and dry-checked there; you run them locally where creds + Postgres live.

## Already verified offline (so you can trust the code before the live run)
- `requirements.txt` resolves and installs cleanly (google-adk[db]==2.5.0 + asyncpg
  0.31.0 co-install with the Step 8 bumps: websockets 15.0.1, uvicorn 0.51, python-multipart 0.0.32).
- Project gate `test_step5_hardening.py`: **21/21** (non-sticky routing, tool schemas, weight-from-state).
- Supplementary **19/19**: `pick_agent` routing (surgeon/anesthesiologist/unsupported),
  `_to_async_url` driver translation, `main.py` imports with no `agents`/`agent_router`
  leakage, and state_delta seeding (patient_id + weight_kg) persists across a simulated
  restart and flows into dosing (80 kg -> 160 mg).

---

## ✅ FIX ALREADY APPLIED - `sessions` table collision
ADK's `DatabaseSessionService` creates a table literally named **`sessions`**. Your
app's JWT model in `database.py` is also `class Session(Base): __tablename__ = "sessions"`.
On one shared Postgres, whichever runs `create_all` first wins; the other then queries
columns that don't exist and **crashes at runtime** (this breaks either auth or ADK
persistence). It didn't surface offline because sqlite only had ADK's tables.

**This fix is now applied in `backend/adk_agents/session.py`** (backup:
`backend/adk_agents/session.py.livefix.bak`). ADK reads its own database from
`ADK_DATABASE_URL`, falling back to `DATABASE_URL` only when that env var is unset:
```python
ADK_DATABASE_URL = _to_async_url(os.getenv("ADK_DATABASE_URL") or DATABASE_URL)
```
Verified offline (10/10): honored-when-set + async-translated, falls back when unset/empty.
**You must still** create two databases (Step 2) and set both `DATABASE_URL` and
`ADK_DATABASE_URL` (Step 3) - otherwise ADK falls back to the app DB and the collision returns.
*(Alternative, not used: rename the app's JWT table to `auth_sessions` in `database.py`.)*

---

## Step 1 - Google Cloud / Vertex credentials (project `cardiacgpt-dev`)
```bash
# Install gcloud SDK if needed:  https://cloud.google.com/sdk/docs/install
gcloud auth login
gcloud config set project cardiacgpt-dev
gcloud services enable aiplatform.googleapis.com
# Application Default Credentials the ADK/GenAI client reads:
gcloud auth application-default login
gcloud auth application-default set-quota-project cardiacgpt-dev
```
Confirm the account has **Vertex AI User** and access to `gemini-2.5-pro` (surgeon) and
`gemini-2.5-flash` (anesthesia + router) in `us-central1`. `.env` already sets
`GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_PROJECT=cardiacgpt-dev`,
`GOOGLE_CLOUD_LOCATION=us-central1`.

Quick check:
```bash
gcloud ai models list --region=us-central1 >/dev/null && echo "Vertex reachable"
```

## Step 2 - Postgres (two databases per the fix)
```bash
# macOS example:
brew install postgresql@16 && brew services start postgresql@16
createdb cardiacgpt          # app ORM (users, patients, JWT sessions, ...)
createdb cardiacgpt_adk      # ADK conversation sessions (isolated)
# (optional dedicated role)
# psql -c "CREATE ROLE cardiac WITH LOGIN PASSWORD 'cardiac'; GRANT ALL ON DATABASE cardiacgpt,cardiacgpt_adk TO cardiac;"
```

## Step 3 - `backend/.env` (replace the placeholders)
```dotenv
DATABASE_URL=postgresql://$(whoami)@localhost:5432/cardiacgpt
ADK_DATABASE_URL=postgresql://$(whoami)@localhost:5432/cardiacgpt_adk
SECRET_KEY=$(openssl rand -hex 32)
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=cardiacgpt-dev
GOOGLE_CLOUD_LOCATION=us-central1
LLM_PROVIDER=anthropic
```
> The app ORM uses the sync psycopg2 driver from `DATABASE_URL` (bare `postgresql://`
> -> psycopg2). `adk_agents/session.py` translates the ADK URL to `postgresql+asyncpg://`
> automatically, so keep `ADK_DATABASE_URL` as a bare `postgresql://` too.

## Step 4 - Install deps into `backend/.venv`
```bash
cd backend
# Your existing .venv is Python 3.14. If a pinned wheel (e.g. chromadb==1.5.5) has no
# 3.14 wheel, recreate with 3.11/3.12:  python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Step 5 - Seed users + patient
```bash
python init_database.py     # creates surgeon@/anesthesiologist@/perfusionist@hospital.com (pw Test123!) + patients
python seed_test_db.py      # optional: patient_id=1 (John Doe, 80 kg) used by the ws test
```

## Step 6 - Run the FastAPI app
```bash
python main.py              # or: uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Expect the DB banner and `Agents: Surgeon GPT + Anesthesia GPT`, no import errors.

## Step 7 - Exercise `/ws/voice-chat/{user_id}` for both roles
In a second terminal (venv active), from `backend/`:
```bash
python test_ws_voice_chat.py
```
This connects as surgeon then anesthesiologist, selects patient 1, asks a dosing
question, and asserts `agent_type` (surgeon_agent vs anesthesia_agent), plus the
perfusionist "not available" path and a reconnect (session reuse). Override with
`WS_BASE`, `PATIENT_ID`, `*_EMAIL`, `RECV_TIMEOUT` env vars.

## Step 8 - Verify asyncpg-backed persistence in Postgres
```bash
python check_adk_sessions.py
```
Reads the ADK store (`app_name='cardiacgpt'`) via asyncpg and prints each session
`id` (= `user.id:patient_id`), event count, and state - which must contain the seeded
`patient_id` (and `weight_kg`).

---

## Pass criteria
- [ ] `test_ws_voice_chat.py`: surgeon -> `surgeon_agent`, anesthesiologist -> `anesthesia_agent`, perfusionist -> error "not available", reconnect still routes.
- [ ] `check_adk_sessions.py`: >=1 session for app `cardiacgpt`, id `= <user.id>:1`, `events>0`, `state` includes `patient_id` (and `weight_kg`).
- [ ] App logs show `Routing to <role> GPT (ADK)` and no tracebacks.

## Troubleshooting
- **`relation "sessions" ... column ... does not exist` / insert errors** -> the collision fix (top) isn't applied or both DBs point to the same place. Confirm `ADK_DATABASE_URL` is the `cardiacgpt_adk` DB and `session.py` honors it.
- **403 / PermissionDenied from Vertex** -> `gcloud auth application-default login` + quota project `cardiacgpt-dev`; ensure `aiplatform.googleapis.com` enabled and the model is allowlisted in `us-central1`.
- **`google.auth ... DefaultCredentialsError`** -> ADC not set for this shell; re-run Step 1.
- **`ModuleNotFoundError: asyncpg`** -> deps not installed in the active venv (Step 4).
- **Managed Postgres (Supabase/Cloud SQL)** -> append `?sslmode=require` (psycopg2) and for asyncpg set `ADK_DATABASE_URL=postgresql://...&ssl=true` or configure ssl in the DSN.
- **Path has spaces** (`.../GOOGLE ADK  /CardiacGPT-main`) -> quote it or `cd` in steps; the scripts use relative paths so run them from `backend/`.
