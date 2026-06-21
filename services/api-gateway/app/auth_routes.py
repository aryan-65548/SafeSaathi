from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.rate_limit import rate_limiter
from app.config import settings
from app.models import User
from app.auth import (
    hash_password, verify_password, create_access_token,
    create_refresh_token, rotate_refresh_token, decode_token,
    MAX_FAILED_ATTEMPTS, LOCKOUT_MINUTES,
)

router = APIRouter(prefix="/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class SignupRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


@router.post("/signup", status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limiter("signup", limit=5, window_seconds=60))])
def signup(req: SignupRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(400, "Email already registered")
    if len(req.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")

    user = User(email=req.email, hashed_password=hash_password(req.password), role="user")
    db.add(user)
    db.commit()
    return {"message": "Account created"}


@router.post("/login", response_model=TokenResponse,
             dependencies=[Depends(rate_limiter("login", limit=10, window_seconds=60))])
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email).first()

    if user and user.locked_until and user.locked_until > datetime.utcnow():
        raise HTTPException(403, "Account temporarily locked due to repeated failed logins")

    if not user or not verify_password(req.password, user.hashed_password):
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
                user.locked_until = datetime.utcnow() + timedelta(minutes=LOCKOUT_MINUTES)
            db.commit()
        raise HTTPException(401, "Invalid email or password")

    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()

    access_token = create_access_token(user)
    refresh_token = create_refresh_token(db, user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)

@router.post("/refresh", response_model=TokenResponse,
             dependencies=[Depends(rate_limiter("refresh", limit=20, window_seconds=60))])
def refresh(req: RefreshRequest, db: Session = Depends(get_db)):
    user, new_refresh_token = rotate_refresh_token(db, req.refresh_token)
    if not user:
        raise HTTPException(401, "Invalid or expired refresh token")
    access_token = create_access_token(user)
    return TokenResponse(access_token=access_token, refresh_token=new_refresh_token)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    if not token:
        raise HTTPException(401, "Not authenticated")
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise HTTPException(401, "Invalid token type")
        user = db.get(User, int(payload["sub"]))
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    if not user:
        raise HTTPException(401, "User not found")
    return user


def require_role(*allowed_roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(403, "Insufficient permissions")
        return user
    return checker