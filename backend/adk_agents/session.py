# backend/adk_agents/session.py
"""ADK session persistence for CardiacGPT (Migration Step 6).

Replaces the legacy conversation memory:
  - LangGraph MemorySaver in agents/surgeon_agent.py  (in-memory, lost on restart)
  - the custom AgentSession / ConversationMessage tables in database.py

with ADK's DatabaseSessionService, backed by the SAME Postgres. ADK manages its
own session + event tables, so a Session here is one full conversation (ordered
events + mutable state) that survives restarts and is shared across turns.

Session id strategy: one ADK session per user per patient encounter, so a
clinician who resumes a patient continues the same thread:

    session_id = f"{user_id}:{patient_id}"

Async-driver note: DatabaseSessionService builds a SQLAlchemy *async* engine, so
its URL needs an async driver. The app's DATABASE_URL uses a sync driver
(psycopg2) for the ORM in database.py, so we translate only the scheme to
asyncpg here. Add `asyncpg` to requirements in Step 8 (sqlite+aiosqlite is used
only by offline tests).

Step 7 will import get_session_service() + get_or_create_session() to drive the
ADK Runner inside main.py.
"""
from __future__ import annotations

import os
from typing import Optional

from google.adk.sessions import DatabaseSessionService, Session

from database import DATABASE_URL

# Namespaces ADK sessions; must match the Runner's app_name. The Step 5 offline
# gate and the Step 7 Runner both use "cardiacgpt".
APP_NAME = "cardiacgpt"


def _to_async_url(url: str) -> str:
    """Translate the app's sync DATABASE_URL into an async-driver URL for ADK.

    DatabaseSessionService uses SQLAlchemy's async engine; a sync scheme such as
    postgresql:// or postgresql+psycopg2:// would fail there. Only the driver is
    rewritten; host, credentials, and database name are untouched.
    """
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql+psycopg2://"):
        return "postgresql+asyncpg://" + url[len("postgresql+psycopg2://"):]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://"):]
    if url.startswith("postgres://"):  # bare alias some providers emit
        return "postgresql+asyncpg://" + url[len("postgres://"):]
    if url.startswith("sqlite://") and not url.startswith("sqlite+aiosqlite://"):
        return "sqlite+aiosqlite://" + url[len("sqlite://"):]
    return url


# ADK's DatabaseSessionService creates a `sessions` table that collides with
# the app's JWT Session model (database.py). Point ADK at its OWN database when
# ADK_DATABASE_URL is set; otherwise fall back to the app's DATABASE_URL.
ADK_DATABASE_URL = _to_async_url(os.getenv("ADK_DATABASE_URL") or DATABASE_URL)

# Lazily-built singleton. We do NOT construct the service at import time because
# SQLAlchemy resolves (imports) the async DBAPI when the engine is created, and
# asyncpg is not added to requirements until Step 8; deferring keeps this module
# importable everywhere and builds the engine on first real use.
_session_service: Optional[DatabaseSessionService] = None


def get_session_service() -> DatabaseSessionService:
    """Return the process-wide ADK DatabaseSessionService (built on first call)."""
    global _session_service
    if _session_service is None:
        _session_service = DatabaseSessionService(db_url=ADK_DATABASE_URL)
    return _session_service


def make_session_id(user_id, patient_id) -> str:
    """Composite ADK session id: one session per user per patient encounter."""
    return f"{user_id}:{patient_id}"


async def get_or_create_session(user_id, patient_id) -> Session:
    """Fetch this user+patient's ADK session, creating it if it does not exist."""
    service = get_session_service()
    session_id = make_session_id(user_id, patient_id)
    uid = str(user_id)
    existing = await service.get_session(
        app_name=APP_NAME, user_id=uid, session_id=session_id
    )
    if existing is not None:
        return existing
    return await service.create_session(
        app_name=APP_NAME, user_id=uid, session_id=session_id
    )
