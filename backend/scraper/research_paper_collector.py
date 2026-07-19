# research_paper_collector_chunked.py
"""
Enhanced Research Paper Collector with LangChain Chunking
- Collects papers from PubMed/PMC
- Uses LangChain RecursiveCharacterTextSplitter for intelligent chunking
- Stores chunks (not whole papers) in ChromaDB
- Better retrieval and synthesis
"""

import requests
import time
import json
from typing import List, Dict, Any
from datetime import datetime
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import chromadb
except ImportError:
    print("❌ Install: pip install chromadb")
    exit(1)

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    print("❌ Install: pip install langchain")
    exit(1)


class ChunkedResearchCollector:
    """
    Collects research and stores as chunks for better RAG performance
    """
    
    def __init__(self, chromadb_path="./research_chunked_db", json_output="./research_papers.json"):
        """Initialize collector with chunking"""
        
        self.client = chromadb.PersistentClient(path=chromadb_path)
        self.json_output = json_output
        
        # Create collection
        self.research_collection = self.client.get_or_create_collection(
            name="cardiac_research_chunked",
            metadata={"description": "Cardiac surgery research - chunked for better retrieval"}
        )
        
        # ✅ Initialize LangChain text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,        # ~250 tokens
            chunk_overlap=200,      # Overlap for context continuity
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]  # Split on paragraphs, sentences, etc.
        )
        
        self.papers_by_topic = {}
        
        print("✅ ChromaDB initialized with LangChain chunking")
        print(f"   Chunk size: 1000 chars | Overlap: 200 chars")
    
    def search_pubmed_by_topic(self, topic: str, topic_name: str, max_results: int = 20) -> List[Dict]:
        """Search PubMed for specific topic"""
        
        print(f"\n📥 Searching topic: {topic_name}")
        
        try:
            # Search
            search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
            params = {
                "db": "pubmed",
                "term": topic,
                "retmax": max_results,
                "retmode": "json",
                "sort": "relevance"
            }
            
            response = requests.get(search_url, params=params, timeout=15)
            response.raise_for_status()
            
            pmids = response.json().get('esearchresult', {}).get('idlist', [])
            
            if not pmids:
                return []
            
            print(f"   Found {len(pmids)} articles")
            time.sleep(0.4)
            
            # Fetch metadata
            fetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
            fetch_response = requests.get(fetch_url, params={"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"}, timeout=30)
            fetch_response.raise_for_status()
            
            root = ET.fromstring(fetch_response.content)
            
            articles = []
            for article_elem in root.findall('.//PubmedArticle'):
                try:
                    pmid = article_elem.find('.//PMID').text
                    title = article_elem.find('.//ArticleTitle').text or "No title"
                    
                    abstract_texts = article_elem.findall('.//AbstractText')
                    abstract = " ".join([a.text for a in abstract_texts if a.text]) if abstract_texts else ""
                    
                    journal = article_elem.find('.//Journal/Title')
                    journal_name = journal.text if journal is not None else "Unknown"
                    
                    year = article_elem.find('.//PubDate/Year')
                    pub_year = year.text if year is not None else "Unknown"
                    
                    pmc_id = None
                    pmc_elem = article_elem.find('.//ArticleId[@IdType="pmc"]')
                    if pmc_elem is not None:
                        pmc_id = pmc_elem.text
                    
                    articles.append({
                        "pmid": pmid,
                        "pmc_id": pmc_id,
                        "title": title,
                        "abstract": abstract,
                        "journal": journal_name,
                        "year": pub_year,
                        "topic": topic_name,
                        "pubmed_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                        "has_full_text": pmc_id is not None
                    })
                except:
                    continue
            
            print(f"   ✅ Parsed {len(articles)} articles")
            return articles
            
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return []
    
    def fetch_full_text_from_pmc(self, pmc_id: str) -> str:
        """Fetch full text from PMC"""
        if not pmc_id:
            return ""
        try:
            url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
            response = requests.get(url, params={"db": "pmc", "id": pmc_id, "retmode": "xml"}, timeout=30)
            response.raise_for_status()
            root = ET.fromstring(response.content)
            
            #get the all text using .//body//p to get "paragraphs" from body
            body_texts = []
            for section in root.findall('.//body//p'):
                if section.text:
                    body_texts.append(section.text)
            
            return " ".join(body_texts)
        except:
            return ""
    
    def chunk_and_store_paper(self, article: Dict, full_text: str = ""):
        """
        ✅ CHUNK paper using LangChain and store each chunk separately
        """
        
        # Combine title, abstract, and full text
        complete_text = f"""
    Title: {article['title']}

    Abstract: {article['abstract']}

    {full_text if full_text else ''}
    """.strip()
        
        # ✅ Use LangChain to split into chunks
        chunks = self.text_splitter.split_text(complete_text)
        
        print(f"      📦 Split into {len(chunks)} chunks")
        
        # Store each chunk separately
        for i, chunk in enumerate(chunks):
            # Detect section type
            section = self._detect_section(chunk)
            
            # ✅ FIX: Ensure all metadata values are valid types
            # ADD TOPIC TO METADATA to identify which topic this chunk belongs to
            self.research_collection.add(
                documents=[chunk],
                metadatas=[{
                    "pmid": str(article['pmid']),  # ✅ Convert to string
                    "pmc_id": str(article.get('pmc_id') or ''),  # ✅ Handle None
                    "title": str(article['title'][:200]),
                    "journal": str(article['journal']),
                    "year": str(article['year']),
                    "topic": str(article['topic']),
                    "chunk_index": int(i),  # ✅ Ensure int
                    "total_chunks": int(len(chunks)),  # ✅ Ensure int
                    "section": str(section),
                    "has_full_text": bool(full_text),  # ✅ Ensure bool
                    "char_count": int(len(chunk)),  # ✅ Ensure int
                    "pubmed_url": str(article['pubmed_url']),
                    "source": "PubMed"
                }],
                ids=[f"pubmed_{article['pmid']}_chunk_{i}"]
            )
    
    def _detect_section(self, chunk: str) -> str:
        """Detect which section of paper this chunk is from"""
        
        chunk_lower = chunk.lower()
        
        if 'abstract:' in chunk_lower or chunk.startswith('Abstract'):
            return "abstract"
        elif 'introduction' in chunk_lower or 'background' in chunk_lower:
            return "introduction"
        elif 'method' in chunk_lower or 'material' in chunk_lower:
            return "methods"
        elif 'result' in chunk_lower or 'finding' in chunk_lower:
            return "results"
        elif 'discussion' in chunk_lower or 'conclusion' in chunk_lower:
            return "discussion"
        elif 'title:' in chunk_lower:
            return "title"
        else:
            return "body"
    
    def collect_research_by_topics(self):
        """Collect research papers and store as chunks"""
        
        research_topics = {
            "graft_patency": {"query": "LIMA graft flow measurement CABG patency", "max_results": 15},
            "cpb_management": {"query": "cardiopulmonary bypass separation weaning criteria", "max_results": 15},
            "graft_flow_measurement": {"query": "transit time flow measurement coronary bypass", "max_results": 10},
            "pulsatility_index": {"query": "pulsatility index coronary graft assessment", "max_results": 10},
            "cabg_outcomes": {"query": "CABG outcomes mortality morbidity predictors", "max_results": 15},
            "off_pump_cabg": {"query": "off-pump coronary artery bypass OPCAB", "max_results": 10},
            "myocardial_protection": {"query": "cardioplegia myocardial protection cardiac surgery", "max_results": 10},
            "postop_complications": {"query": "CABG complications atrial fibrillation bleeding", "max_results": 15}
        }
        
        print(f"\n{'='*70}")
        print(f"📚 COLLECTING & CHUNKING RESEARCH PAPERS")
        print(f"{'='*70}\n")
        
        all_papers = []
        total_chunks = 0
        total_with_fulltext = 0
        
        for topic_key, topic_config in research_topics.items():
            articles = self.search_pubmed_by_topic(
                topic=topic_config['query'],
                topic_name=topic_key,
                max_results=topic_config['max_results']
            )
            
            self.papers_by_topic[topic_key] = articles
            
            for article in articles:
                full_text = ""
                if article['has_full_text']:
                    print(f"   📄 Fetching full text for PMID {article['pmid']}...")
                    full_text = self.fetch_full_text_from_pmc(article['pmc_id'])
                    if full_text:
                        total_with_fulltext += 1
                        print(f"      ✅ Got full text ({len(full_text)} chars)")
                    else:
                        print(f"      ⚠️  Full text not available")
                    time.sleep(0.4)
                
                # ✅ CHUNK AND STORE (not whole paper!)
                self.chunk_and_store_paper(article, full_text)
                
                # Count chunks
                if full_text:
                    estimated_chunks = len(full_text) // 1000 + len(article['abstract']) // 1000
                else:
                    estimated_chunks = len(article['abstract']) // 1000
                total_chunks += max(estimated_chunks, 1)
                
                all_papers.append(article)
            
            time.sleep(1)
        
        self.save_papers_to_json(all_papers)
        
        print(f"\n{'='*70}")
        print(f"✅ COLLECTION COMPLETE")
        print(f"{'='*70}")
        print(f"Papers collected: {len(all_papers)}")
        print(f"With full text: {total_with_fulltext}")
        print(f"Total chunks stored: ~{total_chunks}")
        print(f"{'='*70}\n")
        
        return all_papers
    
    def save_papers_to_json(self, papers: List[Dict]):
        """Save metadata"""
        output_data = {
            "total_papers": len(papers),
            "collection_date": datetime.now().isoformat(),
            "papers_by_topic": self.papers_by_topic,
            "all_papers": papers
        }
        with open(self.json_output, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
    
    def answer_question(self, query: str, topic: str = None, n_results: int = 10) -> str:
        """
        ✅ Answer question using CHUNKED retrieval
        Retrieves relevant chunks from multiple papers
        """
        
        print(f"\n🔍 Searching for: '{query}'")
        
        where_filter = {"topic": topic} if topic else None
        
        # ✅ Query retrieves CHUNKS, not whole papers
        results = self.research_collection.query(
            query_texts=[query],
            n_results=n_results,  # Get top 10 chunks
            where=where_filter
        )
        
        if not results['documents'] or not results['documents'][0]:
            return "No relevant research found."
        
        print(f"📄 Found {len(results['documents'][0])} relevant chunks from papers\n")
        
        # Group chunks by paper
        chunks_by_paper = {}
        for chunk, meta in zip(results['documents'][0], results['metadatas'][0]):
            pmid = meta['pmid']
            if pmid not in chunks_by_paper:
                chunks_by_paper[pmid] = {
                    "title": meta['title'],
                    "journal": meta['journal'],
                    "year": meta['year'],
                    "chunks": [],
                    "sections": []
                }
            chunks_by_paper[pmid]['chunks'].append(chunk)
            chunks_by_paper[pmid]['sections'].append(meta.get('section', 'unknown'))
        
        # Synthesize answer
        synthesis = f"ANSWER TO: {query}\n\n"
        synthesis += "=" * 70 + "\n\n"
        
        for i, (pmid, paper_data) in enumerate(chunks_by_paper.items(), 1):
            synthesis += f"SOURCE #{i}: {paper_data['title']}\n"
            synthesis += f"{paper_data['journal']} ({paper_data['year']}) | PMID: {pmid}\n"
            synthesis += f"Relevant sections: {', '.join(set(paper_data['sections']))}\n\n"
            
            synthesis += "Key Information:\n"
            for chunk in paper_data['chunks'][:2]:  # Show top 2 chunks from this paper
                # Extract key sentences (first 2-3 sentences from chunk)
                sentences = chunk.split('. ')[:3]
                for sentence in sentences:
                    if len(sentence.strip()) > 20:  # Filter out short fragments
                        synthesis += f"• {sentence.strip()}.\n"
            
            synthesis += "\n" + "-" * 70 + "\n\n"
        
        synthesis += f"SUMMARY: Information synthesized from {len(chunks_by_paper)} papers "
        synthesis += f"using {len(results['documents'][0])} relevant chunks.\n"
        
        return synthesis
    
    def query_and_synthesize(self, query: str, topic: str = None, n_results: int = 10):
        """Query and display synthesized answer"""
        answer = self.answer_question(query, topic, n_results)
        print(answer)
        return answer
    
    def get_statistics(self):
        """Get detailed statistics"""
        
        all_data = self.research_collection.get()
        total_chunks = len(all_data['ids'])
        
        # Count unique papers
        unique_pmids = set()
        topics = {}
        sections = {}
        with_fulltext = 0
        
        for metadata in all_data['metadatas']:
            unique_pmids.add(metadata['pmid'])
            
            topic = metadata.get('topic', 'unknown')
            topics[topic] = topics.get(topic, 0) + 1
            
            section = metadata.get('section', 'unknown')
            sections[section] = sections.get(section, 0) + 1
            
            if metadata.get('has_full_text'):
                with_fulltext += 1
        
        print(f"\n{'='*70}")
        print("📊 CHUNKED RESEARCH DATABASE STATISTICS")
        print(f"{'='*70}")
        print(f"Total Chunks: {total_chunks}")
        print(f"Unique Papers: {len(unique_pmids)}")
        print(f"Chunks with Full Text: {with_fulltext}")
        print(f"Avg chunks per paper: {total_chunks / len(unique_pmids):.1f}")
        print(f"\nBy Topic (chunks):")
        for topic, count in sorted(topics.items()):
            print(f"  {topic}: {count}")
        print(f"\nBy Section (chunks):")
        for section, count in sorted(sections.items()):
            print(f"  {section}: {count}")
        print(f"{'='*70}\n")
    
    def collect_research_by_topics(self):
        """Collect and chunk research papers"""
        
        research_topics = {
            "graft_patency": {"query": "LIMA graft flow measurement CABG patency", "max_results": 15},
            "cpb_management": {"query": "cardiopulmonary bypass separation weaning criteria", "max_results": 15},
            "graft_flow_measurement": {"query": "transit time flow measurement coronary bypass", "max_results": 10},
            "pulsatility_index": {"query": "pulsatility index coronary graft assessment", "max_results": 10},
            "cabg_outcomes": {"query": "CABG outcomes mortality morbidity predictors", "max_results": 15},
            "off_pump_cabg": {"query": "off-pump coronary artery bypass OPCAB", "max_results": 10},
            "myocardial_protection": {"query": "cardioplegia myocardial protection cardiac surgery", "max_results": 10},
            "postop_complications": {"query": "CABG complications atrial fibrillation bleeding", "max_results": 15}
        }
        
        print(f"\n{'='*70}")
        print(f"📚 COLLECTING & CHUNKING RESEARCH")
        print(f"{'='*70}\n")
        
        all_papers = []
        total_with_fulltext = 0
        total_chunks_created = 0
        
        for topic_key, topic_config in research_topics.items():
            articles = self.search_pubmed_by_topic(
                topic=topic_config['query'],
                topic_name=topic_key,
                max_results=topic_config['max_results']
            )
            
            self.papers_by_topic[topic_key] = articles
            
            for article in articles:
                full_text = ""
                if article['has_full_text']:
                    print(f"   📄 Fetching full text for PMID {article['pmid']}...")
                    full_text = self.fetch_full_text_from_pmc(article['pmc_id'])
                    if full_text:
                        total_with_fulltext += 1
                        print(f"      ✅ Got full text ({len(full_text)} chars)")
                    else:
                        print(f"      ⚠️  Full text not available")
                    time.sleep(0.4)
                
                # ✅ CHUNK AND STORE (LangChain splitter)
                self.chunk_and_store_paper(article, full_text)
                
                # Track chunk count
                text_for_chunking = article['abstract'] + (full_text if full_text else '')
                num_chunks = len(self.text_splitter.split_text(text_for_chunking))
                total_chunks_created += num_chunks
                
                all_papers.append(article)
            
            time.sleep(1)
        
        self.save_papers_to_json(all_papers)
        
        print(f"\n{'='*70}")
        print(f"✅ CHUNKING COMPLETE")
        print(f"{'='*70}")
        print(f"Papers: {len(all_papers)}")
        print(f"With full text: {total_with_fulltext}")
        print(f"Total chunks created: {total_chunks_created}")
        print(f"Avg chunks per paper: {total_chunks_created / len(all_papers):.1f}")
        print(f"{'='*70}\n")
        
        return all_papers


# ==================== MAIN ====================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("📚 CHUNKED RESEARCH COLLECTOR (LangChain)")
    print("="*70)
    print("Uses intelligent chunking for better RAG performance")
    print("="*70 + "\n")
    
    collector = ChunkedResearchCollector(
        chromadb_path="./cardiac_research_chunked_db",
        json_output="./cardiac_research_papers.json"
    )
    
    print("1. Collect & chunk research papers (~100 papers → ~500 chunks)")
    print("2. Show statistics")
    print("3. Ask question (get answer from chunks)")
    print("4. View JSON metadata\n")
    
    choice = input("Enter choice (1-4): ").strip()
    
    if choice == "1":
        collector.collect_research_by_topics()
        collector.get_statistics()
        
    elif choice == "2":
        collector.get_statistics()
        
    elif choice == "3":
        query = input("\nAsk your question: ")
        topic = input("Filter by topic (or Enter for all): ").strip() or None
        
        print("\n" + "="*70)
        collector.query_and_synthesize(query, topic=topic, n_results=10)
        print("="*70 + "\n")
        
    elif choice == "4":
        if Path(collector.json_output).exists():
            with open(collector.json_output, 'r') as f:
                data = json.load(f)
            print(f"\nPapers: {data['total_papers']}")
            for topic, papers in data['papers_by_topic'].items():
                print(f"  {topic}: {len(papers)} papers")
        else:
            print("❌ No JSON file")
    
    print("\n✅ Done!\n")