import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.models import User, RefreshToken

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
ROTATION_GRACE = timedelta(seconds=10)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)


def create_access_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.name or "",
        "role": user.role,
        "created": int(user.created_at.replace(tzinfo=timezone.utc).timestamp()),  # used to weigh reports
        "exp": datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


def _hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def create_refresh_token(db: Session, user: User) -> str:
    raw_token = secrets.token_urlsafe(64)
    token_hash = _hash_refresh_token(raw_token)
    expires_at = datetime.utcnow() + timedelta(days=settings.refresh_token_expire_days)

    db.add(RefreshToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at))
    db.commit()
    return raw_token


def revoke_all_sessions(db: Session, user_id: int) -> None:
    # Clearing rotated_at also ends the grace period below
    db.query(RefreshToken).filter(RefreshToken.user_id == user_id).update({"revoked": 1, "rotated_at": None})


def rotate_refresh_token(db: Session, raw_token: str):
    """
    Swaps a refresh token for a new one. Reusing an already swapped token is
    treated as theft and revokes every session of that user, except within
    ROTATION_GRACE: two open tabs often refresh with the same token at once.
    """
    token_hash = _hash_refresh_token(raw_token)
    user_id = db.query(RefreshToken.user_id).filter(RefreshToken.token_hash == token_hash).scalar()
    if user_id is None:
        return None, None

    # Locked so a password reset can't revoke everything while a new token is being made
    user = db.query(User).filter(User.id == user_id).with_for_update().first()
    if not user:
        return None, None
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    now = datetime.utcnow()

    if record.revoked:
        if not record.rotated_at or now - record.rotated_at > ROTATION_GRACE:
            revoke_all_sessions(db, user.id)
            db.commit()
            return None, None
    elif record.expires_at < now:
        return None, None
    else:
        record.revoked = 1
        record.rotated_at = now

    return user, create_refresh_token(db, user)
