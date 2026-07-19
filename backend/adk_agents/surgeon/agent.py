"""Cardiac surgeon specialist agent (Step 4).

Ports the 12 CABG tools from agents/surgeon_agent.py (the LangGraph
CardiacSurgeonAgent) onto a dedicated ADK LlmAgent, alongside the shared RAG
tool. gemini-2.5-pro is chosen for deeper intra-operative reasoning (the
anesthesia agent uses gemini-2.5-flash for OR speed).
"""
from google.adk.agents import LlmAgent

from .prompt import SURGEON_INSTRUCTION
from . import tools as t
from ..shared_tools import search_medical_knowledge

surgeon_agent = LlmAgent(
    name="surgeon_agent",
    model="gemini-2.5-pro",
    description=(
        "Handles cardiac surgeon queries during CABG: pre-op assessment, graft "
        "quality, intra-op dosing, hemodynamics, CPB separation, bleeding, "
        "complications."
    ),
    instruction=SURGEON_INSTRUCTION,
    # Non-sticky routing (Step 5): refuse transfer to parent/peers so the root
    # router re-routes every turn instead of the Runner resuming on this agent.
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
    tools=[
        # Pre-op (4)
        t.get_patient_assessment,
        t.review_preop_labs,
        t.review_surgical_planning,
        t.review_medications,
        # Intra-op (3)
        t.assess_graft_quality,
        t.calculate_drug_dosing,
        t.interpret_hemodynamics,
        # Cross-phase (2)
        t.ask_user_for_value,
        t.emergency_reference,
        # Phase 2 (3)
        t.assess_cpb_separation,
        t.assess_bleeding,
        t.screen_complications,
        # Shared RAG
        search_medical_knowledge,
    ],
)
