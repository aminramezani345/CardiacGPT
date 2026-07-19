"""Root router exposed to `adk web` (Step 5 preview).

Replaces the Step 3 bridge (which exposed the anesthesia agent directly). The
root is now a lightweight LlmAgent whose only job is to route each query to the
correct specialist sub-agent. Both specialists therefore appear in `adk web`.
"""
from google.adk.agents import LlmAgent
from typing import Optional

from .surgeon.agent import surgeon_agent
from .anesthesia.agent import anesthesia_agent

# Non-sticky routing: each specialist sets disallow_transfer_to_parent=True (see
# their agent.py), so ADK's Runner does NOT resume on the prior sub-agent between
# turns; it falls back to this root and re-routes every turn. Verified against
# Runner._find_agent_to_run / _is_transferable_across_agent_tree in google-adk 2.5.
root_agent = LlmAgent(
    name="cardiacgpt",
    model="gemini-2.5-flash",
    instruction=(
        "You are CardiacGPT's router. Your ONLY job is to route each user turn to "
        "exactly one specialist; never answer a clinical question yourself. "
        "Transfer to surgeon_agent for the operating surgeon's concerns (pre-op "
        "assessment, graft quality, CPB separation, surgical bleeding, operative "
        "decisions). Transfer to anesthesia_agent for anesthesiology (drug dosing, "
        "hemodynamics, vasopressors, inotropes, airway, extubation). "
        "Re-evaluate routing on EVERY turn: the prior turn's specialist is not "
        "sticky, so when the topic shifts to the other specialty, transfer there."
    ),
    sub_agents=[surgeon_agent, anesthesia_agent],
)


def pick_agent(role: str) -> Optional[LlmAgent]:
    """Select the specialist agent for a signed-in clinician's role (Step 7).

    The websocket already authenticates the clinician, so their role picks the
    specialist directly and we skip the root router's per-turn classification.
    Mirrors the legacy AgentRouter.get_agent_for_role: unsupported roles
    (perfusionist, admin) return None, so main.py sends the same
    "not available" reply the frontend showed before.
    """
    r = (role or "").strip().lower()
    if r == "surgeon":
        return surgeon_agent
    if r == "anesthesiologist":
        return anesthesia_agent
    return None
