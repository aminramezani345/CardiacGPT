# medical_data_scraper.py
"""
Medical Knowledge Base Builder - 100% Legal & Official APIs
Integrates: OpenFDA, RxNorm, PubMed, PDF Guidelines
Stores in: ChromaDB for RAG system
"""

import requests
import time
import json
from typing import List, Dict, Any
from datetime import datetime
import xml.etree.ElementTree as ET

# For PDF parsing
try:
    import pdfplumber
except ImportError:
    print("⚠️  Install: pip install pdfplumber")

# For ChromaDB
try:
    import chromadb
    from chromadb.config import Settings
except ImportError:
    print("⚠️  Install: pip install chromadb")


class MedicalDataCollector:
    """
    Collects medical data from official sources
    """
    
    def __init__(self, chromadb_path="./medical_knowledge_db"):
        """Initialize collector with ChromaDB"""
        
        # Initialize ChromaDB
        self.client = chromadb.PersistentClient(path=chromadb_path)
        
        # Create collections
        self.guidelines_collection = self.client.get_or_create_collection(
            name="cardiac_surgery_guidelines",
            metadata={"description": "Clinical practice guidelines"}
        )
        
        self.drug_collection = self.client.get_or_create_collection(
            name="drug_database",
            metadata={"description": "FDA drug information"}
        )
        
        self.research_collection = self.client.get_or_create_collection(
            name="pubmed_research",
            metadata={"description": "Research literature"}
        )
        
        print("✅ ChromaDB collections initialized")
    
    # ==================== OPENFDA API ====================
    
    def fetch_drug_from_openfda(self, drug_name: str) -> Dict[str, Any]:
        """
        Fetch drug information from OpenFDA API (Official, Free, Legal)
        Rate limit: 240 requests/minute
        """
        
        print(f"📥 Fetching {drug_name} from OpenFDA...")
        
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
                print(f"   ⚠️  No results for {drug_name}")
                return None
            
            result = data['results'][0]
            
            # Extract key information
            drug_info = {
                "drug_name": drug_name,
                "brand_names": result.get('openfda', {}).get('brand_name', []),
                "indications": self._extract_text(result.get('indications_and_usage')),
                "dosage": self._extract_text(result.get('dosage_and_administration')),
                "warnings": self._extract_text(result.get('warnings')),
                "contraindications": self._extract_text(result.get('contraindications')),
                "adverse_reactions": self._extract_text(result.get('adverse_reactions')),
                "drug_interactions": self._extract_text(result.get('drug_interactions')),
                "source": "OpenFDA",
                "retrieved_at": datetime.now().isoformat()
            }
            
            print(f"   ✅ Retrieved {drug_name}")
            return drug_info
            
        except requests.exceptions.RequestException as e:
            print(f"   ❌ Error fetching {drug_name}: {e}")
            return None
    
    def _extract_text(self, data) -> str:
        """Extract text from FDA response (can be list or string)"""
        if isinstance(data, list):
            return " ".join(data)
        elif isinstance(data, str):
            return data
        else:
            return ""
    
    def collect_cardiac_drugs(self):
        """
        Collect common cardiac surgery medications from OpenFDA
        """
        
        cardiac_drugs = [
            # Antiplatelet
            "aspirin", "clopidogrel", "ticagrelor",
            # Beta blockers
            "metoprolol", "atenolol", "carvedilol",
            # ACE inhibitors
            "lisinopril", "enalapril", "ramipril",
            # Statins
            "atorvastatin", "simvastatin", "rosuvastatin",
            # Anticoagulants
            "warfarin", "heparin", "enoxaparin",
            # Diuretics
            "furosemide", "hydrochlorothiazide",
            # Inotropes
            "dobutamine", "milrinone", "epinephrine",
            # Vasopressors
            "norepinephrine", "vasopressin", "phenylephrine",
            # Anesthetics (for reference)
            "propofol", "fentanyl", "midazolam"
        ]
        
        print(f"\n{'='*70}")
        print("📥 COLLECTING CARDIAC DRUGS FROM OPENFDA")
        print(f"{'='*70}\n")
        
        collected = 0
        
        for drug in cardiac_drugs:
            drug_info = self.fetch_drug_from_openfda(drug)
            
            if drug_info:
                # Store in ChromaDB
                self.drug_collection.add(
                    documents=[
                        f"Drug: {drug_info['drug_name']}\n"
                        f"Indications: {drug_info['indications']}\n"
                        f"Dosage: {drug_info['dosage']}\n"
                        f"Warnings: {drug_info['warnings']}\n"
                        f"Contraindications: {drug_info['contraindications']}"
                    ],
                    metadatas=[{
                        "drug_name": drug_info['drug_name'],
                        "source": "OpenFDA",
                        "category": "cardiac_medication",
                        "retrieved_at": drug_info['retrieved_at']
                    }],
                    ids=[f"openfda_{drug_info['drug_name']}"]
                )
                
                collected += 1
                print(f"   💾 Stored in ChromaDB")
            
            # Respect rate limits (240/min = ~4/sec)
            time.sleep(0.3)
        
        print(f"\n✅ Collected {collected}/{len(cardiac_drugs)} drugs from OpenFDA\n")
        return collected
    
    # ==================== RXNORM API ====================
    
    def fetch_drug_interactions_rxnorm(self, drug_name: str) -> Dict[str, Any]:
        """
        Fetch drug interactions from RxNorm API (Official, Free, Legal)
        No rate limit specified - use responsibly
        """
        
        print(f"📥 Fetching {drug_name} interactions from RxNorm...")
        
        try:
            # Step 1: Get RxCUI (drug identifier)
            url = f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={drug_name}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if 'idGroup' not in data or 'rxnormId' not in data['idGroup']:
                print(f"   ⚠️  Drug not found: {drug_name}")
                return None
            
            rxcui = data['idGroup']['rxnormId'][0]
            print(f"   RxCUI: {rxcui}")
            
            # Step 2: Get interactions
            interaction_url = f"https://rxnav.nlm.nih.gov/REST/interaction/interaction.json?rxcui={rxcui}"
            interaction_response = requests.get(interaction_url, timeout=10)
            interaction_response.raise_for_status()
            
            interaction_data = interaction_response.json()
            
            interactions = []
            if 'interactionTypeGroup' in interaction_data:
                for group in interaction_data['interactionTypeGroup']:
                    if 'interactionType' in group:
                        for interaction_type in group['interactionType']:
                            if 'interactionPair' in interaction_type:
                                for pair in interaction_type['interactionPair']:
                                    interactions.append({
                                        "drug1": pair['interactionConcept'][0]['minConceptItem']['name'],
                                        "drug2": pair['interactionConcept'][1]['minConceptItem']['name'],
                                        "description": pair.get('description', 'No description'),
                                        "severity": pair.get('severity', 'Unknown')
                                    })
            
            print(f"   ✅ Found {len(interactions)} interactions")
            
            return {
                "drug_name": drug_name,
                "rxcui": rxcui,
                "interactions": interactions,
                "source": "RxNorm",
                "retrieved_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return None
    
    def collect_drug_interactions(self):
        """Collect interactions for cardiac drugs"""
        
        print(f"\n{'='*70}")
        print("📥 COLLECTING DRUG INTERACTIONS FROM RXNORM")
        print(f"{'='*70}\n")
        
        key_drugs = ["aspirin", "warfarin", "clopidogrel", "metoprolol", "atorvastatin"]
        
        for drug in key_drugs:
            interaction_data = self.fetch_drug_interactions_rxnorm(drug)
            
            if interaction_data and interaction_data['interactions']:
                # Store each interaction
                for idx, interaction in enumerate(interaction_data['interactions'][:10]):  # Limit to top 10
                    self.drug_collection.add(
                        documents=[
                            f"Drug Interaction: {interaction['drug1']} and {interaction['drug2']}\n"
                            f"Description: {interaction['description']}\n"
                            f"Severity: {interaction['severity']}"
                        ],
                        metadatas=[{
                            "drug1": interaction['drug1'],
                            "drug2": interaction['drug2'],
                            "severity": interaction.get('severity', 'Unknown'),
                            "source": "RxNorm",
                            "type": "drug_interaction"
                        }],
                        ids=[f"rxnorm_interaction_{drug}_{idx}"]
                    )
                
                print(f"   💾 Stored {len(interaction_data['interactions'][:10])} interactions")
            
            time.sleep(0.5)
        
        print(f"\n✅ Drug interactions collected\n")
    
    # ==================== PUBMED API ====================
    
    def search_pubmed(self, query: str, max_results: int = 10) -> List[Dict]:
        """
        Search PubMed using official E-utilities API (Free, Legal)
        Rate limit: 3/second without key, 10/second with key
        """
        
        print(f"📥 Searching PubMed for: '{query}'...")
        
        try:
            # Step 1: Search for PMIDs
            search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
            search_params = {
                "db": "pubmed",
                "term": query,
                "retmax": max_results,
                "retmode": "json"
            }
            
            search_response = requests.get(search_url, params=search_params, timeout=15)
            search_response.raise_for_status()
            
            search_data = search_response.json()
            pmids = search_data.get('esearchresult', {}).get('idlist', [])
            
            if not pmids:
                print(f"   ⚠️  No results found")
                return []
            
            print(f"   Found {len(pmids)} articles")
            
            # Step 2: Fetch article details
            time.sleep(0.4)  # Respect rate limit (3/sec)
            
            fetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
            fetch_params = {
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml"
            }
            
            fetch_response = requests.get(fetch_url, params=fetch_params, timeout=15)
            fetch_response.raise_for_status()
            
            # Parse XML
            root = ET.fromstring(fetch_response.content)
            
            articles = []
            for article in root.findall('.//PubmedArticle'):
                try:
                    pmid = article.find('.//PMID').text
                    title = article.find('.//ArticleTitle').text or ""
                    
                    # Get abstract
                    abstract_texts = article.findall('.//AbstractText')
                    abstract = " ".join([a.text for a in abstract_texts if a.text]) if abstract_texts else ""
                    
                    # Get journal info
                    journal = article.find('.//Journal/Title')
                    journal_name = journal.text if journal is not None else "Unknown"
                    
                    # Get year
                    year = article.find('.//PubDate/Year')
                    pub_year = year.text if year is not None else "Unknown"
                    
                    articles.append({
                        "pmid": pmid,
                        "title": title,
                        "abstract": abstract,
                        "journal": journal_name,
                        "year": pub_year,
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                    })
                    
                except Exception as e:
                    print(f"   ⚠️  Error parsing article: {e}")
                    continue
            
            print(f"   ✅ Parsed {len(articles)} articles")
            return articles
            
        except Exception as e:
            print(f"   ❌ Error searching PubMed: {e}")
            return []
    
    def collect_cardiac_research(self):
        """
        Collect cardiac surgery research from PubMed
        """
        
        print(f"\n{'='*70}")
        print("📥 COLLECTING CARDIAC SURGERY RESEARCH FROM PUBMED")
        print(f"{'='*70}\n")
        
        # Key research topics for CABG
        research_queries = [
            "LIMA graft flow measurement CABG",
            "cardiopulmonary bypass separation criteria",
            "coronary artery bypass graft patency",
            "transit time flow measurement cardiac surgery",
            "pulsatility index coronary graft",
            "CABG hemodynamic management",
            "off-pump coronary surgery outcomes",
            "graft failure risk factors CABG"
        ]
        
        total_articles = 0
        
        for query in research_queries:
            articles = self.search_pubmed(query, max_results=5)
            
            for article in articles:
                # Store in ChromaDB
                doc_text = (
                    f"Title: {article['title']}\n\n"
                    f"Abstract: {article['abstract']}\n\n"
                    f"Journal: {article['journal']} ({article['year']})\n"
                    f"PMID: {article['pmid']}"
                )
                
                self.research_collection.add(
                    documents=[doc_text],
                    metadatas=[{
                        "pmid": article['pmid'],
                        "title": article['title'],
                        "journal": article['journal'],
                        "year": article['year'],
                        "url": article['url'],
                        "query_topic": query,
                        "source": "PubMed"
                    }],
                    ids=[f"pubmed_{article['pmid']}"]
                )
                
                total_articles += 1
            
            # Respect rate limit (3 requests/second)
            time.sleep(0.4)
        
        print(f"\n✅ Collected {total_articles} research articles from PubMed\n")
        return total_articles
    
    # ==================== PDF PARSING ====================
    
    def parse_guideline_pdf(self, pdf_path: str, guideline_name: str, year: int):
        """
        Parse medical guideline PDF (that you've legally downloaded)
        Supports: ACC/AHA Guidelines, STS Protocols, etc.
        """
        
        print(f"\n{'='*70}")
        print(f"📄 PARSING PDF: {guideline_name}")
        print(f"{'='*70}\n")
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                total_pages = len(pdf.pages)
                print(f"   Total pages: {total_pages}")
                
                for page_num, page in enumerate(pdf.pages, 1):
                    # Extract text
                    text = page.extract_text()
                    
                    if text and len(text.strip()) > 100:  # Only store meaningful content
                        # Store in ChromaDB
                        self.guidelines_collection.add(
                            documents=[text],
                            metadatas=[{
                                "guideline_name": guideline_name,
                                "year": year,
                                "page": page_num,
                                "total_pages": total_pages,
                                "source": "Official Guideline PDF",
                                "type": "clinical_guideline"
                            }],
                            ids=[f"{guideline_name.lower().replace(' ', '_')}_page_{page_num}"]
                        )
                        
                        if page_num % 10 == 0:
                            print(f"   Processed {page_num}/{total_pages} pages...")
                
                print(f"\n   ✅ Successfully parsed {total_pages} pages")
                return total_pages
                
        except FileNotFoundError:
            print(f"   ❌ File not found: {pdf_path}")
            print(f"   Please download from official source first")
            return 0
        except Exception as e:
            print(f"   ❌ Error parsing PDF: {e}")
            return 0
    
    def parse_multiple_guidelines(self, guideline_files: List[Dict]):
        """
        Parse multiple guideline PDFs
        
        Args:
            guideline_files: List of dicts with 'path', 'name', 'year'
        """
        
        total_pages = 0
        
        for guideline in guideline_files:
            pages = self.parse_guideline_pdf(
                pdf_path=guideline['path'],
                guideline_name=guideline['name'],
                year=guideline['year']
            )
            total_pages += pages
        
        print(f"\n✅ Total pages processed: {total_pages}\n")
        return total_pages
    
    # ==================== RXNORM DRUG NAME MAPPING ====================
    
    def get_drug_synonyms(self, drug_name: str) -> Dict[str, Any]:
        """
        Get all names for a drug from RxNorm (Official API)
        """
        
        print(f"📥 Getting synonyms for {drug_name}...")
        
        try:
            # Get RxCUI
            url = f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={drug_name}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if 'idGroup' not in data or 'rxnormId' not in data['idGroup']:
                return None
            
            rxcui = data['idGroup']['rxnormId'][0]
            
            # Get all names
            names_url = f"https://rxnav.nlm.nih.gov/REST/rxcui/{rxcui}/allrelated.json"
            names_response = requests.get(names_url, timeout=10)
            names_response.raise_for_status()
            
            names_data = names_response.json()
            
            # Extract synonyms
            synonyms = set()
            if 'allRelatedGroup' in names_data:
                for group in names_data['allRelatedGroup'].get('conceptGroup', []):
                    if 'conceptProperties' in group:
                        for concept in group['conceptProperties']:
                            synonyms.add(concept.get('name', ''))
            
            print(f"   ✅ Found {len(synonyms)} name variants")
            
            return {
                "primary_name": drug_name,
                "rxcui": rxcui,
                "synonyms": list(synonyms),
                "source": "RxNorm"
            }
            
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return None
    
    # ==================== QUERY & RETRIEVAL ====================
    
    def query_drug_info(self, query: str, n_results: int = 3) -> List[Dict]:
        """Query drug database collection"""
        
        results = self.drug_collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        return results
    
    def query_guidelines(self, query: str, n_results: int = 3) -> List[Dict]:
        """Query guidelines collection"""
        
        results = self.guidelines_collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        return results
    
    def query_research(self, query: str, n_results: int = 5) -> List[Dict]:
        """Query research collection"""
        
        results = self.research_collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        return results
    
    def query_all(self, query: str) -> Dict[str, Any]:
        """Query all collections and combine results"""
        
        return {
            "drugs": self.query_drug_info(query, n_results=2),
            "guidelines": self.query_guidelines(query, n_results=2),
            "research": self.query_research(query, n_results=3)
        }
    
    # ==================== STATISTICS ====================
    
    def get_statistics(self):
        """Get statistics on collected data"""
        
        drug_count = self.drug_collection.count()
        guideline_count = self.guidelines_collection.count()
        research_count = self.research_collection.count()
        
        print(f"\n{'='*70}")
        print("📊 KNOWLEDGE BASE STATISTICS")
        print(f"{'='*70}")
        print(f"Drug Information:     {drug_count} documents")
        print(f"Clinical Guidelines:  {guideline_count} documents")
        print(f"Research Articles:    {research_count} documents")
        print(f"Total:                {drug_count + guideline_count + research_count} documents")
        print(f"{'='*70}\n")
        
        return {
            "drugs": drug_count,
            "guidelines": guideline_count,
            "research": research_count,
            "total": drug_count + guideline_count + research_count
        }


# ==================== MAIN EXECUTION ====================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("🏥 MEDICAL KNOWLEDGE BASE BUILDER")
    print("="*70)
    print("Using official APIs and legally downloaded PDFs")
    print("="*70 + "\n")
    
    # Initialize collector
    collector = MedicalDataCollector(chromadb_path="./medical_kb")
    
    # ==================== COLLECT DATA ====================
    
    print("\n📋 SELECT DATA TO COLLECT:\n")
    print("1. Cardiac drugs from OpenFDA (25 drugs, ~2 min)")
    print("2. Drug interactions from RxNorm (5 key drugs, ~1 min)")
    print("3. Research articles from PubMed (8 topics, ~3 min)")
    print("4. Parse guideline PDFs (requires downloaded PDFs)")
    print("5. All of the above (~10 min)")
    print("6. Show statistics")
    print("7. Test queries\n")
    
    choice = input("Enter choice (1-7): ").strip()
    
    if choice == "1":
        collector.collect_cardiac_drugs()
        
    elif choice == "2":
        collector.collect_drug_interactions()
        
    elif choice == "3":
        collector.collect_cardiac_research()
        
    elif choice == "4":
        print("\n📄 PARSE GUIDELINE PDFs")
        print("\nExample PDFs to download first:")
        print("1. ACC/AHA CABG Guidelines: https://www.ahajournals.org/doi/10.1161/CIR.0000000000000973")
        print("2. ESC Myocardial Revascularization: https://www.escardio.org/Guidelines")
        print("\nAfter downloading, place in ./guidelines/ folder\n")
        
        # Example usage (uncomment when you have PDFs)
        guideline_files = [
            {
                "path": "./guidelines/ACC_AHA_CABG_2021.pdf",
                "name": "ACC/AHA CABG Guidelines",
                "year": 2021
            },
            # Add more PDFs here
        ]
        
        collector.parse_multiple_guidelines(guideline_files)
        
    elif choice == "5":
        print("\n🚀 COLLECTING ALL DATA...\n")
        collector.collect_cardiac_drugs()
        collector.collect_drug_interactions()
        collector.collect_cardiac_research()
        print("\n✅ All data collected!")
        
    elif choice == "6":
        collector.get_statistics()
        
    elif choice == "7":
        print("\n🔍 TESTING QUERIES:\n")
        
        test_queries = [
            "LIMA graft flow threshold",
            "aspirin drug interactions",
            "CPB separation criteria",
            "metoprolol contraindications"
        ]
        
        for query in test_queries:
            print(f"\nQuery: '{query}'")
            results = collector.query_all(query)
            
            # Show top result from each collection
            if results['drugs']['documents']:
                print(f"  Drug result: {results['drugs']['documents'][0][:100]}...")
            
            if results['research']['documents']:
                print(f"  Research result: {results['research']['documents'][0][:100]}...")
    
    else:
        print("Invalid choice")
    
    print("\n✅ Done!\n")