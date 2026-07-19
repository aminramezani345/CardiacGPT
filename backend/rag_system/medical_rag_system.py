# smart_medical_rag.py
"""
Smart RAG System for Cardiac Surgery
- Understands natural surgical queries
- Queries database for patient data
- Retrieves research/drug evidence
- Synthesizes complete answers
"""

import os
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import re

try:
    import chromadb
except ImportError as e:
    raise ImportError("chromadb is required for the RAG system (pip install chromadb)") from e

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError as e:
    raise ImportError("google-genai is required for the RAG system (pip install google-genai)") from e

from dotenv import load_dotenv
load_dotenv()

class MedicalRAGSystem:
    """
    Intelligent RAG system that understands surgical context
    """
    
    def __init__(
        self,
        drug_db_path="./drug_knowledge_db",
        research_db_path="./cardiac_research_chunked_db"
    ):
        """Initialize Smart RAG"""
        
        # LLM for synthesis
        # Vertex AI via Application Default Credentials. genai.Client() reads
        # GOOGLE_GENAI_USE_VERTEXAI + GOOGLE_CLOUD_PROJECT/LOCATION from env.
        self.llm = genai.Client()
        self.model = "gemini-2.5-flash"
        
        # Knowledge bases
        self.drug_client = chromadb.PersistentClient(path=drug_db_path)
        self.drug_collection = self.drug_client.get_collection("cardiac_drugs")
        
        self.research_client = chromadb.PersistentClient(path=research_db_path)
        self.research_collection = self.research_client.get_collection("cardiac_research_chunked")
        
        # Database connection (for patient data)
        try:
            from database import SessionLocal, Patient, PatientVitalsHistory, PatientLabResult, PatientImaging
            self.db_available = True
            self.SessionLocal = SessionLocal
            self.Patient = Patient
            self.PatientVitalsHistory = PatientVitalsHistory
            self.PatientLabResult = PatientLabResult
            self.PatientImaging = PatientImaging
        except:
            self.db_available = False
            print("⚠️  Database not available - patient data queries disabled")
        
        print("✅ Smart RAG initialized")
        print(f"   Drugs: {self.drug_collection.count()}")
        print(f"   Research: {self.research_collection.count()} chunks")
        print(f"   Database: {'Connected' if self.db_available else 'Not available'}")
    
    # ==================== QUERY UNDERSTANDING ====================
    # Modify this method to better classify surgical queries and extract relevant parameters (e.g. graft type, flow values)
    def classify_query_intent(self, query: str) -> Dict[str, Any]:
        """
        Understand what the surgeon is asking for
        """
        
        query_lower = query.lower()
        
        intent = {
            "type": "general",
            "needs_patient_data": False,
            "needs_research": False,
            "needs_drug_info": False,
            "clinical_action": None
        }
        
        # CPB Separation queries
        if any(kw in query_lower for kw in ['separation', 'ready for cpb', 'come off bypass', 'wean', 'separate from cpb']):
            intent['type'] = 'cpb_separation'
            intent['needs_patient_data'] = True
            intent['needs_research'] = True
            intent['clinical_action'] = 'assess_separation'
        
        # Graft assessment queries
        elif any(kw in query_lower for kw in ['graft flow', 'lima flow', 'svg flow', 'pi', 'pulsatility']):
            intent['type'] = 'graft_assessment'
            intent['needs_research'] = True
            intent['clinical_action'] = 'assess_graft'
            
            # Extract flow and PI if provided
            numbers = re.findall(r'\d+(?:\.\d+)?', query)
            if len(numbers) >= 2:
                intent['flow'] = float(numbers[0])
                intent['pi'] = float(numbers[1])
                
                # Detect graft type
                if 'lima' in query_lower:
                    intent['graft_type'] = 'LIMA'
                elif 'rima' in query_lower:
                    intent['graft_type'] = 'RIMA'
                elif 'svg' in query_lower:
                    intent['graft_type'] = 'SVG'
                elif 'radial' in query_lower:
                    intent['graft_type'] = 'Radial'
        
        # Drug/medication queries
        elif any(kw in query_lower for kw in ['drug', 'medication', 'dose', 'contraindication', 'interaction']):
            intent['type'] = 'drug_query'
            intent['needs_drug_info'] = True
        
        # Complication screening
        elif any(kw in query_lower for kw in ['complication', 'afib', 'bleeding', 'aki', 'infection']):
            intent['type'] = 'complication'
            intent['needs_patient_data'] = True
            intent['needs_research'] = True
        
        # Patient status/assessment
        elif any(kw in query_lower for kw in ['patient', 'assessment', 'review', 'status', 'check']):
            intent['type'] = 'patient_assessment'
            intent['needs_patient_data'] = True
        
        # Hemodynamics
        elif any(kw in query_lower for kw in ['hemodynamic', 'blood pressure', 'bp', 'hypotensive', 'map', 'hr']):
            intent['type'] = 'hemodynamics'
            intent['needs_research'] = True
        
        return intent
    
    # ==================== PATIENT DATA RETRIEVAL ====================
    
    def get_patient_vitals(self, patient_id: int) -> Optional[Dict]:
        """Get latest patient vitals from database"""
        
        if not self.db_available:
            return None
        
        db = self.SessionLocal()
        try:
            vitals = db.query(self.PatientVitalsHistory)\
                .filter(self.PatientVitalsHistory.patient_id == patient_id)\
                .order_by(self.PatientVitalsHistory.recorded_at.desc())\
                .first()
            
            if not vitals:
                return None
            
            return {
                "heart_rate": vitals.heart_rate,
                "systolic_bp": vitals.systolic_bp,
                "diastolic_bp": vitals.diastolic_bp,
                "map": vitals.map,
                "temperature": float(vitals.temperature_celsius) if vitals.temperature_celsius else None,
                "spo2": vitals.spo2,
                "recorded_at": vitals.recorded_at.isoformat()
            }
        finally:
            db.close()
    
    def get_patient_labs(self, patient_id: int, hours_back: int = 24) -> List[Dict]:
        """Get recent lab results"""
        
        if not self.db_available:
            return []
        
        db = self.SessionLocal()
        try:
            cutoff = datetime.now() - timedelta(hours=hours_back)
            labs = db.query(self.PatientLabResult)\
                .filter(self.PatientLabResult.patient_id == patient_id)\
                .filter(self.PatientLabResult.test_date >= cutoff)\
                .order_by(self.PatientLabResult.test_date.desc())\
                .all()
            
            lab_list = []
            for lab in labs:
                lab_list.append({
                    "test_name": lab.test_name,
                    "value": lab.result_value,
                    "unit": lab.result_unit,
                    "is_abnormal": lab.is_abnormal,
                    "date": lab.test_date.isoformat()
                })
            
            return lab_list
        finally:
            db.close()
    
    # ==================== KNOWLEDGE RETRIEVAL ====================
    
    def retrieve_research(self, query: str, n_results: int = 5) -> str:
        """Retrieve research evidence"""
        
        results = self.research_collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        if not results['documents'] or not results['documents'][0]:
            return ""
        
        # Combine top chunks
        evidence = ""
        for doc, meta in zip(results['documents'][0][:3], results['metadatas'][0][:3]):
            evidence += f"[{meta.get('title', 'Study')[:50]}... PMID:{meta.get('pmid')}]\n"
            evidence += f"{doc[:400]}...\n\n"
        
        return evidence
    
    def retrieve_drug_info(self, query: str, n_results: int = 2) -> str:
        """Retrieve drug information"""
        
        results = self.drug_collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        if not results['documents'] or not results['documents'][0]:
            return ""
        
        # Get drug info
        drug_info = ""
        for doc, meta in zip(results['documents'][0], results['metadatas'][0]):
            drug_info += f"[{meta.get('drug_name')} - {meta.get('category')}]\n"
            drug_info += f"{doc[:600]}\n\n"
        
        return drug_info
    
    # ==================== SMART QUERY ANSWERING ====================
    
    def answer_surgical_query(
        self,
        query: str,
        patient_context: Dict[str, Any],
        conversation_history: List = None
    ) -> Dict[str, Any]:
        """
        ✅ MAIN METHOD: Answer any surgical query intelligently with patient vitals support
        """
        
        print(f"\n{'='*70}")
        print(f"🧠 SMART RAG PROCESSING")
        print(f"{'='*70}")
        print(f"Query: {query}\n")
        
        # Step 1: Classify query
        intent = self.classify_query_intent(query)
        print(f"📊 Intent: {intent['type']}")
        
        # Step 2: Gather relevant information
        context_parts = []
        
        # Patient context (always include)
        patient_summary = f"""PATIENT:
Age: {patient_context.get('age')} years
Weight: {patient_context.get('weight_kg')} kg
Diagnoses: {', '.join([d.get('condition_name', str(d)) for d in patient_context.get('diagnoses', [])])}
"""
        context_parts.append(patient_summary)
        
        # ✅ FIX: Always include vitals if available in patient_context
        vital_signs = patient_context.get('vital_signs', {})
        if vital_signs and vital_signs.get('heart_rate'):
            vitals_text = f"""CURRENT VITALS (from patient context):
HR: {vital_signs['heart_rate']} bpm
BP: {vital_signs['systolic_bp']}/{vital_signs['diastolic_bp']} mmHg
MAP: {vital_signs.get('map', 'calculated')} mmHg
Temp: {vital_signs.get('temperature', 'N/A')}°C
SpO2: {vital_signs.get('spo2', 'N/A')}%
"""
            context_parts.append(vitals_text)
            print(f"   ✅ Including vitals from patient_context")
        
        # Get patient data from database if needed
        if intent['needs_patient_data'] and self.db_available:
            patient_id = patient_context.get('patient_id')
            
            if patient_id:
                print(f"🗄️  Querying database for patient {patient_id}...")
                
                # Only get vitals from DB if not already in context
                if not vital_signs or not vital_signs.get('heart_rate'):
                    vitals = self.get_patient_vitals(patient_id)
                    if vitals:
                        vitals_text = f"""CURRENT VITALS (from database):
HR: {vitals['heart_rate']} bpm
BP: {vitals['systolic_bp']}/{vitals['diastolic_bp']} mmHg
MAP: {vitals['map']} mmHg
Temp: {vitals['temperature']}°C
SpO2: {vitals['spo2']}%
Recorded: {vitals['recorded_at']}
"""
                        context_parts.append(vitals_text)
                        print(f"   ✅ Got vitals from database")
                
                # Get labs
                labs = self.get_patient_labs(patient_id, hours_back=24)
                if labs:
                    lab_text = "RECENT LABS (last 24h):\n"
                    for lab in labs[:10]:
                        flag = " [ABNORMAL]" if lab['is_abnormal'] else ""
                        lab_text += f"{lab['test_name']}: {lab['value']} {lab['unit']}{flag}\n"
                    context_parts.append(lab_text)
                    print(f"   ✅ Got {len(labs)} labs")
        
        # Retrieve research evidence if needed
        if intent['needs_research']:
            print(f"📚 Retrieving research evidence...")
            
            # Build research query based on intent
            if intent['type'] == 'cpb_separation':
                research_query = "CPB separation criteria temperature hemodynamics"
            elif intent['type'] == 'graft_assessment':
                graft_type = intent.get('graft_type', 'LIMA')
                research_query = f"{graft_type} graft flow threshold pulsatility index patency"
            elif intent['type'] == 'complication':
                research_query = f"post CABG complications {query}"
            else:
                research_query = query
            
            research_evidence = self.retrieve_research(research_query, n_results=5)
            if research_evidence:
                context_parts.append(f"RESEARCH EVIDENCE:\n{research_evidence}")
                print(f"   ✅ Got research evidence")
        
        # Retrieve drug info if needed
        if intent['needs_drug_info']:
            print(f"💊 Retrieving drug information...")
            drug_evidence = self.retrieve_drug_info(query, n_results=2)
            if drug_evidence:
                context_parts.append(f"DRUG INFORMATION:\n{drug_evidence}")
                print(f"   ✅ Got drug info")
        
        # Step 3: Build complete context
        complete_context = "\n\n".join(context_parts)
        
        # Limit context size
        if len(complete_context) > 6000:
            complete_context = complete_context[:6000] + "\n...[truncated]"
        
        print(f"📄 Context built: {len(complete_context)} chars")
        
        # Step 4: Generate answer with LLM
        print(f"🤖 Generating answer...\n")
        
        answer_result = self._generate_answer(query, complete_context, intent, patient_context)
        
        print(f"✅ Answer generated")
        print(f"{'='*70}\n")
        
        return answer_result
    
    def _generate_answer(
        self,
        query: str,
        context: str,
        intent: Dict,
        patient_context: Dict
    ) -> Dict[str, Any]:
        """
        Generate surgical answer using LLM with voice-friendly formatting
        """
        
        # Build system prompt based on query type
        if intent['type'] == 'cpb_separation':
            task = "Assess if patient is ready for CPB separation based on evidence-based criteria and current patient data."
        elif intent['type'] == 'graft_assessment':
            task = "Assess graft quality using evidence-based thresholds for flow and pulsatility index."
        elif intent['type'] == 'drug_query':
            task = "Provide drug information including contraindications, dosing, and interactions."
        elif intent['type'] == 'complication':
            task = "Screen for complications based on patient data and evidence."
        else:
            task = "Answer the surgical query using provided evidence and patient data."
        
        system_prompt = f"""You are Surgeon GPT, AI assistant for cardiac surgeons in the OR.

TASK: {task}

CRITICAL VOICE FORMATTING RULES (FOLLOW EXACTLY):
- ONE IDEA: Maximum 1-2 sentences only (surgeons need quick OR answers)
- NO MARKDOWN: Never use **, *, _, or special formatting (voice reads these literally)
- NO PMID: Never include PMID numbers or citations (voice shouldn't say numbers)
- NO GUIDELINES: Don't mention STS, AHA, ACC, or specific thresholds
- NO ANALYSIS: Just the recommendation, not the reasoning
- ACTION FIRST: Lead with the decision

EXAMPLES OF GOOD RESPONSES:
- "LIMA graft is excellent. Proceed."
- "Blood pressure 128 over 76, vitals stable."
- "Not ready. Need current temperature."

EXAMPLES OF BAD RESPONSES (NEVER DO THIS):
- "**GRAFT:** Adequate per PMID:12345 (flow >20 mL/min)" ❌
- "GPIIb/IIIa inhibitors per ACC guidelines (PMID:45678)" ❌
- "Hemodynamics stable (MAP 93, HR 68, per STS criteria ≥30°C)" ❌

CONTEXT PROVIDED:
{context}

Generate ONE sentence recommendation with NO markdown, NO PMID, NO guidelines."""
        
        try:
            response = self.llm.models.generate_content(
                model=self.model,
                contents=query,
                config=genai_types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=200,  # Keep answers extremely concise
                    temperature=0.2,        # Low for factual accuracy
                ),
            )
            
            answer_text = response.text
            
            # Extract sources mentioned (but keep them hidden from voice)
            sources = []
            pmids = re.findall(r'PMID:?\s*(\d+)', answer_text)
            for pmid in pmids:
                sources.append({
                    "type": "research",
                    "pmid": pmid,
                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                })
            
            return {
                "answer": answer_text,
                "intent": intent['type'],
                "sources": sources,
                "context_length": len(context),
                "success": True
            }
            
        except Exception as e:
            print(f"❌ Generation error: {e}")
            return {
                "answer": "Error generating response. Review patient data and clinical guidelines manually.",
                "intent": intent['type'],
                "sources": [],
                "success": False,
                "error": str(e)
            }
    
    # ==================== SPECIFIC QUERY HANDLERS ====================
    
    def assess_cpb_separation(self, patient_context: Dict) -> str:
        """
        Specific handler for CPB separation queries
        """
        
        query = "Is patient ready for CPB separation? Check temperature, hemodynamics, and labs against evidence-based criteria."
        
        result = self.answer_surgical_query(
            query=query,
            patient_context=patient_context
        )
        
        return result['answer']
    
    def assess_graft_quality(self, graft_type: str, flow: float, pi: float) -> str:
        """
        Specific handler for graft assessment
        """
        
        query = f"Assess {graft_type} graft with flow {flow} mL/min and PI {pi}. Is this adequate?"
        
        patient_context = {"age": "unknown", "weight_kg": "unknown", "diagnoses": []}
        
        result = self.answer_surgical_query(
            query=query,
            patient_context=patient_context
        )
        
        return result['answer']
    
    def get_drug_information(self, drug_name: str, specific_question: str = None) -> str:
        """
        Specific handler for drug queries
        """
        
        query = f"{drug_name} {specific_question}" if specific_question else f"{drug_name} information for cardiac surgery"
        
        patient_context = {"age": "unknown", "weight_kg": "unknown", "diagnoses": []}
        
        result = self.answer_surgical_query(
            query=query,
            patient_context=patient_context
        )
        
        return result['answer']


# ==================== TESTING ====================

if __name__ == "__main__":
    
    print("\n" + "="*70)
    print("🧪 SMART RAG SYSTEM TESTING")
    print("="*70)
    print("Testing natural surgical queries")
    print("="*70 + "\n")
    
    try:
        rag = MedicalRAGSystem()
        
        # Test patient context
        test_context = {
            "patient_id": 1,
            "age": 65,
            "weight_kg": 80,
            "diagnoses": [
                {"condition_name": "Coronary Artery Disease"},
                {"condition_name": "CKD Stage 3"}
            ]
        }
        
        # Realistic OR queries
        test_queries = [
            "Is patient ready for CPB separation?",
            "LIMA flow 45 mL/min with PI 2.3",
            "Patient hypotensive after separation, BP 85/50",
            "Aspirin contraindications for this patient?",
            "Check for post-op complications",
            "What could cause low LIMA graft flow?",
        ]
        
        print("Testing realistic OR queries:\n")
        
        for i, query in enumerate(test_queries, 1):
            print(f"\n{'='*70}")
            print(f"TEST {i}: {query}")
            print(f"{'='*70}")
            
            result = rag.answer_surgical_query(
                query=query,
                patient_context=test_context
            )
            
            print(f"ANSWER: {result['answer']}")
            
            if result.get('sources'):
                print(f"\nSources: {len(result['sources'])} citations")
            
            import time
            time.sleep(1)
        
        print(f"\n{'='*70}")
        print("✅ All tests complete!")
        print(f"{'='*70}\n")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()