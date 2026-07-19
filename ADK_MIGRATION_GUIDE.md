# CardiacGPT: Google ADK Migration Guide (Do It Yourself, Step by Step)

You will revise this repo so the agent layer runs ONLY on Google ADK + Gemini (Vertex AI), then deploy to Cloud Run with gcloud. You type the code; each step ends with a checkpoint you can run. Interview notes are marked [INTERVIEW].

Rule for the whole migration: we only rewrite the agent layer. FastAPI endpoints, auth, database models, ChromaDB data, and the React frontend stay as they are.

## Target folder structure (what backend/ looks like when done)

```
backend/
├── main.py                  # kept, small edits in Step 7
├── database.py              # kept, minus 2 tables in Step 6
├── hipaa_compliance.py      # kept
├── schemas.py               # kept
├── adk_agents/              # NEW: everything ADK lives here
│   ├── __init__.py          # exposes root_agent for `adk web`
│   ├── agent.py             # root router agent (Step 5)
│   ├── shared_tools.py      # patient DB lookup tools both agents use
│   ├── anesthesia/
│   │   ├── __init__.py
│   │   ├── agent.py         # LlmAgent definition
│   │   ├── prompt.py        # system instruction (moved from anesthesia_agent.py)
│   │   └── tools.py         # 8 tools as plain functions (Step 2)
│   └── surgeon/
│       ├── __init__.py
│       ├── agent.py
│       ├── prompt.py
│       └── tools.py         # 12 tools as plain functions (Step 4)
├── rag_system/
│   └── medical_rag_system.py  # edited in Step 3: anthropic -> google-genai
├── agents/                  # OLD: renamed to _OLD_agents_safe_to_delete in Step 8 (reversible)
└── requirements.txt         # rewritten in Step 8
```

What gets DELETED and why:

| File | Why it dies |
|---|---|
| agents/model_provider.py (402 lines) | ADK talks to Gemini natively; no abstraction needed |
| agents/agent_router.py | Replaced by root agent + role check (Step 5) |
| LangGraph graph code in surgeon_agent.py | ADK's Runner IS the tool-calling loop |
| JSON tool schemas in anesthesia_tools.py | ADK generates schemas from Python signatures |
| AgentSession + ConversationMessage tables | Replaced by ADK DatabaseSessionService |

## Step 0: Environment setup (30 min)

1. Create a fresh venv and install:

```bash
cd "Cardiac GPT/backend"
python -m venv .venv && source .venv/bin/activate
pip install google-adk google-genai
```

2. Install gcloud CLI (https://cloud.google.com/sdk/docs/install), then:

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable aiplatform.googleapis.com run.googleapis.com
```

3. Add to backend/.env (and .env.example):

```
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID
GOOGLE_CLOUD_LOCATION=us-central1
```

Remove ANTHROPIC_API_KEY, OPENAI_API_KEY, LLM_PROVIDER lines.

[INTERVIEW] Know why GOOGLE_GENAI_USE_VERTEXAI=TRUE matters: Vertex AI auth uses Application Default Credentials (service accounts, IAM), not API keys, and Vertex AI is covered by Google Cloud's BAA (HIPAA). AI Studio API keys are not.

CHECKPOINT: `python -c "from google.adk.agents import LlmAgent; print('ok')"` prints ok.

## Step 1: Hello ADK (1 hour)

Goal: one trivial agent running in the ADK dev UI before touching real code.

1. Create backend/adk_agents/__init__.py:

```python
from .agent import root_agent
```

2. Create backend/adk_agents/agent.py:

```python
from google.adk.agents import LlmAgent

root_agent = LlmAgent(
    name="cardiacgpt",
    model="gemini-2.5-flash",
    instruction="You are CardiacGPT, an assistant for cardiac surgery teams.",
)
```

3. From backend/ run:

```bash
adk web
```

Open the URL it prints, select cardiacgpt, chat with it.

[INTERVIEW] `adk web` spins up a dev UI with event traces. Learn to read the Events tab: every model call, tool call, and state change is an Event appended to a Session. That vocabulary (Runner, Session, Event, State) is core ADK.

CHECKPOINT: you get a Gemini reply in the dev UI through your Vertex project.

## Step 2: Port the 8 anesthesia tools (half day)

Open agents/anesthesia_tools.py. It has two parts: JSON schema definitions (ANESTHESIA_TOOLS list) and the actual Python functions that execute them. The functions survive; the schemas die.

1. Create adk_agents/anesthesia/tools.py. For each of the 8 tools (calculate_drug_dose, assess_anesthetic_risk, analyze_hemodynamics, recommend_vasopressor, recommend_inotrope, check_drug_allergies, generate_anesthetic_plan, assess_extubation_readiness): copy the implementation function, then rewrite its signature with type hints and a docstring, because ADK builds the tool schema FROM the signature and docstring. Pattern:

```python
def calculate_drug_dose(drug_name: str, weight_kg: float, indication: str) -> dict:
    """Calculate weight-based dose for an anesthesia/cardiac drug.

    Args:
        drug_name: Generic drug name, e.g. propofol, phenylephrine.
        weight_kg: Patient weight in kilograms.
        indication: Clinical indication for the drug.

    Returns:
        dict with dose, units, route, and notes.
    """
    ...  # paste the existing implementation body here
```

2. Return dicts, not strings, wherever possible (ADK passes structured results back to Gemini).

[INTERVIEW] This is the single biggest ADK selling point vs raw SDK calls: no hand-written JSON schemas. Docstring quality = tool-selection quality.

CHECKPOINT: `python -c "from adk_agents.anesthesia.tools import calculate_drug_dose; print(calculate_drug_dose('propofol', 80, 'induction'))"` returns a dict.

## Step 3: Anesthesia agent + RAG on Gemini (half day)

1. Create adk_agents/anesthesia/prompt.py: copy the system prompt string out of agents/anesthesia_agent.py (search for the long instruction text) into a constant ANESTHESIA_INSTRUCTION.

2. Create adk_agents/anesthesia/agent.py:

```python
from google.adk.agents import LlmAgent
from .prompt import ANESTHESIA_INSTRUCTION
from . import tools as t

anesthesia_agent = LlmAgent(
    name="anesthesia_agent",
    model="gemini-2.5-flash",
    description="Handles anesthesiologist queries: dosing, hemodynamics, airway, extubation.",
    instruction=ANESTHESIA_INSTRUCTION,
    tools=[t.calculate_drug_dose, t.assess_anesthetic_risk, t.analyze_hemodynamics,
           t.recommend_vasopressor, t.recommend_inotrope, t.check_drug_allergies,
           t.generate_anesthetic_plan, t.assess_extubation_readiness],
)
```

3. Fix RAG: in rag_system/medical_rag_system.py replace the anthropic import and client with google-genai:

```python
from google import genai
client = genai.Client()  # reads GOOGLE_GENAI_USE_VERTEXAI + project from env
# where it called anthropic messages.create(...):
resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
text = resp.text
```

4. Expose RAG as a tool: add a function search_medical_knowledge(query: str) -> dict in adk_agents/shared_tools.py that wraps MedicalRAGSystem, and add it to the agent's tools list.

[INTERVIEW] "How did you do RAG on GCP?" Answer: ChromaDB retrieval wrapped as an ADK tool, generation on Gemini; and know the managed alternative (Vertex AI RAG Engine) exists.

CHECKPOINT: in `adk web`, ask "dose of phenylephrine for 80 kg patient with post-CPB vasoplegia" and watch it call your tools in the Events tab.

## Step 4: Port the surgeon agent (1 day, the big one)

Open agents/surgeon_agent.py (2,015 lines). Structure: 12 @tool functions, a LangGraph StateGraph with ToolNode + MemorySaver, DB session helpers, and a system prompt.

1. adk_agents/surgeon/tools.py: copy the 12 @tool functions, DROP the @tool decorator, keep type hints and docstrings (they already have them, LangChain required the same thing). Keep the database.py imports; the DB query code inside tools is unchanged.
2. adk_agents/surgeon/prompt.py: copy the system prompt.
3. adk_agents/surgeon/agent.py: same pattern as Step 3, model="gemini-2.5-pro" (surgeon agent does heavier clinical reasoning; flash for anesthesia speed, pro for depth).
4. DO NOT port: StateGraph, add_messages, ToolNode, MemorySaver, the graph-building function, the manual message-window trimming. ADK's Runner does all of it.

[INTERVIEW] Be able to say precisely: "LangGraph makes you build the agent loop as an explicit graph; ADK gives you the loop and you declare agent + tools. I migrated by deleting orchestration and keeping domain logic."

CHECKPOINT: both agents appear in `adk web`; surgeon answers a CABG phase question using a DB tool against your local Postgres.

## Step 5: Root agent and routing (2 hours)

Create the router in adk_agents/agent.py (replacing the Step 1 toy):

```python
from google.adk.agents import LlmAgent
from .anesthesia.agent import anesthesia_agent
from .surgeon.agent import surgeon_agent

root_agent = LlmAgent(
    name="cardiacgpt",
    model="gemini-2.5-flash",
    instruction="Route cardiac surgery questions to the right specialist agent.",
    sub_agents=[surgeon_agent, anesthesia_agent],
)
```

But note: your app knows the user's role from the JWT. LLM routing is wasteful when routing is deterministic. So in production code (Step 7) you will pick surgeon_agent or anesthesia_agent directly from user.role, and keep root_agent mainly for `adk web` testing.

[INTERVIEW] This tradeoff (deterministic routing vs LLM routing, cost and latency vs flexibility) is a classic system-design question for agent platforms.

## Step 6: Sessions and memory (half day)

Today: surgeon uses LangGraph MemorySaver (in-memory, lost on restart) plus custom AgentSession/ConversationMessage tables.

1. Use ADK's DatabaseSessionService pointed at your existing Postgres:

```python
from google.adk.sessions import DatabaseSessionService
session_service = DatabaseSessionService(db_url=os.getenv("DATABASE_URL"))
```

2. ADK creates its own session/event tables. Stop writing to AgentSession and ConversationMessage; mark them deprecated in database.py (delete after deploy works).
3. Session id strategy: one ADK session per user per patient encounter, e.g. session_id = f"{user_id}:{patient_id}".

[INTERVIEW] Session = one conversation (events + state). Learn the three services: InMemorySessionService (dev), DatabaseSessionService (your Cloud SQL), VertexAiSessionService (managed on Agent Engine).

## Step 7: Wire ADK into FastAPI (half day)

In main.py, replace AgentRouter usage (the websocket handler around line 685 and any /api chat endpoints):

```python
from google.adk.runners import Runner
from google.genai import types as genai_types
from adk_agents.surgeon.agent import surgeon_agent
from adk_agents.anesthesia.agent import anesthesia_agent

def pick_agent(role: str):
    return surgeon_agent if role.lower() == "surgeon" else anesthesia_agent

runner = Runner(agent=pick_agent(user.role), app_name="cardiacgpt",
                session_service=session_service)

content = genai_types.Content(role="user", parts=[genai_types.Part(text=user_text)])
async for event in runner.run_async(user_id=str(user.id),
                                    session_id=session_id, new_message=content):
    if event.is_final_response():
        reply = event.content.parts[0].text
```

Keep the websocket protocol identical so the React frontend needs zero changes.

CHECKPOINT: full stack locally: Postgres up, `uvicorn main:app`, frontend `npm run dev`, voice chat page answers via Gemini.

## Step 8: Cleanup (1 hour)

1. DONE: renamed agents/ to _OLD_agents_safe_to_delete (reversible) once nothing imported it; `import agents` now fails. Legacy tests that imported it were moved in alongside as .bak.
2. Rewrite requirements.txt: REMOVE anthropic, openai, langchain*, langsmith. ADD google-adk, google-genai. KEEP fastapi, uvicorn, sqlalchemy, psycopg2-binary, chromadb, pypdf, auth libs.
3. Update .env.example to the Step 0 variables.
4. Run your existing test files, fix imports.

CHECKPOINT: `grep -ri "anthropic\|langchain\|openai" backend/ --include="*.py"` returns nothing (outside old test artifacts you chose to keep).

## Step 9: Deploy to Cloud Run with gcloud (Phase 2, do with me when Steps 0-8 pass)

Preview of what we'll do so you can study ahead:

```bash
# Cloud SQL Postgres + Secret Manager for DATABASE_URL and SECRET_KEY
gcloud sql instances create cardiacgpt-db --database-version=POSTGRES_16 ...
# Containerize backend (we'll write the Dockerfile together)
gcloud run deploy cardiacgpt-api --source . --region us-central1 \
  --add-cloudsql-instances ... --set-secrets ... \
  --service-account cardiacgpt-run@PROJECT.iam.gserviceaccount.com
# Frontend: build and host (Cloud Run or Firebase Hosting)
```

[INTERVIEW] Cloud Run topics to know: service accounts + least-privilege IAM (roles/aiplatform.user for Gemini), Secret Manager vs env vars, min-instances vs cold starts, Cloud SQL connector, and why `adk deploy cloud_run` exists as a shortcut for pure-ADK apps (yours is FastAPI + ADK, so plain gcloud works better).

## Suggested pace

Day 1: Steps 0-1. Day 2: Step 2. Day 3: Step 3. Days 4-5: Step 4. Day 6: Steps 5-6. Day 7: Steps 7-8. Then deployment session.

Docs: https://google.github.io/adk-docs/ (agents, tools, sessions, deploy sections map 1:1 to these steps).
