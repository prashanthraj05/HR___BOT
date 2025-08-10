
"""
Phase 4 HR Chat Service
- Conversation memory (sliding window)
- Clarification prompts for low-confidence retrieval
- Markdown-style formatted replies
- FAISS dimension check vs local SBERT
- Test mode (--test) to run example queries
"""
# chat_service.py
import os
import sys
import faiss
import pickle
import numpy as np
from collections import deque
from typing import List, Tuple, Optional

from dotenv import load_dotenv

# Local semantic encoder (for memory & rephrase checks)
from sentence_transformers import SentenceTransformer

# Gemini SDK (for generation and FAISS query embeddings)
import google.generativeai as genai

# -------------------- CONFIG & ENV --------------------
load_dotenv()

GEMINI_API_KEY = os.environ.get("YOUR_GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("Please set GEMINI_API_KEY (YOUR_GEMINI_API_KEY) in your environment or .env")

genai.configure(api_key=GEMINI_API_KEY)

# -------------------- PATHS (robust) --------------------
THIS_DIR = os.path.dirname(os.path.abspath(__file__))           # backend/services
BACKEND_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))     # backend
DATA_DIR = os.path.join(BACKEND_DIR, "data")

# Candidate names (script will try to locate a pair)
CANDIDATE_INDEX_NAMES = [
    os.path.join(THIS_DIR, "faiss_index.bin"),
    os.path.join(THIS_DIR, "faiss_index"),
    os.path.join(BACKEND_DIR, "faiss_index.bin"),
    os.path.join(BACKEND_DIR, "faiss_index"),
    os.path.join(DATA_DIR, "faiss_index.bin"),
    os.path.join(DATA_DIR, "faiss_index"),
]
CANDIDATE_MAP_NAMES = [
    os.path.join(THIS_DIR, "faiss_metadata.pkl"),
    os.path.join(THIS_DIR, "faiss_mapping.pkl"),
    os.path.join(BACKEND_DIR, "faiss_mapping.pkl"),
    os.path.join(BACKEND_DIR, "faiss_metadata.pkl"),
    os.path.join(DATA_DIR, "faiss_mapping.pkl"),
    os.path.join(DATA_DIR, "faiss_metadata.pkl"),
]

def find_faiss_files() -> Tuple[str, str]:
    for idx_path in CANDIDATE_INDEX_NAMES:
        for map_path in CANDIDATE_MAP_NAMES:
            if os.path.exists(idx_path) and os.path.exists(map_path):
                return idx_path, map_path
    # final attempt: search common directories
    for root in (THIS_DIR, BACKEND_DIR, DATA_DIR):
        if os.path.isdir(root):
            for fname in os.listdir(root):
                if "faiss" in fname.lower():
                    candidate_idx = os.path.join(root, fname)
                    for mapname in ("faiss_mapping.pkl", "faiss_metadata.pkl", "mapping.pkl"):
                        mp = os.path.join(root, mapname)
                        if os.path.exists(candidate_idx) and os.path.exists(mp):
                            return candidate_idx, mp
    raise FileNotFoundError(
        "Could not locate FAISS index + mapping files. Put them in backend/, backend/data/, or backend/services/."
    )

FAISS_INDEX_FILE, MAPPING_FILE = find_faiss_files()
print(f"Using FAISS index: {FAISS_INDEX_FILE}")
print(f"Using mapping file: {MAPPING_FILE}")

# -------------------- MODELS & CACHE --------------------
SBERT_MODEL_NAME = "all-MiniLM-L6-v2"
print("Loading SBERT model:", SBERT_MODEL_NAME)
try:
    sbert = SentenceTransformer(SBERT_MODEL_NAME)
except Exception as exc:
    print("Warning: Could not load SBERT from Hugging Face (offline or DNS?). Using lightweight fallback.")

    class SimpleHasherEncoder:
        """
        Offline-safe fallback encoder for paraphrase checks.
        Not semantically rich, but deterministic and fast.
        """

        def __init__(self, dimension: int = 256):
            self._dim = int(dimension)

        def get_sentence_embedding_dimension(self) -> int:
            return self._dim

        def _hash_to_vec(self, text: str) -> np.ndarray:
            # Simple hashing-based embedding
            vec = np.zeros(self._dim, dtype="float32")
            if not text:
                return vec
            # Use multiple hash functions over tokens
            tokens = [t for t in text.lower().split() if t]
            for idx, tok in enumerate(tokens):
                h = abs(hash(tok))
                pos = h % self._dim
                vec[pos] += 1.0
                # add position signal
                vec[(pos + idx) % self._dim] += 0.3
            # normalize
            n = np.linalg.norm(vec)
            if n > 0:
                vec /= n
            return vec

        def encode(self, sentences, convert_to_numpy: bool = True):
            if isinstance(sentences, str):
                return self._hash_to_vec(sentences)
            arr = np.vstack([self._hash_to_vec(s) for s in sentences])
            return arr if convert_to_numpy else arr.tolist()

    sbert = SimpleHasherEncoder(256)

_cached_index = None
_cached_mapping = None

def load_faiss_once():
    global _cached_index, _cached_mapping
    if _cached_index is not None and _cached_mapping is not None:
        return _cached_index, _cached_mapping
    print("Loading FAISS index...")
    _cached_index = faiss.read_index(FAISS_INDEX_FILE)
    print("Loading mapping...")
    with open(MAPPING_FILE, "rb") as f:
        _cached_mapping = pickle.load(f)
    try:
        print(f"FAISS index dimension: {_cached_index.d}, total vectors: {_cached_index.ntotal}")
    except Exception:
        pass
    return _cached_index, _cached_mapping

def check_embedding_dim_match():
    # Warn-only; retrieval uses Gemini embeddings which should match a 768-d FAISS index
    idx, _ = load_faiss_once()
    try:
        faiss_dim = idx.d
    except Exception:
        faiss_dim = None
    sbert_dim = sbert.get_sentence_embedding_dimension()
    if faiss_dim and sbert_dim != faiss_dim:
        print(
            f"Note: SBERT dim={sbert_dim} differs from FAISS dim={faiss_dim}. "
            "This is OK: retrieval uses Gemini embeddings; SBERT is for paraphrase memory only."
        )

# -------------------- CONVERSATION MEMORY --------------------
SESSION_MEMORY = deque(maxlen=8)  # [{"user":..., "bot":..., "user_emb":...}]
PARAPHRASE_REUSE_THRESHOLD = 0.90

# Lightweight conversational context (in-memory). If you add sessions, key by session id.
CONVO_CONTEXT = {
    "candidates": [],           # last suggested candidates (dicts)
    "pending_action": None,     # one of: None, "await_schedule_confirm", "await_send_invites_confirm"
}

# -------------------- UTILITIES --------------------
def compute_cosine_np(a: np.ndarray, b: np.ndarray) -> float:
    if a is None or b is None:
        return -1.0
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return -1.0
    return float(np.dot(a, b) / (na * nb))

# -------------------- RETRIEVAL --------------------
def retrieve_topk_semantic(query: str, top_k: int = 5) -> Tuple[List[dict], List[float]]:
    """
    Retrieval:
    - Query embed with Gemini (text-embedding-004, 768-d)
    - FAISS L2 search
    - Convert L2 distance to pseudo-similarity = 1/(1+d)
    - Return matched mapping entries + scores
    """
    idx, mapping = load_faiss_once()

    try:
        resp = genai.embed_content(model="models/text-embedding-004", content=query)
        q_vec = np.array(resp.get("embedding", []), dtype="float32")
    except Exception:
        return [], []

    if q_vec.ndim == 1:
        query_vector = np.expand_dims(q_vec, axis=0)
    else:
        query_vector = q_vec

    D, I = idx.search(query_vector, top_k)

    results, scores = [], []
    for pos, idx_id in enumerate(I[0]):
        if idx_id == -1:
            continue
        entry = None
        if isinstance(mapping, list):
            if 0 <= idx_id < len(mapping):
                entry = mapping[idx_id]
        elif isinstance(mapping, dict):
            entry = mapping.get(idx_id)
        if entry is None:
            continue
        dist = float(D[0][pos])
        sim = 1.0 / (1.0 + dist)
        results.append(entry)
        scores.append(sim)

    paired = sorted(zip(results, scores), key=lambda x: x[1], reverse=True)
    final_results = [p[0] for p in paired]
    final_scores = [p[1] for p in paired]
    return final_results, final_scores

# -------------------- CLARIFICATION & FALLBACK --------------------
def generate_clarifying_question(query: str) -> str:
    q = query.lower()
    if any(k in q for k in ("leave", "vacation", "maternity", "sick")):
        return "Do you mean annual leave, sick leave, or maternity leave?"
    if any(k in q for k in ("contact", "email", "phone")):
        return "Do you want an email address or a phone number?"
    if any(k in q for k in ("where", "location", "office")):
        return "Are you asking for the HR office location or a specific person's location?"
    return "Could you clarify whether you mean a company-wide policy or a specific team/employee?"

def smart_fallback_suggestions() -> str:
    _, mapping = load_faiss_once()
    candidates = set()
    sample = mapping if isinstance(mapping, list) else list(mapping.values())
    sample = sample[:200]
    for item in sample:
        if isinstance(item, dict):
            for k in ("name",):
                if k in item:
                    candidates.add(str(item[k]))
            for k in ("domains", "skills"):
                if k in item and isinstance(item[k], list):
                    candidates.update([str(x) for x in item[k][:2]])
        else:
            for w in str(item).split():
                if len(w) > 4:
                    candidates.add(w.strip(",."))
    picks = list(candidates)[:6]
    return "I couldn't find enough info. Try asking about: " + ", ".join(picks)

# -------------------- GENERATION (polished human tone) --------------------
def generate_with_gemini(query: str, context_text: str, memory_text: str) -> Optional[str]:
    """
    Natural, human response with structure. No hallucinations.
    """
    prompt = f"""
You are an expert HR resource assistant. Your job is to answer with a
short, professional, and friendly tone. Use ONLY the provided context
and conversation history. Do not invent employees, skills, or projects.

STYLE GUIDE
- Open with one sentence that mirrors the user's need.
- If the user asks for people, return a numbered list of 2–4 candidates.
- For each candidate: **bold name** — years, key skills, 1 project aligned to the query, availability.
- Keep lines short and scannable; prefer bullets.
- End with a helpful next-step question (CTA).
- If context is insufficient, ask 1 clarifying question or say you don't know.

CONVERSATION HISTORY
{memory_text}

CONTEXT (snippets from employee profiles / policies)
{context_text}

USER QUESTION
{query}

RULES
- Do NOT fabricate names or details not present in the context.
- Prefer healthcare/ML alignment when relevant.
- If no candidate fits, say so and suggest a filter to adjust.

Return plain text (no markdown code fences).
"""
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        txt = getattr(response, "text", "") or ""
        return txt.strip() or None
    except Exception as exc:
        print("Gemini error:", exc)
        return None

# -------------------- STRUCTURED EMPLOYEE RESPONSES --------------------
def _is_employee_entry(entry: dict) -> bool:
    return isinstance(entry, dict) and ("name" in entry or "skills" in entry or "projects" in entry)

def _relevant_project(query_lower: str, projects: List[str]) -> Optional[str]:
    if not projects:
        return None
    if any(k in query_lower for k in ("health", "medical", "clinic", "ehr", "patient", "diagnos")):
        for p in projects:
            pl = str(p).lower()
            if any(k in pl for k in ("health", "medical", "clinic", "ehr", "patient", "diagnos")):
                return p
    return projects[0]

def _score_employee(query: str, e: dict) -> float:
    q = query.lower()
    skills = [str(s).lower() for s in e.get("skills", [])]
    domains = [str(d).lower() for d in e.get("domains", [])]
    projects = [str(p).lower() for p in e.get("projects", [])]
    score = 0.0
    if "machine learning" in q or "ml" in q:
        if any(s in skills for s in ("ml", "machine learning", "tensorflow", "pytorch", "scikit-learn", "scikit")):
            score += 1.2
    if any(k in q for k in ("health", "medical", "clinic", "ehr", "patient")):
        if any("health" in d or "medical" in d for d in domains) or any("health" in p or "medical" in p for p in projects):
            score += 1.0
    for tok in q.split():
        if tok in skills or tok in domains:
            score += 0.08
    score += min(float(e.get("experience_years", 0)) / 20.0, 0.3)
    if e.get("availability", "").lower() == "available":
        score += 0.1
    return score

def _format_one_candidate(e: dict, query_lower: str) -> str:
    name = e.get("name", "Unknown")
    yrs = e.get("experience_years")
    years_txt = f"{int(yrs)} years" if isinstance(yrs, (int, float)) else "experience: n/a"
    skills = ", ".join(e.get("skills", [])[:6]) or "skills: n/a"
    proj = _relevant_project(query_lower, [str(p) for p in e.get("projects", [])]) or "relevant project"
    avail = e.get("availability", "n/a")
    return f"**{name}** — {years_txt}; key skills: {skills}; notable project: {proj}; availability: {avail}."

def format_employees_response(query: str, entries: List[dict], max_candidates: int = 3) -> str:
    ql = query.lower()
    emps = [e for e in entries if _is_employee_entry(e)]
    if not emps:
        return ""

    ranked = sorted(emps, key=lambda e: _score_employee(query, e), reverse=True)[:max_candidates]

    lines = []
    lines.append(f"Based on your request — {query.strip()} — here are the best matches:")
    lines.append("")

    # Save in conversation context to enable follow-ups like "schedule interviews" or "send invites"
    try:
        CONVO_CONTEXT["candidates"] = ranked
        CONVO_CONTEXT["pending_action"] = "await_schedule_confirm"
    except Exception:
        pass

    for i, e in enumerate(ranked, start=1):
        lines.append(f"{i}. " + _format_one_candidate(e, ql))

    lines.append("")
    lines.append("Would you like me to schedule interviews for them, send invitations, or share full profiles?")
    return "\n".join(lines).strip()

# -------------------- MAIN PIPELINE --------------------
def answer_query_pipeline(query: str, interactive: bool = True) -> str:
    # 0) intent handling for follow-ups (schedule/send invites)
    qlower = query.strip().lower()
    if CONVO_CONTEXT.get("candidates"):
        cands = CONVO_CONTEXT.get("candidates", [])
        if any(word in qlower for word in ["schedule", "interview", "book", "arrange"]):
            CONVO_CONTEXT["pending_action"] = None
            names = ", ".join([c.get("name", "Unknown") for c in cands])
            return f"Got it. I’ll propose interview time slots for: {names}. Do you prefer mornings or afternoons this week?"
        if any(word in qlower for word in ["send", "invite", "invitation", "email"]):
            CONVO_CONTEXT["pending_action"] = None
            names = ", ".join([c.get("name", "Unknown") for c in cands])
            return f"Great. I’ll prepare interview invitations for: {names}. Should I CC anyone from your team?"

    # 1) memory reuse (paraphrase)
    q_emb = sbert.encode(query, convert_to_numpy=True)
    for item in reversed(SESSION_MEMORY):
        prev_emb = item.get("user_emb")
        if prev_emb is None:
            continue
        sim = compute_cosine_np(q_emb, prev_emb)
        if sim >= PARAPHRASE_REUSE_THRESHOLD:
            return item["bot"]

    # 2) retrieve top-k
    results, scores = retrieve_topk_semantic(query, top_k=6)
    filtered = [(r, s) for r, s in zip(results, scores) if s >= 0.35]

    if not filtered:
        if interactive:
            clar = generate_clarifying_question(query)
            return clar  # gentle interactive nudge
        return smart_fallback_suggestions()

    # 3) build merged context from top filtered entries
    top_entries = [r for r, _ in filtered][:4]

    # 3a) if these look like employees, return structured polished text (no LLM needed)
    employee_like = [_e for _e in top_entries if _is_employee_entry(_e)]
    if employee_like:
        structured = format_employees_response(query, employee_like, max_candidates=3)
        if structured:
            SESSION_MEMORY.append({"user": query, "bot": structured, "user_emb": q_emb})
            return structured
        # else fall through to LLM

    # 3b) build text context for LLM
    context_texts = []
    for entry in top_entries:
        if isinstance(entry, dict):
            if "text" in entry:
                context_texts.append(entry["text"])
            else:
                parts = []
                if "name" in entry: parts.append(f"Name: {entry['name']}")
                if "skills" in entry: parts.append("Skills: " + ", ".join(entry.get("skills", [])))
                if "projects" in entry: parts.append("Projects: " + ", ".join(entry.get("projects", [])))
                if "experience_years" in entry: parts.append(f"Experience: {entry.get('experience_years', 'n/a')} years")
                if "availability" in entry: parts.append(f"Availability: {entry.get('availability', 'n/a')}")
                context_texts.append("\n".join(parts))
        else:
            context_texts.append(str(entry))
    merged_context = "\n\n".join(context_texts)

    # 3) compose memory text for LLM
    memory_text = "\n".join([f"User: {x['user']}\nBot: {x['bot']}" for x in list(SESSION_MEMORY)[-6:]])

    # 4) generate with Gemini (polished)
    gen = generate_with_gemini(query, merged_context, memory_text)
    if gen:
        SESSION_MEMORY.append({"user": query, "bot": gen, "user_emb": q_emb})
        return gen

    # 5) final fallback: raw context
    fallback_text = "(From documents)\n" + merged_context
    SESSION_MEMORY.append({"user": query, "bot": fallback_text, "user_emb": q_emb})
    return fallback_text

# -------------------- CLI & TESTS --------------------
DEFAULT_TEST_QUERIES = [
    ("Where is the HR department?", ["hr", "floor", "location"]),
    ("Who is experienced in Python and AWS?", ["python", "aws"]),
    ("Find someone with machine learning experience", ["machine learning", "ml", "scikit"]),
    ("Who worked on HR Chatbot?", ["hr chatbot", "namrata", "Namrata"]),
    ("What is the leave policy?", ["leave", "days", "paid"]),
    ("Who is available for a React Native project?", ["react native", "available"]),
    ("Who has GCP and Kubernetes experience?", ["gcp", "kubernetes"]),
    ("How many years experience does Amit have?", ["7", "Amit"]),
]

def run_tests():
    print("\n=== Running Functional Tests ===")
    idx, _ = load_faiss_once()
    print(f"Index vectors: {getattr(idx, 'ntotal', 'unknown')}")
    passed = 0
    for q, keywords in DEFAULT_TEST_QUERIES:
        print("\nQuery:", q)
        ans = answer_query_pipeline(q, interactive=False)
        print("Answer:", ans[:300].replace("\n", " | "))
        ok = any(kw.lower() in ans.lower() for kw in keywords)
        if ok:
            print("✅ PASS")
            passed += 1
        else:
            print("❌ FAIL (keyword not found)")
    print(f"\nPassed {passed}/{len(DEFAULT_TEST_QUERIES)} tests.")

def run_cli():
    check_embedding_dim_match()
    print("\nHR Bot (polished responses). Type 'exit' to quit, 'test' to run tests.")
    while True:
        q = input("\nYou: ").strip()
        if not q:
            continue
        if q.lower() in ("exit", "quit"):
            print("Bye 👋")
            break
        if q.lower() == "test":
            run_tests()
            continue
        ans = answer_query_pipeline(q, interactive=True)
        print("\nBot:\n", ans)

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("--test", "test"):
        run_tests()
    else:
        run_cli()
