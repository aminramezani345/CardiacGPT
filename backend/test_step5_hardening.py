"""Step 5 pass-check: router hardening + weight reconciliation.

Offline, deterministic, NO Gemini/Vertex call required. Run from backend/:

    DATABASE_URL=sqlite:///./cardiac_gpt_test.db python test_step5_hardening.py

Exits 0 if every check passes, 1 otherwise.
"""
import os, sys, io, warnings, contextlib

warnings.filterwarnings("ignore")
os.environ.setdefault("DATABASE_URL", "sqlite:///./cardiac_gpt_test.db")

# Import the agent tree quietly (database.py prints a banner at import).
with contextlib.redirect_stdout(io.StringIO()):
    from google.adk.agents import LlmAgent
    from google.adk.flows.llm_flows.auto_flow import AutoFlow
    from google.adk.flows.llm_flows.single_flow import SingleFlow
    from google.adk.tools import FunctionTool
    from google.adk.runners import InMemoryRunner
    from google.adk.sessions import Session
    from google.adk.events import Event
    from google.genai import types
    from adk_agents.agent import root_agent
    from adk_agents.surgeon.agent import surgeon_agent
    from adk_agents.anesthesia.agent import anesthesia_agent
    from adk_agents.anesthesia import tools as at
    from adk_agents.surgeon import tools as st

results = []
def check(name, cond, detail=""):
    results.append(bool(cond))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  ->  {detail}" if detail else ""))

class Ctx:
    """Stand-in for ADK ToolContext: only .state is read by the tools."""
    def __init__(self, state): self.state = state

def get_params(fn):
    """Return (properties, required) across ADK schema formats."""
    decl = FunctionTool(fn)._get_declaration()
    js = getattr(decl, "parameters_json_schema", None)
    if js:
        return list(js.get("properties", {}).keys()), list(js.get("required", []) or [])
    p = decl.parameters
    return list((p.properties or {}).keys()), list(p.required or [])

print("=== 1. Router: specialists non-sticky, root still routes ===")
for a in (surgeon_agent, anesthesia_agent):
    check(f"{a.name}: transfer to parent+peers disallowed",
          a.disallow_transfer_to_parent and a.disallow_transfer_to_peers)
    check(f"{a.name}: uses SingleFlow (pure responder)",
          isinstance(a._llm_flow, SingleFlow), type(a._llm_flow).__name__)
check("root cardiacgpt: uses AutoFlow (routes)",
      isinstance(root_agent._llm_flow, AutoFlow), type(root_agent._llm_flow).__name__)
check("root cardiacgpt: keeps both specialists as sub_agents",
      [s.name for s in root_agent.sub_agents] == ["surgeon_agent", "anesthesia_agent"],
      str([s.name for s in root_agent.sub_agents]))

print("\n=== 2. Tool schemas: tool_context hidden, weight_kg optional ===")
for label, fn in [("anesthesia.calculate_drug_dose", at.calculate_drug_dose),
                  ("anesthesia.generate_anesthetic_plan", at.generate_anesthetic_plan),
                  ("surgeon.calculate_drug_dosing", st.calculate_drug_dosing)]:
    props, req = get_params(fn)
    check(f"{label}: tool_context not exposed to Gemini", "tool_context" not in props, str(props))
    check(f"{label}: weight_kg present and optional",
          "weight_kg" in props and "weight_kg" not in req, f"required={req}")

print("\n=== 3. Weight resolution: chart by default, explicit override, no crash ===")
r = at.calculate_drug_dose("propofol", tool_context=Ctx({"weight_kg": 80}))
check("anesthesia: fills weight from session state (80kg -> 160mg)",
      r.get("weight") == 80 and r.get("total_dose_mg") == 160.0, str(r.get("total_dose_mg")))
r = at.calculate_drug_dose("propofol", weight_kg=90, tool_context=Ctx({"weight_kg": 80}))
check("anesthesia: explicit arg overrides state (90kg -> 180mg)",
      r.get("weight") == 90 and r.get("total_dose_mg") == 180.0, str(r.get("total_dose_mg")))
r = at.calculate_drug_dose("propofol")
check("anesthesia: no weight -> clean error dict (no crash)", isinstance(r, dict) and "error" in r)

r = st.calculate_drug_dosing(Ctx({"weight_kg": 80}), "heparin")
check("surgeon: fills weight from session state (80kg heparin 24000-32000U)",
      "80.0 kg" in r and "24000-32000" in r, r.splitlines()[0])
r = st.calculate_drug_dosing(Ctx({}), "heparin")
check("surgeon: missing state weight -> error string (was a TypeError crash)",
      isinstance(r, str) and "No patient weight" in r)
r = st.calculate_drug_dosing(Ctx({"weight_kg": 80}), "heparin", weight_kg=100)
check("surgeon: explicit arg overrides state (100kg heparin 30000-40000U)",
      "100.0 kg" in r and "30000-40000" in r, r.splitlines()[0])

print("\n=== 4. Runner re-routes to root every turn (stickiness fixed) ===")
def sess(author):
    ev = Event(author=author, invocation_id="inv1",
               content=types.Content(role="model", parts=[types.Part(text="prior answer")]))
    return Session(app_name="cardiacgpt", user_id="u1", id="s1", events=[ev])
runner = InMemoryRunner(agent=root_agent, app_name="cardiacgpt")
for spec in ("surgeon_agent", "anesthesia_agent"):
    nxt = runner._find_agent_to_run(sess(spec), root_agent)
    check(f"after {spec} replied, next turn goes to root", nxt.name == "cardiacgpt", nxt.name)
# Contrast: an unflagged tree would stay stuck (proves the flags are what fix it)
sticky_sub = LlmAgent(name="surgeon_agent", model="gemini-2.5-flash")
sticky_root = LlmAgent(name="cardiacgpt", model="gemini-2.5-flash", sub_agents=[sticky_sub])
stuck = runner._find_agent_to_run(sess("surgeon_agent"), sticky_root)
check("control: without the flags it stays stuck (confirms the bug + the fix)",
      stuck.name == "surgeon_agent", stuck.name)

print("\n" + "=" * 52)
passed, total = sum(results), len(results)
print(f"RESULT: {passed}/{total} passed")
sys.exit(0 if passed == total else 1)
