import hashlib
import secrets
from datetime import datetime, timedelta

from jose import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.models import User, RefreshToken

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)


def create_access_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.name or "",
        "angel_name": user.angel_name or "",
        "angel_phone": user.angel_phone or "",
        "role": user.role,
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


def rotate_refresh_token(db: Session, raw_token: str):
    """
    Reuse of an already-rotated (revoked) refresh token is treated as a theft
    signal: every refresh token for that user is revoked immediately.
    Otherwise: revoke the presented token, issue a fresh one (rotation).
    """
    token_hash = _hash_refresh_token(raw_token)
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if not record:
        return None, None

    if record.revoked:
        db.query(RefreshToken).filter(RefreshToken.user_id == record.user_id).update({"revoked": 1})
        db.commit()
        return None, None

    if record.expires_at < datetime.utcnow():
        return None, None

    record.revoked = 1
    db.commit()

    user = db.get(User, record.user_id)
    new_token = create_refresh_token(db, user)
    return user, new_token