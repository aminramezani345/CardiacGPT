"""Tools shared across CardiacGPT agents.

search_medical_knowledge wraps the ChromaDB-backed MedicalRAGSystem (cardiac
drug monographs + research evidence) and exposes it as an ADK tool. Retrieval
is ChromaDB; generation runs on Gemini via Vertex AI (see
rag_system/medical_rag_system.py). Later this module will also hold the shared
patient-DB lookup tools used by both the anesthesia and surgeon agents.
"""
import os
from typing import Any, Dict, Optional

# The ChromaDB collections live under backend/scraper/, NOT the RAG module's
# default paths (./drug_knowledge_db, ./cardiac_research_chunked_db). Resolve
# them from this file so they hold regardless of the process CWD.
#   drug_knowledge_db          -> collection "cardiac_drugs"           (78 vecs)
#   cardiac_research_chunked_db-> collection "cardiac_research_chunked" (672 vecs)
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DRUG_DB = os.path.join(_BACKEND_DIR, "scraper", "drug_knowledge_db")
_RESEARCH_DB = os.path.join(_BACKEND_DIR, "scraper", "cardiac_research_chunked_db")

# Lazy singleton: MedicalRAGSystem loads the ChromaDB collections (and DB
# handles) at construction, so build it once on first tool call, not at import.
_rag_system = None


def _get_rag():
    global _rag_system
    if _rag_system is None:
        from rag_system.medical_rag_system import MedicalRAGSystem
        _rag_system = MedicalRAGSystem(drug_db_path=_DRUG_DB, research_db_path=_RESEARCH_DB)
    return _rag_system


def search_medical_knowledge(query: str) -> Dict[str, Any]:
    """Search cardiac drug monographs and research evidence for a clinical question.

    Use for pharmacology, mechanism-of-action, and evidence questions that the
    calculation tools do not cover (e.g. "mechanism of methylene blue in
    vasoplegia", "evidence for vasopressin post-CPB").

    Args:
        query: The clinical question, in natural language.

    Returns:
        dict with the synthesized answer and any source identifiers. On failure
        returns {"error": "..."} so the model can fall back gracefully instead
        of the tool call raising.
    """
    try:
        rag = _get_rag()
        return rag.answer_surgical_query(query, patient_context={})
    except Exception as e:  # ChromaDB / DB / model errors must not crash the call
        return {"error": f"medical knowledge search unavailable: {e}"}


def resolve_patient_weight(
    weight_kg: Optional[float] = None,
    tool_context=None,
) -> Optional[float]:
    """Resolve patient weight (kg) uniformly for every dosing tool.

    Both agents' dosing tools call this so weight is sourced the same way.
    Order (state-first with explicit override):
      1. An explicit weight_kg argument (a hypothetical or a correction) wins.
      2. Else the charted weight in ADK session state ("weight_kg"), seeded per
         patient encounter (patient_id/weight_kg).
      3. Else None, so the caller can ask for a weight instead of crashing on
         arithmetic against None.
    """
    if weight_kg is not None:
        return float(weight_kg)
    if tool_context is not None:
        state_weight = tool_context.state.get("weight_kg")
        if state_weight is not None:
            return float(state_weight)
    return None
