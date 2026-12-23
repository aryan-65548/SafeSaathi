import time
import redis
from fastapi import Request, HTTPException
from app.config import settings

_redis_client = redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)


def rate_limiter(identifier_prefix: str, limit: int, window_seconds: int):
    """
    Fixed-window Redis rate limiter, returned as a FastAPI dependency.
    Counts requests per client IP within the current window; rejects with
    429 once the limit is exceeded.

    Complements per-account lockout (Day 10) — lockout protects one
    account from repeated guesses against IT specifically. This protects
    the endpoint itself from being hammered across many different
    accounts/IPs at once (e.g. credential-stuffing sprays, signup spam).

    If Redis is down, requests are let through: people must still be able to
    log in, and the lockout above lives in Postgres.
    """
    def dependency(request: Request):
        client_ip = request.client.host if request.client else "unknown"
        window = int(time.time() // window_seconds)
        key = f"ratelimit:{identifier_prefix}:{client_ip}:{window}"

        try:
            count = _redis_client.incr(key)
            if count == 1:
                _redis_client.expire(key, window_seconds)
        except redis.RedisError as e:
            print(f"Rate limiting skipped, Redis unavailable: {type(e).__name__}")
            return

        if count > limit:
            raise HTTPException(429, "Too many requests — please try again shortly")

    return dependency
