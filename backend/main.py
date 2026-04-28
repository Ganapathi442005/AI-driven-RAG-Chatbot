import os
import requests
import faiss
import numpy as np
import pickle
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

# ==============================
# 🔥 LOAD ENV
# ==============================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

API_KEY = os.getenv("OPENROUTER_API_KEY")
print("🔑 DEBUG API KEY:", API_KEY)

if not API_KEY:
    raise ValueError("❌ OPENROUTER_API_KEY not found!")

# ==============================
# 🔹 FILES
# ==============================
EMBED_FILE = os.path.join(BASE_DIR, "embeddings.pkl")
CHUNK_FILE = os.path.join(BASE_DIR, "chunks.pkl")

# ==============================
# 🔹 LOAD / BUILD DATA
# ==============================
if os.path.exists(EMBED_FILE):
    print("⚡ Loading cached data...")
    chunk_embeddings = pickle.load(open(EMBED_FILE, "rb"))
    chunks = pickle.load(open(CHUNK_FILE, "rb"))

else:
    print("📄 Reading PDFs...")
    text = ""

    for file in os.listdir(BASE_DIR):
        if file.endswith(".pdf"):
            print(f"Reading: {file}")
            reader = PdfReader(os.path.join(BASE_DIR, file))

            for page in reader.pages:
                extracted = page.extract_text()
                if extracted:
                    cleaned = " ".join(extracted.replace("\n", " ").split())
                    text += cleaned + " "

    # 🔥 ADVANCED CHUNKING (overlap)
    chunk_size = 500
    overlap = 120

    chunks = []
    for i in range(0, len(text), chunk_size - overlap):
        chunk = text[i:i + chunk_size]
        if len(chunk.strip()) > 80:
            chunks.append(chunk)

    print(f"✅ Total chunks created: {len(chunks)}")

    # 🔹 EMBEDDINGS
    model = SentenceTransformer("all-MiniLM-L6-v2")
    print("⚡ Creating embeddings...")
    chunk_embeddings = model.encode(chunks)

    pickle.dump(chunk_embeddings, open(EMBED_FILE, "wb"))
    pickle.dump(chunks, open(CHUNK_FILE, "wb"))

# ==============================
# 🔹 FAISS SETUP
# ==============================
model = SentenceTransformer("all-MiniLM-L6-v2")

dimension = len(chunk_embeddings[0])
index = faiss.IndexFlatL2(dimension)
index.add(np.array(chunk_embeddings))

print("✅ RAG READY")

# ==============================
# 🔥 MAIN FUNCTION
# ==============================
def answer_query(query: str) -> str:
    try:
        query_lower = query.lower()

        # 🔹 EMBEDDING SEARCH
        query_embedding = model.encode([query])

        # 🔥 SMART K
        k = 10 if ("list" in query_lower or "all" in query_lower) else 6
        k = min(k, len(chunks))

        distances, indices = index.search(np.array(query_embedding), k)
        retrieved_chunks = [chunks[i] for i in indices[0]]

        # 🔥 KEYWORD BOOST
        keyword_chunks = [
            chunk for chunk in chunks
            if any(word in chunk.lower() for word in query_lower.split())
        ]

        # 🔥 MERGE BOTH
        final_chunks = list(set(retrieved_chunks + keyword_chunks[:5]))

        context = "\n\n".join(final_chunks)

        print("\n🔍 Retrieved context preview:")
        print(context[:400])

        # 🔥 SMART PROMPT (MOST IMPORTANT FIX)
        prompt = f"""
You are a smart AI assistant.

Follow these rules:
1. If the context contains relevant information, use it.
2. If the context is not relevant, ignore it.
3. Always give the best possible answer.

Context:
{context}

Question:
{query}
"""

        # 🔹 API CALL
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "openai/gpt-4o-mini",
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            },
            timeout=30
        )

        result = response.json()

        if "choices" in result:
            return result["choices"][0]["message"]["content"]
        else:
            return f"⚠️ API Error: {result}"

    except Exception as e:
        return f"⚠️ Error: {str(e)}"