import hashlib
import hmac
import time

from app.config import settings

NEW_ACCOUNT_SECONDS = 3 * 24 * 3600


def is_established(user: dict) -> bool:
    """False for accounts under 3 days old, which are cheap to create in bulk."""
    created = user.get("account_created")
    return created is None or time.time() - created >= NEW_ACCOUNT_SECONDS


def reporter_fields(user: dict) -> dict:
    """
    What the risk worker needs to notice repeat reports, without the user's ID.
    The worker erases `reporter` after 30 days. The routing engine and the
    reporting service must compute it the same way.
    """
    key = hmac.new(settings.jwt_secret.encode(), f"reporter:{user['user_id']}".encode(), hashlib.sha256)
    return {"reporter": key.hexdigest(), "established": "1" if is_established(user) else "0"}
