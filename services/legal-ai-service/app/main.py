from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any
from groq import Groq

from app.config import settings
from app.token_verify import get_current_user
from app.seed import seed_database
from app.retrieval import get_retrieval_engine

app = FastAPI(title="SafeSaathi Legal AI Assistant Service")

# CORS Middleware setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup Lifespan hook
@app.on_event("startup")
def on_startup():
    print("Starting up Legal AI Service...")
    # Seed BNS/IPC sections
    seed_database()
    # Load retrieval engine and embed docs
    get_retrieval_engine()

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []

@app.get("/legal/health")
def health_check():
    return {"status": "ok", "service": "legal-ai-service"}

@app.post("/legal/chat")
def legal_chat(req: ChatRequest, current_user: dict = Depends(get_current_user)):
    if not settings.groq_api_key:
        raise HTTPException(
            status_code=500,
            detail="Groq API Key is not configured on the server."
        )

    # 1. Retrieve relevant safety laws via Hybrid Search
    engine = get_retrieval_engine()
    retrieved_docs = engine.search(req.message, top_k=3)
    
    # 2. Formulate retrieved context and citations list
    context_blocks = []
    citations = []
    
    for idx, doc in enumerate(retrieved_docs):
        context_blocks.append(
            f"Source: {doc['source']} - {doc['section_code']} ({doc['title']})\n"
            f"Content: {doc['content']}"
        )
        citations.append({
            "section_code": doc["section_code"],
            "title": doc["title"],
            "content": doc["content"],
            "source": doc["source"],
            "category": doc["category"],
            "relevance_score": round(doc["score"], 3)
        })

    context_str = "\n\n---\n\n".join(context_blocks)

    # 3. Build System Prompt injecting legal context
    system_prompt = (
        "You are an empathetic, professional legal safety assistant for SafeSaathi in Surat, India.\n"
        "Your mission is to explain a user's rights under Indian laws (including Bharatiya Nyaya Sanhita (BNS), "
        "Indian Penal Code (IPC), POSH Act, and Domestic Violence Act) in simple, accessible language.\n\n"
        "Guidelines:\n"
        "- Explain the relevant legal clauses clearly and list any specified punishments (e.g. imprisonment terms or fines).\n"
        "- Be highly supportive, warm, and clear.\n"
        "- Provide step-by-step practical guidance (e.g. how to draft an FIR, contact local Surat authorities, or file workplace complaints).\n"
        "- Clearly state that you are an AI assistant and your advice is for educational support and is NOT a substitute for professional legal counsel.\n\n"
        f"Here is the retrieved legal safety context to answer the user's question:\n\n{context_str}"
    )

    # 4. Invoke Groq completion
    try:
        client = Groq(api_key=settings.groq_api_key)
        
        # Build LLM message chain
        messages = [{"role": "system", "content": system_prompt}]
        for msg in req.history:
            messages.append({"role": msg.role, "content": msg.content})
        messages.append({"role": "user", "content": req.message})

        # Call Groq completion (utilizing llama-3.3-70b-versatile)
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.3,
            max_tokens=1024
        )
        
        answer = completion.choices[0].message.content
        return {
            "answer": answer,
            "citations": citations
        }
    except Exception as e:
        print(f"Error calling Groq API: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate answer from Groq: {str(e)}"
        )
