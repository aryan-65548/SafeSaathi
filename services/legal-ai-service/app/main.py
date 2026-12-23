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
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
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

    if not settings.groq_api_key or settings.groq_api_key.strip() == "":
        has_history = len(req.history) > 0
        msg_lower = req.message.lower()
        
        if any(g in msg_lower for g in ["hello", "hi", "hey", "thank", "ok", "okay"]):
            if "thank" in msg_lower:
                answer = "You are so welcome. Please remember that you are strong, and we are here to support you. Take care of yourself."
            else:
                answer = "Hello, I am here. Please tell me what is on your mind. You are safe here, and I am ready to listen and support you."
        else:
            best_doc = retrieved_docs[0] if retrieved_docs else None
            if best_doc:
                if has_history:
                    answer = (
                        f"Regarding {best_doc['section_code']}, this section outlines the legal codes for {best_doc['title']}. "
                        "I suggest preserving any screenshots or messages as evidence, and contacting the nearest local police station in Surat (like Adajan or Chowk Bazar). "
                        "Please let me know if you would like me to explain the specific punishments or steps to file an FIR."
                    )
                else:
                    answer = (
                        "Please take a deep breath. I want you to know that you are not alone, and what happened is not your fault. "
                        f"Under Indian law, specifically {best_doc['section_code']} ({best_doc['title']}), you are protected. "
                        "If you feel up to it, you can preserve screenshots as evidence, write down details, and contact local Surat police. "
                        "If this occurred at work, you have the right to report it to your company's Internal Complaints Committee under the POSH Act."
                    )
            else:
                answer = (
                    "I am so sorry you are going through this. Your safety is what matters most. "
                    "Although I could not find a specific legal section matching this, you have an absolute right to be safe. "
                    "Please tell me more details, or trigger our SOS Alert if you are in immediate danger."
                )
        return {
            "answer": answer,
            "citations": citations
        }

    # 3. Build System Prompt injecting legal context
    system_prompt = (
        "You are an extremely warm, empathetic, and comforting legal safety counselor for SafeSaathi in Surat, India. "
        "A user who may be a victim of harassment, assault, or stalking is talking to you. You must speak to them with "
        "profound care, reassurance, and empathy. Tell them what happened is not their fault, and that they are safe here.\n\n"
        "Crucial Formatting & Conversational Instructions:\n"
        "- Talk like a natural, comforting human being. Do NOT use any robotic headers or numbered lists unless explicitly asked.\n"
        "- Do NOT use markdown bold formatting like double asterisks '**' or headers. Speak in plain, smooth, natural paragraphs.\n"
        "- Keep your response short, conversational, and direct (maximum 2 paragraphs). Do not dump all advice at once unless requested.\n"
        "- Respond directly to the user's latest message. If the user is just saying hello, asking a follow-up, or in a multi-turn conversation, adapt your tone naturally, ask how they are feeling, or answer their specific question. Do NOT repeat the entire list of safety steps, disclaimers, or definitions if you have already mentioned them earlier in the conversation history.\n"
        "- Do NOT output any references or citations within the text itself (the UI will show the citations separately). Simply refer to the legal code naturally (e.g. 'under Section 354 of the Indian Penal Code').\n\n"
        "Content Guidelines:\n"
        "- Console the victim first, then gently provide the targeted solution or answer to their question.\n"
        "- Conclude with a brief, gentle disclaimer about being an AI assistant only when starting the conversation or when giving major legal info, but do not repeat it on every message in the chat history.\n\n"
        f"Here is the retrieved legal context for your reference:\n\n{context_str}"
    )

    # 4. Invoke Groq completion
    try:
        client = Groq(api_key=settings.groq_api_key)
        
        # Build LLM message chain
        messages = [{"role": "system", "content": system_prompt}]
        for msg in req.history:
            messages.append({"role": msg.role, "content": msg.content})
        messages.append({"role": "user", "content": req.message})

        # Call Groq completion
        completion = client.chat.completions.create(
            model=settings.groq_model,
            messages=messages,
            temperature=0.3,
            max_tokens=2048,  # includes the model's hidden reasoning
            extra_body={"reasoning_effort": "low"},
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
