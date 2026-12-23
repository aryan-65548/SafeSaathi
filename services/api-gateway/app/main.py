from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.auth_routes import engine, router as auth_router
from app.security_middleware import BodySizeLimitMiddleware

app = FastAPI(title="SafeSaathi API Gateway")

app.add_middleware(BodySizeLimitMiddleware)
# Added last so it wraps everything: without its headers, the browser hides
# even the error messages sent by the middleware above
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(auth_router)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "api-gateway"}


@app.get("/healthz/db")
def healthz_db():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "dependency": "postgres"}
