from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, text

from app.config import settings
from app.auth_routes import router as auth_router
from app.security_middleware import BodySizeLimitMiddleware

app = FastAPI(title="SafeSaathi API Gateway")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(BodySizeLimitMiddleware)

app.include_router(auth_router)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "api-gateway"}


@app.get("/healthz/db")
def healthz_db():
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "dependency": "postgres"}
