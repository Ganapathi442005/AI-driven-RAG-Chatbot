from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os, uuid, requests, shutil
from dotenv import load_dotenv
from datetime import datetime

from sqlalchemy import create_engine, Column, String, Text, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker

import faiss
import numpy as np
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

# ==============================
# 🔥 MEMORY STORE (ONLY ONCE)
# ==============================
last_question_store = {}

# ==============================
# 🔥 ENV LOAD
# ==============================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_PATH)

API_KEY = os.getenv("OPENROUTER_API_KEY")

# ==============================
# 🔥 SAFETY CHECK (IMPORTANT)
# ==============================
if not API_KEY:
    raise ValueError("❌ OPENROUTER_API_KEY not found in .env file")

# ==============================
# 🔥 API CONFIG
# ==============================
url = "https://openrouter.ai/api/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

print("✅ API Key Loaded Successfully")

# ==============================
# DATABASE
# ==============================
DATABASE_URL = "sqlite:///./app.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True)
    password = Column(String)

class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String)
    title = Column(String)
    updated_at = Column(DateTime, default=datetime.utcnow)

class Message(Base):
    __tablename__ = "messages"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String)
    role = Column(String)
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# ==============================
# RAG (FIXED WITH ISOLATION)
# ==============================
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)

model = SentenceTransformer("all-MiniLM-L6-v2")
chunks = []
index = None


def make_conversation_title(message: str) -> str:
    clean = " ".join((message or "").strip().split())
    if not clean:
        return "New Chat"
    words = clean.split(" ")
    short_title = " ".join(words[:8])
    return short_title if len(short_title) <= 48 else f"{short_title[:45].rstrip()}..."


def reset_uploads_for_new_chat():
    # User requested uploads be refreshed for every new chat.
    if os.path.exists(UPLOADS_DIR):
        shutil.rmtree(UPLOADS_DIR, ignore_errors=True)
    os.makedirs(UPLOADS_DIR, exist_ok=True)

def init_rag(user_id, conversation_id):
    global chunks, index

    folder = os.path.join(UPLOADS_DIR, user_id, conversation_id)

    if not os.path.exists(folder):
        chunks = []
        index = None
        return

    text = ""

    for file in os.listdir(folder):
        if file.endswith(".pdf"):
            reader = PdfReader(os.path.join(folder, file))
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    text += t + " "

    if not text.strip():
        chunks = []
        index = None
        return

    chunk_size = 500
    overlap = 100

    chunks = [
        text[i:i+chunk_size]
        for i in range(0, len(text), chunk_size-overlap)
        if len(text[i:i+chunk_size].strip()) > 50
    ]

    embeddings = model.encode(chunks)
    index = faiss.IndexFlatL2(len(embeddings[0]))
    index.add(np.array(embeddings))


# ==============================
# REQUEST
# ==============================
class ChatRequest(BaseModel):
    message: str
    user_id: str
    conversation_id: str | None = None

# ==============================
# AI (FINAL CLEAN WORKING VERSION)
# ==============================
def answer_query(query, user_id, conversation_id):
    init_rag(user_id, conversation_id)

    key = f"{user_id}_{conversation_id}"
    q = query.lower().strip()

    context = ""

    if index is not None:
        emb = model.encode([query])
        _, I = index.search(np.array(emb), min(5, len(chunks)))
        context = "\n".join([chunks[i] for i in I[0]])

    # ==============================
    # 🔥 HANDLE LEVEL SELECTION (1/2/3)
    # ==============================
    if q in ["1", "2", "3", "beginner", "medium", "advanced"]:
        if key not in last_question_store:
            return "⚠️ Please ask a question first."

        original_query = last_question_store[key]

        if q in ["1", "beginner"]:
            level = "Explain in very simple terms like for a school student."
        elif q in ["3", "advanced"]:
            level = "Give a deep and technical explanation."
        else:
            level = "Give a clear and easy-to-understand explanation."

        query = original_query

    else:
        # store latest question
        last_question_store[key] = query

        # ==============================
        # 🔥 ASK LEVEL ONLY IF "EXPLAIN"
        # ==============================
        if "explain" in q and not any(word in q for word in [
            "5th", "beginner", "simple", "child",
            "advanced", "technical",
            "brief", "short", "medium"
        ]):
            return """I can explain this in different ways:

1️⃣ Beginner (very simple)
2️⃣ Medium (normal explanation)
3️⃣ Advanced (technical explanation)

👉 Reply with 1, 2, or 3."""

        # ==============================
        # 🔥 LEVEL DETECTION
        # ==============================
        if "5th" in q or "beginner" in q or "simple" in q or "child" in q:
            level = "Explain in very simple terms like for a school student."
        elif "advanced" in q or "technical" in q:
            level = "Give a deep and technical explanation."
        elif "brief" in q or "short" in q:
            level = "Give a short and clear explanation."
        else:
            level = "Give a clear and easy-to-understand explanation."

    # ==============================
    # 🔥 PROMPT BUILDING
    # ==============================
    if len(context.strip()) < 50:
        prompt = f"""
You are an intelligent assistant.

{level}

Answer clearly and directly.

Question:
{query}
"""
    else:
        prompt = f"""
You are an intelligent assistant.

{level}

STRICT:
- Answer ONLY from context
- If not found → "The document does not contain this information."

Context:
{context}

Question:
{query}
"""

    # ==============================
    # 🔥 API CALL
    # ==============================
    res = requests.post(
        url,
        headers=headers,
        json={
            "model": "openai/gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}]
        }
    )

    data = res.json()

    if "choices" in data:
        return data["choices"][0]["message"]["content"]

    return "⚠️ Error generating response"

# FASTAPI
# ==============================
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==============================
# AUTH
# ==============================
@app.post("/signup")
def signup(data: dict):
    db = SessionLocal()

    if db.query(User).filter(User.email == data["email"]).first():
        raise HTTPException(400, "Email exists")

    user = User(email=data["email"], password=data["password"])
    db.add(user)
    db.commit()

    return {"id": user.id, "email": user.email}


@app.post("/login")
def login(data: dict):
    db = SessionLocal()

    user = db.query(User).filter(User.email == data["email"]).first()

    if not user or user.password != data["password"]:
        raise HTTPException(401, "Invalid")

    return {"id": user.id, "email": user.email}


# ==============================
# CHAT (FIXED)
# ==============================
@app.post("/chat/")
def chat(req: ChatRequest):
    db = SessionLocal()

    if not req.conversation_id:
        reset_uploads_for_new_chat()
        conv = Conversation(user_id=req.user_id, title=make_conversation_title(req.message))
        db.add(conv)
        db.commit()
        db.refresh(conv)
        conversation_id = conv.id
    else:
        conversation_id = req.conversation_id
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conv and (not conv.title or conv.title.strip().lower() == "new chat"):
            conv.title = make_conversation_title(req.message)

    db.add(Message(conversation_id=conversation_id, role="user", content=req.message))

    reply = answer_query(req.message, req.user_id, conversation_id)

    db.add(Message(conversation_id=conversation_id, role="assistant", content=reply))
    db.commit()

    return {
        "response": reply,
        "conversation_id": conversation_id,
        "message_id": str(uuid.uuid4())
    }


# ==============================
# HISTORY
# ==============================
@app.get("/conversations")
def get_conversations(user_id: str):
    db = SessionLocal()
    return db.query(Conversation).filter(Conversation.user_id == user_id).all()


@app.post("/conversations")
def create_conversation(user_id: str, title: str):
    db = SessionLocal()
    reset_uploads_for_new_chat()
    conv = Conversation(user_id=user_id, title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@app.get("/conversations/{conv_id}/messages")
def get_messages(conv_id: str):
    db = SessionLocal()
    return db.query(Message).filter(Message.conversation_id == conv_id).all()


# ==============================
# UPLOAD (FIXED)
# ==============================
@app.post("/upload")
def upload(file: UploadFile = File(...), user_id: str = "", conversation_id: str = ""):
    folder = os.path.join(UPLOADS_DIR, user_id, conversation_id)
    os.makedirs(folder, exist_ok=True)

    path = os.path.join(folder, file.filename)

    with open(path, "wb") as f:
        f.write(file.file.read())

    return {"msg": "uploaded"}


# ==============================
# ROOT
# ==============================
@app.get("/")
def root():
    return {"status": "running"}