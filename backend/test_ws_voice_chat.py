#!/usr/bin/env python3
"""Live WebSocket smoke test for CardiacGPT's ADK /ws/voice-chat/{user_id}.

Exercises BOTH clinician roles end to end against a RUNNING backend, verifying:
  * pick_agent routing   surgeon->surgeon_agent, anesthesiologist->anesthesia_agent
  * unsupported role      perfusionist -> "not available" (pick_agent returns None)
  * patient/weight seeding  select_patient then a dosing question returns a real answer
  * session persistence   reconnect continues the same ADK session (id = user.id:patient_id)

Asserts on the DETERMINISTIC fields (message `type` + `agent_type`), NOT on the
model's free-text answer, so it passes regardless of Gemini wording.

Prereqs: backend running, users+patient seeded (python init_database.py), and the
`websockets` package (already in requirements.txt). Run from backend/:

    python test_ws_voice_chat.py

Overrides (env):
    WS_BASE=ws://localhost:8000 PATIENT_ID=1 \
    SURGEON_EMAIL=surgeon@hospital.com ANES_EMAIL=anesthesiologist@hospital.com \
    PERF_EMAIL=perfusionist@hospital.com RECV_TIMEOUT=90 python test_ws_voice_chat.py
"""
import os, sys, json, asyncio
import websockets

WS_BASE = os.getenv("WS_BASE", "ws://localhost:8000")
PATIENT_ID = int(os.getenv("PATIENT_ID", "1"))
SURGEON_EMAIL = os.getenv("SURGEON_EMAIL", "surgeon@hospital.com")
ANES_EMAIL = os.getenv("ANES_EMAIL", "anesthesiologist@hospital.com")
PERF_EMAIL = os.getenv("PERF_EMAIL", "perfusionist@hospital.com")
RECV_TIMEOUT = float(os.getenv("RECV_TIMEOUT", "90"))  # Vertex/Gemini can be slow

results = []
def check(name, cond, detail=""):
    ok = bool(cond); results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ->  {detail}" if detail else ""))
    return ok

async def recv(ws):
    return json.loads(await asyncio.wait_for(ws.recv(), timeout=RECV_TIMEOUT))

async def send(ws, obj):
    await ws.send(json.dumps(obj))

async def ask(email, question, label):
    """Connect, select patient, ask one question; return the terminal response dict."""
    url = f"{WS_BASE}/ws/voice-chat/{email}"
    async with websockets.connect(url, max_size=None) as ws:
        welcome = await recv(ws)
        check(f"{label}: welcome received", welcome.get("type") == "welcome",
              welcome.get("text", "")[:60])
        await send(ws, {"type": "select_patient", "patient_id": PATIENT_ID})
        sel = await recv(ws)
        check(f"{label}: patient selected", sel.get("type") == "patient_selected",
              sel.get("text", "")[:50])
        await send(ws, {"type": "text", "text": question})
        resp = await recv(ws)
        while resp.get("type") not in ("ai_response", "error"):
            resp = await recv(ws)
        return resp

async def main():
    print(f"Target: {WS_BASE}   patient_id={PATIENT_ID}\n")

    print("=== 1. Surgeon role -> surgeon_agent ===")
    r = await ask(SURGEON_EMAIL, "For this patient, what heparin dose should I give for CPB?", "surgeon")
    if r.get("type") == "error":
        check("surgeon: got ai_response (not error)", False, r.get("text"))
    else:
        check("surgeon: routed to surgeon_agent", r.get("agent_type") == "surgeon_agent", r.get("agent_type"))
        check("surgeon: non-empty answer", bool(r.get("text")), (r.get("text") or "")[:70])

    print("\n=== 2. Anesthesiologist role -> anesthesia_agent ===")
    r = await ask(ANES_EMAIL, "What propofol induction dose do you recommend for this patient?", "anesthesia")
    if r.get("type") == "error":
        check("anesthesia: got ai_response (not error)", False, r.get("text"))
    else:
        check("anesthesia: routed to anesthesia_agent", r.get("agent_type") == "anesthesia_agent", r.get("agent_type"))
        check("anesthesia: non-empty answer", bool(r.get("text")), (r.get("text") or "")[:70])

    print("\n=== 3. Unsupported role (perfusionist) -> not available ===")
    try:
        r = await ask(PERF_EMAIL, "What vasopressor should I start?", "perfusionist")
        check("perfusionist: server replies 'not available'",
              r.get("type") == "error" and "not available" in r.get("text", "").lower(), r.get("text"))
    except Exception as e:
        check("perfusionist: handled", False, f"{type(e).__name__}: {e}")

    print("\n=== 4. Persistence: reconnect continues the same ADK session (user:patient) ===")
    r = await ask(SURGEON_EMAIL, "What was the last dose you calculated? Recompute if needed.", "surgeon-reconnect")
    if r.get("type") == "error":
        check("surgeon reconnect: got ai_response", False, r.get("text"))
    else:
        check("surgeon reconnect: still routed to surgeon_agent", r.get("agent_type") == "surgeon_agent", r.get("agent_type"))

    print("\n" + "=" * 60)
    passed, total = sum(results), len(results)
    print(f"RESULT: {passed}/{total} checks passed")
    print("Now confirm Postgres rows:  python check_adk_sessions.py")
    sys.exit(0 if passed == total else 1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (ConnectionRefusedError, OSError) as e:
        print(f"\n[FAIL] Could not connect to {WS_BASE} - is the backend running?  ({e})")
        sys.exit(2)
