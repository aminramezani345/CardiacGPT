#!/usr/bin/env python3
"""Confirm asyncpg-backed ADK session persistence in Postgres.

Reads the session store DatabaseSessionService writes (app_name='cardiacgpt') and
prints each session's id, user_id, event count, and mutable state - which must
contain the seeded patient_id (and weight_kg) after a /ws/voice-chat text turn.

Run from backend/ AFTER exercising the websocket:
    python check_adk_sessions.py
Uses ADK_DATABASE_URL if set, else DATABASE_URL (driver suffix stripped for asyncpg).
"""
import os, re, json, asyncio
from dotenv import load_dotenv
load_dotenv()
import asyncpg

APP_NAME = "cardiacgpt"

def to_asyncpg_dsn(url: str) -> str:
    if not url:
        raise SystemExit("Set ADK_DATABASE_URL or DATABASE_URL first.")
    url = re.sub(r"^postgres(ql)?\+\w+://", "postgresql://", url)
    url = re.sub(r"^postgres://", "postgresql://", url)
    if url.startswith("sqlite"):
        raise SystemExit(f"This checker is for Postgres; got: {url}")
    return url

async def main():
    dsn = to_asyncpg_dsn(os.getenv("ADK_DATABASE_URL") or os.getenv("DATABASE_URL"))
    print("Connecting (asyncpg):", re.sub(r"//[^@]*@", "//***:***@", dsn))
    conn = await asyncpg.connect(dsn)
    try:
        tabs = [r["tablename"] for r in await conn.fetch(
            "select tablename from pg_tables where schemaname='public' "
            "and tablename = any($1::text[])",
            ["sessions", "events", "app_states", "user_states"])]
        print("ADK tables present:", tabs)
        rows = await conn.fetch(
            "select id, user_id, state, create_time, update_time "
            "from sessions where app_name=$1 order by update_time desc", APP_NAME)
        print(f"\nADK sessions for app '{APP_NAME}': {len(rows)}")
        ok = 0
        for r in rows:
            state = r["state"]
            if isinstance(state, str):
                try: state = json.loads(state)
                except Exception: pass
            ev = await conn.fetchval(
                "select count(*) from events where app_name=$1 and session_id=$2",
                APP_NAME, r["id"])
            seeded = isinstance(state, dict) and "patient_id" in state
            ok += seeded
            print(f"  id={r['id']!r} user_id={r['user_id']!r} events={ev}")
            print(f"     state={state}")
            print(f"     [{'PASS' if seeded else 'WARN'}] patient_id persisted in state"
                  + ("" if seeded else "  (send a text turn first)"))
        print(f"\n{ok}/{len(rows)} sessions carry seeded patient_id state.")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(main())
