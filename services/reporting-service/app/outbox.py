"""
Messages for the risk worker are saved in the same transaction as the change
they describe, then sent to Redis. If Redis is down they wait here, so a report
can't be saved and then silently missing from the map.
"""
import threading

import redis
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models import OutboxEvent

STREAM = "incident_reports"  # read by the routing engine's worker
RETRY_SECONDS = 10
LOCK_ID = 7203455  # any fixed number; identifies the lock below

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
r_client = redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)


def publish_pending() -> int:
    """
    Sends waiting messages, oldest first, and returns how many were sent. One
    may be sent twice after a crash; the worker ignores a repeated source_id.
    """
    sent = 0
    with SessionLocal() as db:
        # One sender at a time keeps them in order
        if not db.execute(text("SELECT pg_try_advisory_xact_lock(:id)"), {"id": LOCK_ID}).scalar():
            return 0
        for event in db.query(OutboxEvent).order_by(OutboxEvent.id).limit(500).all():
            try:
                r_client.xadd(STREAM, event.payload)
            except redis.RedisError as e:
                print(f"Redis unavailable, will retry: {type(e).__name__}")
                break
            db.delete(event)
            sent += 1
        db.commit()
    return sent


def retry_until(stopped: threading.Event):
    while not stopped.wait(RETRY_SECONDS):
        try:
            publish_pending()
        except Exception as e:  # keep retrying whatever went wrong
            print(f"Could not publish waiting messages: {type(e).__name__}")
