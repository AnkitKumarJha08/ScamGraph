from datetime import datetime, timedelta
import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)
from app.database.session import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas import (
    RegisterIn,
    RegisterOtpOut,
    VerifyOtpIn,
    ResendOtpIn,
    LoginIn,
    TokenOut,
    UserOut,
)
from app.services.email_service import send_otp_email
from app.services.sms_service import send_otp_sms


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

OTP_EXPIRY_MINUTES = 10


def _generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _dispatch_otp(email: str, phone_number: str, otp: str) -> None:
    email_sent = False
    sms_sent = False

    try:
        email_sent = send_otp_email(email, otp)
    except Exception as exc:
        print(f"[OTP EMAIL ERROR] {email}: {exc}")

    try:
        sms_sent = send_otp_sms(phone_number, otp)
    except Exception as exc:
        print(f"[OTP SMS ERROR] {phone_number}: {exc}")

    if not email_sent and not sms_sent:
        print(f"\n[FALLBACK DEV OTP] Email: {email} | Phone: {phone_number} | Code: {otp}\n")


@router.post("/register", response_model=RegisterOtpOut, status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    phone_number = payload.phone_number.strip()

    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user and existing_user.is_verified:
        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    existing_phone = db.query(User).filter(
        User.phone_number == phone_number
    ).first()
    if existing_phone and (not existing_user or existing_phone.id != existing_user.id):
        raise HTTPException(
            status_code=409,
            detail="Phone number already registered",
        )

    otp = _generate_otp()
    expires_at = datetime.utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)
    role = "admin" if email == settings.admin_email.lower() else "user"

    if existing_user:
        # Unverified account retrying registration: update details & resend OTP
        existing_user.name = payload.name.strip()
        existing_user.phone_number = phone_number
        existing_user.password_hash = hash_password(payload.password)
        existing_user.otp_hash = hash_password(otp)
        existing_user.otp_expires_at = expires_at
        user = existing_user
    else:
        user = User(
            name=payload.name.strip(),
            email=email,
            phone_number=phone_number,
            password_hash=hash_password(payload.password),
            role=role,
            is_verified=False,
            otp_hash=hash_password(otp),
            otp_expires_at=expires_at,
        )
        db.add(user)

    db.commit()
    db.refresh(user)

    _dispatch_otp(email, phone_number, otp)

    return {
        "message": "OTP sent to your email and mobile number. Please verify to complete registration.",
        "email": email,
    }


@router.post("/verify-otp", response_model=TokenOut)
def verify_otp(payload: VerifyOtpIn, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user:
        raise HTTPException(status_code=404, detail="Account not found")

    if user.is_verified:
        raise HTTPException(status_code=400, detail="Account is already verified")

    if not user.otp_hash or not user.otp_expires_at:
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new one.")

    if datetime.utcnow() > user.otp_expires_at:
        raise HTTPException(status_code=400, detail="OTP has expired. Please resend a new code.")

    if not verify_password(payload.otp.strip(), user.otp_hash):
        raise HTTPException(status_code=400, detail="Invalid OTP code")

    user.is_verified = True
    user.otp_hash = None
    user.otp_expires_at = None
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_access_token(user.email),
        "user": user,
    }


@router.post("/resend-otp", response_model=RegisterOtpOut)
def resend_otp(payload: ResendOtpIn, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user:
        raise HTTPException(status_code=404, detail="Account not found")

    if user.is_verified:
        raise HTTPException(status_code=400, detail="Account is already verified")

    otp = _generate_otp()
    user.otp_hash = hash_password(otp)
    user.otp_expires_at = datetime.utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)
    db.commit()

    _dispatch_otp(email, user.phone_number, otp)

    return {
        "message": "A new OTP has been sent to your email and mobile number.",
        "email": email,
    }


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
        )

    if not user.is_verified and user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Account not verified. Please verify your OTP before logging in.",
        )

    return {
        "access_token": create_access_token(user.email),
        "user": user,
    }


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return user