from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app.config import settings
from app.token_verify import get_current_user
from app.classifier import HarassmentClassifier

app = FastAPI(title="SafeSaathi Harassment Detection Service")

# CORS middleware config
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

classifier = HarassmentClassifier()

class AnalyzeRequest(BaseModel):
    text: str

@app.get("/harassment/health")
def health_check():
    return {"status": "ok", "service": "harassment-detection"}

@app.post("/harassment/analyze")
def analyze_harassment(req: AnalyzeRequest, current_user: dict = Depends(get_current_user)):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text parameter cannot be empty.")
    
    try:
        results = classifier.analyze_text(req.text)
        return results
    except Exception as e:
        print(f"Error executing text classification: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred during analysis: {str(e)}"
        )
