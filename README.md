# CardiacGPT

> AI-powered clinical decision support system for cardiac surgery teams

CardiacGPT is a real-time intelligent assistant built for cardiac surgical teams — surgeons, anesthesiologists, and perfusionists. It provides evidence-based hemodynamic analysis, drug dosing recommendations, and procedural guidance during cardiac operations such as CABG and Aortic Valve Replacement (AVR), with full HIPAA compliance built in.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Getting Started](#getting-started)
  - [Backend Setup](#backend-setup)
  - [Frontend Setup](#frontend-setup)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Agents](#agents)
- [Voice Interface](#voice-interface)
- [HIPAA Compliance](#hipaa-compliance)
- [Scenario System](#scenario-system)
- [Project Structure](#project-structure)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- **Multi-Role AI Agents** — Dedicated AI agents for anesthesiology and surgery, each with specialized clinical knowledge
- **Real-Time Voice Chat** — Hands-free voice interface with wake-word recognition for sterile OR environments
- **Hemodynamic Analysis** — Automatic calculation and interpretation of SVR, CI, MAP, and other critical parameters
- **Drug Dosing Engine** — Weight-based cardiac drug dosing with contraindication checking
- **HIPAA Compliance** — Automatic de-identification of all 18 PHI identifiers before any AI processing
- **Patient Management** — Full patient record system with vitals tracking, labs, imaging, and medications
- **RAG Knowledge Base** — Retrieval-augmented generation over cardiac surgery literature and clinical protocols
- **Teaching Scenarios** — Built-in simulated surgical scenarios (e.g., Vasoplegic Syndrome) for training and evaluation
- **Audit Logging** — Complete conversation history stored for compliance and ML improvement

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (React)                      │
│   Landing | Auth | Dashboard | Data Entry | Voice Chat      │
└────────────────────────────┬────────────────────────────────┘
                             │ REST + WebSocket
┌────────────────────────────▼────────────────────────────────┐
│                       Backend (FastAPI)                      │
│                                                             │
│  ┌─────────────┐  ┌──────────────────────────────────────┐ │
│  │  Auth / JWT │  │           Agent Router                │ │
│  └─────────────┘  └──────┬───────────────────┬───────────┘ │
│                          │                   │             │
│              ┌───────────▼──────┐  ┌─────────▼──────────┐ │
│              │ Anesthesia Agent │  │   Surgeon Agent     │ │
│              │ (Anthropic Claude│  │ (LangGraph + RAG)   │ │
│              └───────────┬──────┘  └─────────┬──────────┘ │
│                          │                   │             │
│              ┌───────────▼───────────────────▼───────────┐ │
│              │   Knowledge Base  │  RAG System (ChromaDB) │ │
│              └───────────────────────────────────────────┘ │
│                                                             │
│  ┌────────────────────────────────────────────────────────┐ │
│  │           HIPAA De-identification Layer                 │ │
│  └────────────────────────────────────────────────────────┘ │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│               PostgreSQL (Supabase)                          │
│  users | patients | vitals | labs | imaging | medications   │
│  agent_sessions | conversation_messages                     │
└─────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite, React Router DOM 7 |
| Backend | FastAPI, Uvicorn, Python 3.12+ |
| Database | PostgreSQL (Supabase), SQLAlchemy 2.0 |
| Auth | JWT (PyJWT), bcrypt |
| AI — Anesthesia | Anthropic Claude (claude-opus/sonnet) |
| AI — Surgeon | LangChain, LangGraph, OpenAI |
| Vector Search | ChromaDB |
| PDF Processing | PyPDF |
| Real-time | WebSocket (FastAPI native) |

---

## Prerequisites

- Python 3.12+
- Node.js 18+
- PostgreSQL database (or a [Supabase](https://supabase.com) project)
- Anthropic API key ([console.anthropic.com](https://console.anthropic.com))
- OpenAI API key (optional, used as fallback)

---

## Getting Started

### Backend Setup

```bash
# 1. Navigate to backend directory
cd "Cardiac GPT/backend"

# 2. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# Edit .env with your database URL and API keys (see Configuration section)

# 5. Initialize the database schema
python init_database.py

# 6. Start the development server
uvicorn main:app --reload --port 8000
```

Backend will be available at `http://localhost:8000`  
Interactive API docs (Swagger UI): `http://localhost:8000/docs`

---

### Frontend Setup

```bash
# 1. Navigate to frontend directory
cd "Cardiac GPT/frontend"

# 2. Install dependencies
npm install

# 3. Start the development server
npm run dev
```

Frontend will be available at `http://localhost:5173`

---

## Configuration

Create a `.env` file inside `Cardiac GPT/backend/` based on `.env.example`:

```env
# Database
DATABASE_URL=postgresql://user:password@host:5432/cardiac_gpt

# Security — generate with: openssl rand -hex 32
SECRET_KEY=your-secret-key-here

# AI Providers
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...          # Optional fallback
```

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `SECRET_KEY` | Yes | JWT signing secret (min 32 chars) |
| `ANTHROPIC_API_KEY` | Yes | Powers the Anesthesia Agent |
| `OPENAI_API_KEY` | No | Fallback LLM provider |
| `LLM_PROVIDER` | No | `anthropic` (default) or `openai` |

---

## API Reference

### Authentication
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/signup` | Register a new user |
| POST | `/api/auth/login` | Login, returns JWT |
| GET | `/api/auth/me` | Get authenticated user info |

### Patients
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/patients` | Create a patient record |
| GET | `/api/patients` | List all patients |
| GET | `/api/patients/{id}` | Full patient details |
| GET | `/api/patients/search/{mrn}` | Search by MRN |

### Clinical Data
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/vital-signs` | Record vital signs (auto-calculates MAP) |
| POST | `/api/upload` | Upload medical files (PDF, DICOM, images) |
| GET | `/uploads/{filename}` | Download an uploaded file |

### Real-time
| Protocol | Endpoint | Description |
|---|---|---|
| WebSocket | `/ws/voice-chat/{user_id}` | Voice chat with AI agent |

### Utilities
| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API info and version |
| GET | `/health` | Health check |

---

## Agents

### Anesthesia Agent
Powered by **Anthropic Claude**. Specializes in intraoperative and post-CPB hemodynamic management.

- Calculates and interprets SVR, CI, MAP, CVP, PAP
- Vasopressor dosing (norepinephrine, vasopressin, epinephrine, methylene blue)
- Vasoplegic syndrome diagnosis and escalation pathway
- Drug interaction and contraindication checking
- Maintains database-backed conversation history per session

### Surgeon Agent
Powered by **LangGraph + OpenAI** with a 12-tool agentic graph.

- CABG graft assessment (LIMA, RIMA, SVG, radial) — flow and PI values
- CPB separation readiness checklist
- Bleeding protocol activation
- Post-CPB complication screening
- Dual RAG knowledge bases: drug database + cardiac surgery research

### Agent Router
Automatically classifies incoming queries by role context and routes to the appropriate agent. Queries are classified into three types:

- **Reporting** — What are the current vitals / graft flows?
- **Asking** — What is the vasopressin dose for this patient?
- **Action** — Wean CPB / start norepinephrine

---

## Voice Interface

The voice chat component runs directly in the browser using the Web Speech API and connects to the backend via WebSocket.

**Wake words**: `"hey gpt"`

**Modes**:
- **Continuous listening** — Always-on, activated by wake word
- **Manual capture** — Press-and-hold to speak

**Features**:
- Hands-free operation suitable for sterile OR environments
- Automatic speech-to-text correction for medical terms (e.g., "BI" → "PI")
- Text-to-speech playback of AI responses
- Patient context selection with quick-select dropdown
- Surgical scenario step tracking for contextualized responses

---

## HIPAA Compliance

CardiacGPT includes a built-in HIPAA de-identification module that runs **before** any patient data is sent to external AI providers.

**Automatically removed / masked**:
- Patient name, DOB (converted to age), MRN, SSN
- Phone numbers, email addresses, geographic data
- Dates linked to the individual, account numbers
- All 18 HIPAA Safe Harbor identifiers

**Additional safeguards**:
- Session IDs replace patient identifiers in AI context
- All AI interactions are audit-logged with timestamps
- JWT tokens expire after 8 hours
- Role-based access control (surgeon, anesthesiologist, perfusionist, admin)
- Passwords hashed with bcrypt

---

## Scenario System

CardiacGPT ships with a **20-step teaching scenario** simulating vasoplegic syndrome in a 75-year-old AVR patient. The scenario is used for both training and system validation.

**Scenario progression includes**:
1. Baseline hemodynamics (MAP 62 mmHg, SVR depressed)
2. Progressive vasodilation (MAP → 50 → 45 mmHg)
3. Norepinephrine dose escalation
4. Vasopressin rescue therapy introduction
5. Methylene blue administration (nitric oxide pathway inhibition)
6. SpO2 artifact recognition (dye effect)
7. Serotonin syndrome screening (patient on preoperative SSRI)
8. Vasopressor wean and stabilization

Database vitals are row-indexed so each scenario step surfaces the correct hemodynamic state when replayed.

---

## Project Structure

```
CardiacGPT_6/
└── Cardiac GPT/
    ├── backend/
    │   ├── main.py                     # FastAPI app entry point + WebSocket
    │   ├── database.py                 # SQLAlchemy models + DB connection
    │   ├── schemas.py                  # Pydantic request/response schemas
    │   ├── hipaa_compliance.py         # PHI de-identification module
    │   ├── init_database.py            # Database initialization script
    │   ├── requirements.txt            # Python dependencies
    │   ├── .env.example                # Environment variable template
    │   ├── adk_agents/                 # Google ADK agents (Gemini on Vertex)
    │   │   ├── agent.py                # Root router + pick_agent(role)
    │   │   ├── session.py              # ADK DatabaseSessionService (ADK_DATABASE_URL)
    │   │   ├── shared_tools.py         # Patient DB tools (both agents)
    │   │   ├── anesthesia/             # anesthesia LlmAgent + prompt + tools
    │   │   └── surgeon/                # surgeon LlmAgent + prompt + tools
    │   ├── knowledge/
    │   │   └── anesthesia_knowledge.py # Drug database + clinical protocols
    │   └── rag_system/
    │       └── medical_rag_system.py   # ChromaDB RAG + research synthesis
    │
    └── frontend/
        ├── src/
        │   ├── App.jsx                 # Root router + auth state
        │   ├── services/api.js         # REST + WebSocket client
        │   └── components/
        │       ├── Auth/               # Login / Signup
        │       ├── Dashboard/          # Patient list + management
        │       ├── DataEntry/          # File upload + manual entry
        │       ├── Landing/            # Marketing landing page
        │       └── VoiceChat/          # Real-time voice assistant UI
        ├── package.json
        └── vite.config.js
```

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m 'Add your feature'`
4. Push to the branch: `git push origin feature/your-feature`
5. Open a Pull Request

Please ensure all changes maintain HIPAA compliance standards and do not expose PHI in logs or AI prompts.

---

## Disclaimer

CardiacGPT is a **clinical decision support tool** and is not a substitute for professional medical judgment. All AI-generated recommendations must be reviewed and approved by qualified healthcare professionals before being acted upon. This software is intended for use by trained medical personnel only.

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
