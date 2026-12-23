from contextlib import asynccontextmanager
from typing import Annotated, List, Literal

from app import answers, triage
from app.config import settings
from app.rate_limit import limit_ai_use
from app.retrieval import LawSearch
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, StringConstraints


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.search = LawSearch()
    yield


app = FastAPI(title="SafeSaathi Legal AI Assistant Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]  # never "system": that would let a caller rewrite the rules
    content: Annotated[str, StringConstraints(max_length=5000)]


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    history: Annotated[List[ChatMessage], Field(max_length=100)] = []  # oldest first


HISTORY_USED = 10  # messages sent to the model


@app.get("/legal/health")
def health_check():
    return {"status": "ok", "service": "legal-ai-service"}


@app.post("/legal/chat", dependencies=[Depends(limit_ai_use)])
def legal_chat(req: ChatRequest):
    urgent = triage.urgency(req.message)
    small_talk = triage.GREETING.fullmatch(req.message) or triage.THANKS.fullmatch(req.message)
    laws = []
    if not small_talk and urgent != "self_harm":
        previous = next((m.content for m in reversed(req.history) if m.role == "user"), "")
        laws = app.state.search.search(req.message, previous)

    source = "offline"
    if urgent:
        answer = triage.ANSWERS[urgent][triage.language(req.message)]
    elif small_talk:
        answer = answers.THANKS if triage.THANKS.fullmatch(req.message) else answers.GREETING
    else:
        history = [m.model_dump() for m in req.history[-HISTORY_USED:]]
        answer = answers.ai_answer(req.message, history, laws)
        if answer:
            source = "ai"
        else:
            answer = answers.offline_answer(laws)

    return {
        "answer": answer,
        "source": source,  # "ai", or "offline" for a fixed answer
        "urgent": urgent,
        "helplines": triage.helplines(urgent, laws),
        "citations": [
            {
                "section_code": law["section_code"],
                "formerly": law.get("formerly"),
                "title": law["title"],
                "summary": law["summary"],
                "content": law["content"],
                "source": law["source"],
                "category": law["category"],
                "relevance_score": round(law["score"], 3),
            }
            for law in laws
        ],
    }
