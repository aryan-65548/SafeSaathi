from datetime import datetime, timedelta
import hashlib
import hmac
import secrets
import smtplib
from email.mime.text import MIMEText

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker, Session
from app.rate_limit import rate_limiter, _redis_client
from app.config import settings
from app.models import User, RefreshToken
from app.auth import (
    hash_password, verify_password, create_access_token,
    create_refresh_token, rotate_refresh_token, decode_token,
    MAX_FAILED_ATTEMPTS, LOCKOUT_MINUTES,
)

router = APIRouter(prefix="/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)

OTP_TTL_SECONDS = 10 * 60
MAX_OTP_ATTEMPTS = 5
MAX_OTPS_PER_HOUR = 5  # per email, so asking for new codes doesn't give unlimited guesses

# Auto-apply database migration to add 'name' / 'angel' columns
try:
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS name VARCHAR(255)"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS angel_name VARCHAR(255)"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS angel_phone VARCHAR(255)"))
        conn.commit()
    print("Database migrations applied successfully for User Name and Angel details.")
except Exception as e:
    print(f"Error executing auth database migration: {e}")

def send_otp_email(email: str, otp_code: str):
    smtp_host = settings.smtp_host
    smtp_port = settings.smtp_port
    smtp_user = settings.smtp_user
    smtp_password = settings.smtp_password
    
    subject = "SafeSaathi - Password Reset OTP"
    body = (
        f"Hello,\n\n"
        f"Your verification OTP code to reset your SafeSaathi password is: {otp_code}\n\n"
        f"This code will expire in 10 minutes.\n\n"
        f"If you did not request this change, you can safely ignore this email.\n"
    )
    
    if not (smtp_user and smtp_password):
        if settings.env == "development":
            print(f"No email account is set up. Password reset code (development only): {otp_code}")
        else:
            print("Password reset email not sent: SMTP_USER and SMTP_PASSWORD are not set")
        return

    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = smtp_user
        msg["To"] = email

        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, [email], msg.as_string())
    except Exception as e:
        # Only the error type: the full message can contain the recipient's address
        print(f"Password reset email failed: {type(e).__name__}")


def _otp_key(email: str) -> str:
    return f"password-reset:{email.lower()}"


def _hash_otp(email: str, otp_code: str) -> str:
    # Keyed, because a plain hash of a 6-digit code can be reversed instantly
    message = f"{email.lower()}:{otp_code}".encode()
    return hmac.new(settings.jwt_secret.encode(), message, hashlib.sha256).hexdigest()


def create_otp(email: str):
    """Returns a new code, replacing any earlier one, or None if this email has asked too often."""
    key = _otp_key(email)
    with _redis_client.pipeline() as pipe:
        pipe.set(f"{key}:count", 0, ex=3600, nx=True)
        pipe.incr(f"{key}:count")
        requests = pipe.execute()[1]
    if requests > MAX_OTPS_PER_HOUR:
        return None

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    with _redis_client.pipeline() as pipe:
        pipe.set(key, _hash_otp(email, otp_code), ex=OTP_TTL_SECONDS)
        pipe.set(f"{key}:attempts", 0, ex=OTP_TTL_SECONDS)
        pipe.execute()
    return otp_code


def use_otp(email: str, otp_code: str) -> bool:
    """True once for the right code. The code stops working after MAX_OTP_ATTEMPTS tries."""
    key = _otp_key(email)
    stored = _redis_client.get(key)
    if not stored:
        return False
    # Counted before comparing, so parallel guesses can't slip past the limit
    if _redis_client.incr(f"{key}:attempts") > MAX_OTP_ATTEMPTS:
        _redis_client.delete(key)
        return False
    if not hmac.compare_digest(stored, _hash_otp(email, otp_code)):
        return False
    return _redis_client.delete(key) == 1


def find_user(db: Session, email: str):
    """Ignores case. If older accounts differ only by case, the exact match wins."""
    return (
        db.query(User)
        .filter(func.lower(User.email) == email.lower())
        .order_by(User.email != email, User.id)
        .first()
    )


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
    if find_user(db, req.email):
        raise HTTPException(400, "Email already registered")
    if len(req.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")

    user = User(email=req.email.lower(), hashed_password=hash_password(req.password), role="user")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # the same email signed up at the same moment
        db.rollback()
        raise HTTPException(400, "Email already registered")
    return {"message": "Account created"}


@router.post("/login", response_model=TokenResponse,
             dependencies=[Depends(rate_limiter("login", limit=10, window_seconds=60))])
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = find_user(db, req.email)

    if user and user.locked_until:
        if user.locked_until > datetime.utcnow():
            raise HTTPException(403, "Account temporarily locked due to repeated failed logins")
        # The lock has ended, so start counting again
        user.failed_login_attempts = 0
        user.locked_until = None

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

# New Profile Update and Reset Password Classes
class ProfileUpdateRequest(BaseModel):
    name: str
    angel_name: str = None
    angel_phone: str = None

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str
    new_password: str

@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name or "",
        "angel_name": current_user.angel_name or "",
        "angel_phone": current_user.angel_phone or "",
        "role": current_user.role,
    }

@router.put("/profile")
def update_profile(req: ProfileUpdateRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not req.name.strip():
        raise HTTPException(400, "Display name cannot be empty")
    current_user.name = req.name.strip()
    if req.angel_name is not None:
        current_user.angel_name = req.angel_name.strip()
    if req.angel_phone is not None:
        current_user.angel_phone = req.angel_phone.strip()
    db.commit()
    access_token = create_access_token(current_user)
    return {"message": "Profile updated successfully", "access_token": access_token}

@router.post("/forgot-password", dependencies=[Depends(rate_limiter("forgot-password", limit=3, window_seconds=60))])
def forgot_password(req: ForgotPasswordRequest, background: BackgroundTasks, db: Session = Depends(get_db)):
    # The answer is always the same, so it doesn't reveal who has an account
    user = find_user(db, req.email)
    if user:
        otp_code = create_otp(user.email)
        if otp_code:
            # Sent after responding: waiting for the email would give the account away by timing
            background.add_task(send_otp_email, user.email, otp_code)
    return {"message": "If this email is registered, we have sent a verification OTP."}

@router.post("/reset-password", dependencies=[Depends(rate_limiter("reset-password", limit=5, window_seconds=60))])
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    if len(req.new_password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")

    user = find_user(db, req.email)
    if not user or not use_otp(user.email, req.otp.strip()):
        raise HTTPException(400, "Invalid or expired verification code. After several wrong tries, please request a new one.")

    user.hashed_password = hash_password(req.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    # Sign out every device, in case someone else was logged in
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"revoked": 1})
    db.commit()
    return {"message": "Password updated successfully"}
