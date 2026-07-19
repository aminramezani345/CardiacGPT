"""Anesthesia specialist agent (Step 3).

The 8 clinical tools that lived temporarily on the root agent (Step 2) now
live here, alongside the shared RAG tool. gemini-2.5-flash is chosen for OR
speed (the surgeon agent uses gemini-2.5-pro for deeper reasoning).
"""
from google.adk.agents import LlmAgent

from .prompt import ANESTHESIA_INSTRUCTION
from . import tools as t
from ..shared_tools import search_medical_knowledge

anesthesia_agent = LlmAgent(
    name="anesthesia_agent",
    model="gemini-2.5-flash",
    description="Handles anesthesiologist queries: dosing, hemodynamics, airway, extubation.",
    instruction=ANESTHESIA_INSTRUCTION,
    # Non-sticky routing (Step 5): refuse transfer to parent/peers so the root
    # router re-routes every turn instead of the Runner resuming on this agent.
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
    tools=[
        t.calculate_drug_dose,
        t.assess_anesthetic_risk,
        t.analyze_hemodynamics,
        t.recommend_vasopressor,
        t.recommend_inotrope,
        t.check_drug_allergies,
        t.generate_anesthetic_plan,
        t.assess_extubation_readiness,
        search_medical_knowledge,
    ],
)
