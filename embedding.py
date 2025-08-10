

import os
import json
import faiss
import pickle
import numpy as np
from dotenv import load_dotenv
import google.generativeai as genai

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # backend/
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

FAISS_INDEX_FILE = os.path.join(DATA_DIR, "faiss_index")
MAPPING_FILE = os.path.join(DATA_DIR, "mapping.pkl")

# Load environment variables
load_dotenv()
API_KEY = os.getenv("YOUR_GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("❌ GOOGLE_API_KEY not found in .env file")

# Configure Gemini
genai.configure(api_key=API_KEY)

# File to store FAISS index
INDEX_FILE = "faiss_index.bin"
METADATA_FILE = "faiss_metadata.pkl"

def get_embedding(text: str):
    """Generate embedding from Gemini API"""
    try:
        response = genai.embed_content(
            model="models/text-embedding-004",
            content=text
        )
        return np.array(response["embedding"], dtype="float32")
    except Exception as e:
        print(f"❌ Error getting embedding: {e}")
        return None

def create_or_load_index(embedding_size=768):
    """Create or load FAISS index"""
    if os.path.exists(INDEX_FILE) and os.path.exists(METADATA_FILE):
        index = faiss.read_index(INDEX_FILE)
        with open(METADATA_FILE, "rb") as f:
            metadata = pickle.load(f)
        print("✅ Loaded existing FAISS index")
    else:
        index = faiss.IndexFlatL2(embedding_size)
        metadata = []
        print("🆕 Created new FAISS index")
    return index, metadata

def save_index(index, metadata):
    """Save FAISS index and metadata"""
    faiss.write_index(index, INDEX_FILE)
    with open(METADATA_FILE, "wb") as f:
        pickle.dump(metadata, f)
    print("💾 Saved FAISS index")

def add_text_to_index(text: str, metadata_info: str | None = None):
    """Add text + metadata to FAISS. Stores full text in metadata for retrieval."""
    index, metadata = create_or_load_index()
    embedding = get_embedding(text)
    if embedding is not None:
        index.add(np.array([embedding]))
        metadata.append({
            "text": text,
            "tag": metadata_info or ""
        })
        save_index(index, metadata)
        print(f"✅ Added: {text[:50]}...")

def search_index(query, top_k=3):
    """Search FAISS for similar text"""
    index, metadata = create_or_load_index()
    query_embedding = get_embedding(query)
    if query_embedding is None:
        return []
    distances, indices = index.search(np.array([query_embedding]), top_k)
    results = [(metadata[i], float(distances[0][pos])) for pos, i in enumerate(indices[0]) if i < len(metadata)]
    return results

def rebuild_index():
    """Delete existing index files to start fresh."""
    for path in [INDEX_FILE, METADATA_FILE]:
        try:
            if os.path.exists(path):
                os.remove(path)
                print(f"🗑️ Removed {path}")
        except Exception as exc:
            print(f"⚠️ Could not remove {path}: {exc}")

def rebuild_index_from_employees():
    """Rebuild FAISS index using records from backend/data/employees.json."""
    employees_path = os.path.join(DATA_DIR, "employees.json")
    with open(employees_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    records = data["employees"] if isinstance(data, dict) and "employees" in data else data

    rebuild_index()

    count = 0
    for emp in records:
        combined_text = (
            f"Name: {emp.get('name', '')}\n"
            f"Skills: {', '.join(emp.get('skills', []))}\n"
            f"Experience: {emp.get('experience_years', 0)} years\n"
            f"Projects: {', '.join(emp.get('projects', []))}\n"
            f"Availability: {emp.get('availability', '')}\n"
            f"Domains: {', '.join(emp.get('domains', []))}\n"
            f"Certifications: {', '.join(emp.get('certifications', []))}"
        )
        add_text_to_index(combined_text, metadata_info=emp.get("name", ""))
        count += 1
    print(f"✅ Rebuilt index with {count} employee records.")

# -------------------- HR FAQ INGESTION --------------------
DEFAULT_HR_FAQ = [
    {"q": "Where is the HR department?", "a": "The HR department is on the second floor."},
    {"q": "How many paid leaves do employees get per year?", "a": "Employees are entitled to 20 days of paid leave per year."},
    {"q": "What are the standard office hours?", "a": "Standard office hours are 9:00 AM to 6:00 PM, Monday to Friday."},
    {"q": "Is work from home allowed?", "a": "Work from home is allowed up to 2 days per week with manager approval."},
    {"q": "Where can I find the holiday list?", "a": "The company holiday list is available on the intranet under HR Policies > Holidays."},
]

def ingest_faqs(faq_items, tag: str = "HR FAQ"):
    """Ingest a list of FAQs into the FAISS index. Each item is a dict with keys 'q' and 'a'."""
    added = 0
    for item in faq_items:
        question = (item.get("q") or "").strip()
        answer = (item.get("a") or "").strip()
        if not question or not answer:
            continue
        text = f"Q: {question}\nA: {answer}"
        add_text_to_index(text, metadata_info=tag)
        added += 1
    print(f"✅ Ingested {added} FAQ entries.")

def seed_default_hr_faq(preclear: bool = False):
    """Seed the index with a default set of HR FAQs. Set preclear=True to wipe existing index first."""
    if preclear:
        rebuild_index()
    ingest_faqs(DEFAULT_HR_FAQ, tag="HR FAQ")

def add_employees_to_index():
    """Append employees from backend/data/employees.json to the existing FAISS index (no deletion)."""
    employees_path = os.path.join(DATA_DIR, "employees.json")
    with open(employees_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    records = data["employees"] if isinstance(data, dict) and "employees" in data else data

    count = 0
    for emp in records:
        combined_text = (
            f"Name: {emp.get('name', '')}\n"
            f"Skills: {', '.join(emp.get('skills', []))}\n"
            f"Experience: {emp.get('experience_years', 0)} years\n"
            f"Projects: {', '.join(emp.get('projects', []))}\n"
            f"Availability: {emp.get('availability', '')}\n"
            f"Domains: {', '.join(emp.get('domains', []))}\n"
            f"Certifications: {', '.join(emp.get('certifications', []))}"
        )
        add_text_to_index(combined_text, metadata_info=emp.get("name", ""))
        count += 1
    print(f"✅ Appended {count} employee records to index.")

# Example usage
if __name__ == "__main__":
    # Append-only defaults: seed FAQs and add employees without clearing any existing index
    seed_default_hr_faq(preclear=False)
    add_employees_to_index()
