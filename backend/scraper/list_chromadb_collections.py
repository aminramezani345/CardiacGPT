import os
import chromadb

# List of ChromaDB directories to check
chromadb_dirs = [
    "cardiac_research_chunked_db",
    "drug_knowledge_db",
    "cardiac_research_db",
    "research_chunked_db",
    "medical_kb"
]

base_path = os.path.dirname(os.path.abspath(__file__))

for db_dir in chromadb_dirs:
    db_path = os.path.join(base_path, db_dir)
    if os.path.exists(db_path):
        print(f"\n=== Collections in {db_dir} ===")
        try:
            client = chromadb.PersistentClient(path=db_path)
            collections = client.list_collections()
            if collections:
                for col in collections:
                    print(f"- {col.name}")
            else:
                print("(No collections found)")
        except Exception as e:
            print(f"Error accessing {db_dir}: {e}")
    else:
        print(f"\n{db_dir} does not exist.")
