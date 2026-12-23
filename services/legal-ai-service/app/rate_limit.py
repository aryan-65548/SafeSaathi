import redis
from app.config import settings
from app.token_verify import get_current_user
from fastapi import Depends, HTTPException

LIMIT = 30
WINDOW_SECONDS = 600

r_client = redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)


def limit_ai_use(user: dict = Depends(get_current_user)) -> dict:
    """
    30 messages per 10 minutes for each person, shared by the legal assistant
    and harassment detection. Skipped if Redis is down.
    """
    key = f"ai-limit:{user['user_id']}"
    try:
        with r_client.pipeline() as pipe:
            pipe.set(key, 0, ex=WINDOW_SECONDS, nx=True)
            pipe.incr(key)
            count = pipe.execute()[1]
    except redis.RedisError:
        return user
    if count > LIMIT:
        raise HTTPException(429, "You've sent a lot of messages. Please wait a few minutes. In danger, call 112.")
    return user
