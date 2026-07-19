# drug_knowledge_collector.py
"""
Drug Information Collector for Cardiac Surgery
Collects from: OpenFDA + RxNorm
Stores in: ChromaDB with rich metadata for semantic search
"""

import requests
import time
import json
from typing import Dict, Any, List
from datetime import datetime

try:
    import chromadb
except ImportError:
    print("❌ Install: pip install chromadb")
    exit(1)


class DrugKnowledgeCollector:
    """
    Collects comprehensive drug information for cardiac surgery
    """
    
    def __init__(self, chromadb_path="./drug_knowledge_db"):
        """Initialize ChromaDB for drug storage"""
        
        self.client = chromadb.PersistentClient(path=chromadb_path)
        
        # Create drug collection with rich metadata
        self.drug_collection = self.client.get_or_create_collection(
            name="cardiac_drugs",
            metadata={
                "description": "Comprehensive cardiac surgery drug database",
                "sources": "OpenFDA + RxNorm",
                "last_updated": datetime.now().isoformat()
            }
        )
        
        print("✅ ChromaDB drug collection initialized")
    
    def fetch_drug_from_openfda(self, drug_name: str) -> Dict[str, Any]:
        """
        Fetch comprehensive drug info from OpenFDA
        """
        
        print(f"📥 Fetching {drug_name}...")
        
        url = "https://api.fda.gov/drug/label.json"
        params = {
            "search": f"openfda.generic_name:{drug_name}",
            "limit": 1
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if 'results' not in data or len(data['results']) == 0:
                print(f"   ⚠️  Not found in OpenFDA")
                return None
            
            result = data['results'][0]
            openfda = result.get('openfda', {})
            
            # Extract all relevant information
            drug_info = {
                "drug_name": drug_name,
                "brand_names": openfda.get('brand_name', []),
                "manufacturer": openfda.get('manufacturer_name', []),
                "drug_class": openfda.get('pharm_class_epc', []),
                "route": openfda.get('route', []),
                "indications": self._clean_text(result.get('indications_and_usage', [])),
                "dosage": self._clean_text(result.get('dosage_and_administration', [])),
                "warnings": self._clean_text(result.get('warnings', [])),
                "contraindications": self._clean_text(result.get('contraindications', [])),
                "adverse_reactions": self._clean_text(result.get('adverse_reactions', [])),
                "drug_interactions": self._clean_text(result.get('drug_interactions', [])),
                "overdosage": self._clean_text(result.get('overdosage', [])),
                "clinical_pharmacology": self._clean_text(result.get('clinical_pharmacology', [])),
                "source": "OpenFDA",
                "retrieved_at": datetime.now().isoformat()
            }
            
            print(f"   ✅ Retrieved complete info")
            return drug_info
            
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return None
    
    def _clean_text(self, data) -> str:
        """Clean and extract text from FDA response"""
        if isinstance(data, list):
            return " ".join(str(item) for item in data if item)
        elif isinstance(data, str):
            return data
        return ""
    
    def get_rxnorm_info(self, drug_name: str) -> Dict[str, Any]:
        """
        Get drug info from RxNorm (synonyms, RxCUI)
        """
        
        try:
            # Get RxCUI
            url = f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={drug_name}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if 'idGroup' not in data or 'rxnormId' not in data['idGroup']:
                return None
            
            rxcui = data['idGroup']['rxnormId'][0]
            
            # Get synonyms
            names_url = f"https://rxnav.nlm.nih.gov/REST/rxcui/{rxcui}/allrelated.json"
            names_response = requests.get(names_url, timeout=10)
            
            synonyms = set()
            if names_response.status_code == 200:
                names_data = names_response.json()
                if 'allRelatedGroup' in names_data:
                    for group in names_data['allRelatedGroup'].get('conceptGroup', []):
                        if 'conceptProperties' in group:
                            for concept in group['conceptProperties']:
                                synonyms.add(concept.get('name', ''))
            
            return {
                "rxcui": rxcui,
                "synonyms": list(synonyms)
            }
            
        except Exception as e:
            return None
    
    def store_drug_in_chromadb(self, drug_info: Dict, rxnorm_info: Dict = None):
        """
        Store drug with RICH METADATA for semantic search
        """
        
        drug_name = drug_info['drug_name']
        
        # Create comprehensive document text
        doc_text = f"""
Drug Name: {drug_name}
Brand Names: {', '.join(drug_info['brand_names'][:5]) if drug_info['brand_names'] else 'N/A'}
Drug Class: {', '.join(drug_info['drug_class'][:3]) if drug_info['drug_class'] else 'N/A'}
Routes: {', '.join(drug_info['route'][:3]) if drug_info['route'] else 'N/A'}

INDICATIONS:
{drug_info['indications'][:500]}

DOSAGE AND ADMINISTRATION:
{drug_info['dosage'][:500]}

WARNINGS AND PRECAUTIONS:
{drug_info['warnings'][:500]}

CONTRAINDICATIONS:
{drug_info['contraindications'][:300]}

ADVERSE REACTIONS:
{drug_info['adverse_reactions'][:300]}

DRUG INTERACTIONS:
{drug_info['drug_interactions'][:500]}

CLINICAL PHARMACOLOGY:
{drug_info['clinical_pharmacology'][:300]}
""".strip()
        
        # Rich metadata for filtering and search
        metadata = {
            "drug_name": drug_name,
            "brand_names": json.dumps(drug_info['brand_names'][:10]),
            "drug_class": json.dumps(drug_info['drug_class'][:5]),
            "routes": json.dumps(drug_info['route'][:5]),
            "has_cardiac_indication": self._is_cardiac_drug(drug_info),
            "has_interactions": len(drug_info['drug_interactions']) > 10,
            "has_warnings": len(drug_info['warnings']) > 10,
            "source": "OpenFDA",
            "rxcui": rxnorm_info['rxcui'] if rxnorm_info else "",
            "synonyms": json.dumps(rxnorm_info['synonyms'][:20]) if rxnorm_info else "[]",
            "retrieved_at": drug_info['retrieved_at'],
            "category": self._categorize_drug(drug_info)
        }
        
        # Store in ChromaDB (upsert so re-runs update existing entries)
        self.drug_collection.upsert(
            documents=[doc_text],
            metadatas=[metadata],
            ids=[f"drug_{drug_name.lower().replace(' ', '_')}"]
        )
        
        print(f"   💾 Stored with metadata: {metadata['category']}, Cardiac: {metadata['has_cardiac_indication']}")
    
    # Definitive name → category mapping for all collected drugs.
    # Used as fallback when OpenFDA pharm_class_epc is missing/ambiguous.
    DRUG_CATEGORY_MAP = {
        # Antiplatelet agents
        "aspirin": "antiplatelet", "clopidogrel": "antiplatelet",
        "ticagrelor": "antiplatelet", "prasugrel": "antiplatelet",
        # Beta blockers
        "metoprolol": "beta_blocker", "atenolol": "beta_blocker",
        "carvedilol": "beta_blocker", "bisoprolol": "beta_blocker",
        "esmolol": "beta_blocker",
        # ACE inhibitors
        "lisinopril": "ace_inhibitor", "enalapril": "ace_inhibitor",
        "ramipril": "ace_inhibitor", "captopril": "ace_inhibitor",
        # ARBs
        "losartan": "arb", "valsartan": "arb", "irbesartan": "arb",
        # ARNI
        "sacubitril": "arni",
        # Statins
        "atorvastatin": "statin", "simvastatin": "statin",
        "rosuvastatin": "statin", "pravastatin": "statin",
        # Anticoagulants
        "warfarin": "anticoagulant", "heparin": "anticoagulant",
        "enoxaparin": "anticoagulant", "apixaban": "anticoagulant",
        "rivaroxaban": "anticoagulant", "dabigatran": "anticoagulant",
        "edoxaban": "anticoagulant",
        # Diuretics
        "furosemide": "diuretic", "hydrochlorothiazide": "diuretic",
        "spironolactone": "diuretic", "bumetanide": "diuretic",
        # Inotropes
        "dobutamine": "inotrope", "milrinone": "inotrope",
        "epinephrine": "inotrope", "dopamine": "inotrope",
        # Vasopressors
        "norepinephrine": "vasopressor", "vasopressin": "vasopressor",
        "phenylephrine": "vasopressor",
        # Antiarrhythmics
        "amiodarone": "antiarrhythmic", "lidocaine": "antiarrhythmic",
        "adenosine": "antiarrhythmic",
        # Anesthetics / induction agents
        "propofol": "anesthetic", "ketamine": "anesthetic",
        "etomidate": "anesthetic",
        # Opioids
        "fentanyl": "opioid", "morphine": "opioid",
        "remifentanil": "opioid", "sufentanil": "opioid",
        # Sedatives
        "midazolam": "sedative", "dexmedetomidine": "sedative",
        # Neuromuscular blockers
        "rocuronium": "neuromuscular_blocker",
        "cisatracurium": "neuromuscular_blocker",
        "vecuronium": "neuromuscular_blocker",
        # Calcium channel blockers
        "diltiazem": "ccb", "amlodipine": "ccb",
        "nicardipine": "ccb", "nifedipine": "ccb",
        # Cardiac specific / antianginals
        "nitroglycerin": "antianginal", "isosorbide": "antianginal",
        "digoxin": "cardiac_glycoside",
        # SGLT2 inhibitors
        "dapagliflozin": "sglt2_inhibitor", "empagliflozin": "sglt2_inhibitor",
        # GLP-1 agonists
        "semaglutide": "glp1_agonist", "liraglutide": "glp1_agonist",
        # Reversal agents
        "protamine": "reversal_agent", "idarucizumab": "reversal_agent",
        "sugammadex": "reversal_agent", "andexanet alfa": "reversal_agent",
        # Antifibrinolytics
        "tranexamic acid": "antifibrinolytic",
        "aminocaproic acid": "antifibrinolytic",
        # Pulmonary vasodilators
        "sildenafil": "pulmonary_vasodilator",
        "epoprostenol": "pulmonary_vasodilator",
        # Corticosteroids
        "methylprednisolone": "corticosteroid",
        "dexamethasone": "corticosteroid",
        "hydrocortisone": "corticosteroid",
        # Other perioperative
        "methylene blue": "vasodilator_rescue",
        "insulin": "insulin",
    }

    def _is_cardiac_drug(self, drug_info: Dict) -> str:
        """Check if drug has cardiac/perioperative relevance"""
        # All drugs in our curated list are cardiac-relevant by definition
        if drug_info['drug_name'].lower() in self.DRUG_CATEGORY_MAP:
            return "yes"

        cardiac_keywords = [
            'heart', 'cardiac', 'coronary', 'myocardial', 'angina',
            'hypertension', 'arrhythmia', 'atrial fibrillation',
            'heart failure', 'cardiovascular', 'bypass',
            'surgery', 'perioperative', 'anesthesia', 'bleeding',
            'coagulation', 'vasodilation', 'vasopleg',
            'pulmonary hypertension', 'thrombosis', 'hemostasis',
            'inotrope', 'vasopressor', 'cardiopulmonary',
        ]

        text = (drug_info['indications'] + ' ' + drug_info.get('clinical_pharmacology', '')).lower()

        for keyword in cardiac_keywords:
            if keyword in text:
                return "yes"

        return "no"
    
    def _categorize_drug(self, drug_info: Dict) -> str:
        """Categorize drug by class.
        
        Uses the definitive DRUG_CATEGORY_MAP first (name-based),
        then falls back to OpenFDA pharm_class_epc keyword matching.
        """
        drug_name = drug_info['drug_name'].lower()

        # 1) Definitive name-based lookup (covers all curated drugs)
        if drug_name in self.DRUG_CATEGORY_MAP:
            return self.DRUG_CATEGORY_MAP[drug_name]

        # 2) Fallback: OpenFDA drug_class keyword matching
        drug_class = ' '.join(drug_info['drug_class']).lower()

        class_keyword_map = [
            ('antiplatelet', 'antiplatelet'),
            ('beta blocker', 'beta_blocker'), ('beta-adrenergic block', 'beta_blocker'),
            ('adrenergic beta-1 antagonist', 'beta_blocker'), ('adrenergic beta antagonist', 'beta_blocker'),
            ('ace inhibitor', 'ace_inhibitor'), ('angiotensin-converting enzyme inhibitor', 'ace_inhibitor'),
            ('angiotensin 2 receptor', 'arb'), ('angiotensin ii receptor', 'arb'),
            ('neprilysin inhibitor', 'arni'),
            ('hmg-coa', 'statin'), ('statin', 'statin'),
            ('anticoagulant', 'anticoagulant'), ('factor xa inhibitor', 'anticoagulant'),
            ('thrombin inhibitor', 'anticoagulant'),
            ('diuretic', 'diuretic'),
            ('inotrope', 'inotrope'),
            ('vasopressor', 'vasopressor'),
            ('anesthetic', 'anesthetic'),
            ('opioid', 'opioid'),
            ('benzodiazepine', 'sedative'),
            ('neuromuscular block', 'neuromuscular_blocker'),
            ('calcium channel block', 'ccb'),
            ('sodium-glucose', 'sglt2_inhibitor'), ('sglt2', 'sglt2_inhibitor'),
            ('glucagon-like peptide', 'glp1_agonist'), ('glp-1', 'glp1_agonist'),
            ('antifibrinolytic', 'antifibrinolytic'),
            ('corticosteroid', 'corticosteroid'), ('glucocorticoid', 'corticosteroid'),
            ('pulmonary vasodilator', 'pulmonary_vasodilator'),
            ('phosphodiesterase 5', 'pulmonary_vasodilator'),
        ]

        for keyword, category in class_keyword_map:
            if keyword in drug_class:
                return category

        return "other"
    
    def collect_all_cardiac_drugs(self):
        """
        Collect comprehensive cardiac drug database
        """
        
        # Comprehensive perioperative cardiac drug list
        cardiac_drugs = [
            # Antiplatelet agents
            "aspirin", "clopidogrel", "ticagrelor", "prasugrel",

            # Beta blockers
            "metoprolol", "atenolol", "carvedilol", "bisoprolol", "esmolol",

            # ACE inhibitors
            "lisinopril", "enalapril", "ramipril", "captopril",

            # ARBs
            "losartan", "valsartan", "irbesartan",

            # ARNI
            "sacubitril",

            # Statins
            "atorvastatin", "simvastatin", "rosuvastatin", "pravastatin",

            # Anticoagulants (including all DOACs)
            "warfarin", "heparin", "enoxaparin", "apixaban", "rivaroxaban",
            "dabigatran", "edoxaban",

            # Diuretics
            "furosemide", "hydrochlorothiazide", "spironolactone", "bumetanide",

            # Inotropes
            "dobutamine", "milrinone", "epinephrine", "dopamine",

            # Vasopressors
            "norepinephrine", "vasopressin", "phenylephrine",

            # Antiarrhythmics
            "amiodarone", "lidocaine", "adenosine",

            # Anesthetics / induction agents
            "propofol", "ketamine", "etomidate",

            # Opioids
            "fentanyl", "morphine", "remifentanil", "sufentanil",

            # Sedatives
            "midazolam", "dexmedetomidine",

            # Neuromuscular blockers
            "rocuronium", "cisatracurium", "vecuronium",

            # Calcium channel blockers
            "diltiazem", "amlodipine", "nicardipine", "nifedipine",

            # Cardiac specific / antianginals
            "nitroglycerin", "digoxin", "isosorbide",

            # SGLT2 inhibitors
            "dapagliflozin", "empagliflozin",

            # GLP-1 agonists
            "semaglutide", "liraglutide",

            # Reversal agents
            "protamine", "idarucizumab", "sugammadex", "andexanet alfa",

            # Antifibrinolytics
            "tranexamic acid", "aminocaproic acid",

            # Pulmonary vasodilators
            "sildenafil", "epoprostenol",

            # Corticosteroids
            "methylprednisolone", "dexamethasone", "hydrocortisone",

            # Other perioperative
            "methylene blue", "insulin",
        ]
        
        print(f"\n{'='*70}")
        print(f"📥 COLLECTING {len(cardiac_drugs)} CARDIAC DRUGS")
        print(f"{'='*70}\n")
        
        collected = 0
        failed = []
        
        for drug in cardiac_drugs:
            # Get OpenFDA data
            drug_info = self.fetch_drug_from_openfda(drug)
            
            if drug_info:
                # Get RxNorm data (synonyms)
                rxnorm_info = self.get_rxnorm_info(drug)
                time.sleep(0.2)
                
                # Store with rich metadata
                self.store_drug_in_chromadb(drug_info, rxnorm_info)
                collected += 1
            else:
                failed.append(drug)
            
            # Respect rate limits
            time.sleep(0.3)
        
        print(f"\n{'='*70}")
        print(f"✅ COLLECTION COMPLETE")
        print(f"{'='*70}")
        print(f"Collected: {collected}/{len(cardiac_drugs)} drugs")
        if failed:
            print(f"Failed: {', '.join(failed)}")
        print(f"{'='*70}\n")
        
        return collected
    
    def query_drugs(self, query: str, n_results: int = 5, filter_cardiac: bool = False):
        """
        Query drug database with optional cardiac filtering
        """
        
        where_filter = {"has_cardiac_indication": "yes"} if filter_cardiac else None
        
        results = self.drug_collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where_filter
        )
        
        return results
    
    def get_statistics(self):
        """Get drug collection statistics"""
        
        total = self.drug_collection.count()
        
        # Count by category
        categories = {}
        all_data = self.drug_collection.get()
        
        for metadata in all_data['metadatas']:
            cat = metadata.get('category', 'unknown')
            categories[cat] = categories.get(cat, 0) + 1
        
        print(f"\n{'='*70}")
        print("📊 DRUG DATABASE STATISTICS")
        print(f"{'='*70}")
        print(f"Total Drugs: {total}")
        print(f"\nBy Category:")
        for cat, count in sorted(categories.items()):
            print(f"  {cat}: {count}")
        print(f"{'='*70}\n")


# ==================== MAIN ====================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("💊 CARDIAC DRUG KNOWLEDGE COLLECTOR")
    print("="*70)
    print("Collects from OpenFDA + RxNorm APIs")
    print("="*70 + "\n")
    
    collector = DrugKnowledgeCollector()
    
    print("1. Collect all cardiac drugs (~80 drugs, 5-7 min)")
    print("2. Show statistics")
    print("3. Test query\n")
    
    choice = input("Enter choice (1-3): ").strip()
    
    if choice == "1":
        collector.collect_all_cardiac_drugs()
        collector.get_statistics()
        
    elif choice == "2":
        collector.get_statistics()
        
    elif choice == "3":
        query = input("Enter drug query: ")
        results = collector.query_drugs(query, n_results=3)
        
        print(f"\n📋 Results for '{query}':\n")
        for i, (doc, meta) in enumerate(zip(results['documents'][0], results['metadatas'][0]), 1):
            print(f"{i}. {meta['drug_name']} ({meta['category']})")
            print(f"   {doc[:150]}...\n")
    
    print("✅ Done!\n")