from fastapi import FastAPI
from app.config import settings
import redis
from sqlalchemy import create_engine, text

app = FastAPI(title="SafeSaathi Routing Engine")

@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "routing-engine"}

@app.get("/healthz/db")
def healthz_db():
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "dependency": "postgres"}

@app.get("/healthz/redis")
def healthz_redis():
    r = redis.from_url(settings.redis_url)
    r.ping()
    return {"status": "ok", "dependency": "redis"}