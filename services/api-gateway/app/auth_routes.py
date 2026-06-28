from datetime import datetime, timedelta
import random
import smtplib
from email.mime.text import MIMEText

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from app.rate_limit import rate_limiter
from app.config import settings
from app.models import User, PasswordResetOTP
from app.auth import (
    hash_password, verify_password, create_access_token,
    create_refresh_token, rotate_refresh_token, decode_token,
    MAX_FAILED_ATTEMPTS, LOCKOUT_MINUTES,
)

router = APIRouter(prefix="/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)

# Auto-apply database migration to add 'name' / 'angel' columns and create 'password_reset_otps' table
try:
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS name VARCHAR(255)"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS angel_name VARCHAR(255)"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS angel_phone VARCHAR(255)"))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS password_reset_otps (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                otp_code VARCHAR(10) NOT NULL,
                created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT NOW(),
                expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
            )
        """))
        conn.commit()
    print("Database migrations applied successfully for User Name, Angel details, and OTP Reset tables.")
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
    
    if smtp_user and smtp_password:
        try:
            msg = MIMEText(body)
            msg["Subject"] = subject
            msg["From"] = smtp_user
            msg["To"] = email
            
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.sendmail(smtp_user, [email], msg.as_string())
            print(f"Successfully sent OTP email to {email}")
            return True
        except Exception as e:
            print(f"SMTP error sending OTP to {email}: {e}")
    
    # Fallback / Debug print in terminal
    print("\n" + "="*50)
    print(f"SAFESAATHI PASSWORD RESET OTP")
    print(f"Recipient Email: {email}")
    print(f"OTP verification code: {otp_code}")
    print("="*50 + "\n")
    return False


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
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        return {"message": "If this email is registered, we have sent a verification OTP."}
    
    otp_code = f"{random.randint(100000, 999999)}"
    expires_at = datetime.utcnow() + timedelta(minutes=10)
    
    db.query(PasswordResetOTP).filter(PasswordResetOTP.email == req.email).delete()
    
    otp_entry = PasswordResetOTP(email=req.email, otp_code=otp_code, expires_at=expires_at)
    db.add(otp_entry)
    db.commit()
    
    send_otp_email(req.email, otp_code)
    return {"message": "If this email is registered, we have sent a verification OTP."}

@router.post("/reset-password", dependencies=[Depends(rate_limiter("reset-password", limit=5, window_seconds=60))])
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    if len(req.new_password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
        
    otp_record = db.query(PasswordResetOTP).filter(
        PasswordResetOTP.email == req.email,
        PasswordResetOTP.otp_code == req.otp
    ).first()
    
    if not otp_record:
        raise HTTPException(400, "Invalid verification code or email")
        
    if otp_record.expires_at < datetime.utcnow():
        db.delete(otp_record)
        db.commit()
        raise HTTPException(400, "Verification code has expired. Please request a new one.")
        
    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        raise HTTPException(400, "User not found")
        
    user.hashed_password = hash_password(req.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    
    db.delete(otp_record)
    db.commit()
    return {"message": "Password updated successfully"}