from __future__ import annotations

from datetime import datetime, timezone

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password, verify_password
from app.auth.telegram import TelegramAuthError, validate_init_data
from app.auth.tokens import create_access_token
from app.config import get_settings
from app.database import get_db
from app.email import EmailDeliveryError, send_verification_email
from app.models import AccountStatus, RegistrationDraft, User
from app.schemas import (
    AuthRequest, AuthResponse, EmailPasswordRequest, WebRegistrationRequest, WebVerificationRequest,
)
from app.services.registration import (
    DuplicateEmailError, RegistrationError, create_or_replace_draft,
    finalize_registration, verify_registration_code,
)
from app.services.audit import write_audit

router = APIRouter()


def _normalized_email(value: str) -> str:
    try:
        return validate_email(value.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as error:
        raise HTTPException(status_code=422, detail="Geçerli bir e-posta adresi girin.") from error


def _issue_session(user: User, request: Request, db: Session, action: str) -> AuthResponse:
    if not get_settings().jwt_secret or get_settings().jwt_secret == "CHANGE_THIS_TO_A_LONG_RANDOM_VALUE":
        raise HTTPException(status_code=503, detail="JWT_SECRET ayarı tamamlanmamış. Yönetici .env dosyasını yapılandırmalı.")
    if user.status != AccountStatus.ACTIVE:
        raise HTTPException(status_code=403, detail="Hesabınızın erişimi kısıtlanmıştır.")
    user.last_login_at = datetime.now(timezone.utc)
    token = create_access_token(
        db, user,
        device_label=request.headers.get("user-agent", "")[:200],
        ip_address=request.client.host if request.client else None,
    )
    write_audit(db, action, actor_id=user.id, target_user_id=user.id, detail="Oturum açıldı.")
    db.commit()
    db.refresh(user)
    return AuthResponse(access_token=token, user=user)


@router.post("/login", response_model=AuthResponse)
def email_login(payload: EmailPasswordRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    email = _normalized_email(payload.email)
    user = db.query(User).filter(func.lower(User.email) == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="E-posta veya parola hatalı.")
    return _issue_session(user, request, db, "auth.email_login")


@router.post("/register")
async def web_register(payload: WebRegistrationRequest, db: Session = Depends(get_db)) -> dict:
    email = _normalized_email(payload.email)
    if len(payload.password) < 12:
        raise HTTPException(status_code=422, detail="Parola en az 12 karakter olmalıdır.")
    if len(payload.full_name.strip()) < 3:
        raise HTTPException(status_code=422, detail="Ad soyad en az 3 karakter olmalıdır.")
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=409, detail="Bu e-posta adresi zaten kayıtlı.")
    if not get_settings().smtp_configured:
        raise HTTPException(status_code=503, detail="Kayıt için SMTP e-posta ayarları yapılmamış. Yönetici .env ayarlarını tamamlamalı.")

    lowest_user = db.query(func.min(User.telegram_id)).filter(User.telegram_id < 0).scalar()
    lowest_draft = db.query(func.min(RegistrationDraft.telegram_id)).filter(RegistrationDraft.telegram_id < 0).scalar()
    telegram_id = min([candidate for candidate in (lowest_user, lowest_draft) if candidate is not None] or [0]) - 1
    try:
        draft, code = create_or_replace_draft(
            db, telegram_id=telegram_id, telegram_username=None,
            telegram_display_name=payload.full_name.strip(), full_name=payload.full_name.strip(),
            game_identifier=payload.game_identifier.strip(), age=payload.age, email=email,
            password_hash=hash_password(payload.password),
        )
        await send_verification_email(draft.email, code)
    except DuplicateEmailError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except RegistrationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except EmailDeliveryError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"ok": True, "email": email, "message": "Doğrulama kodu e-posta adresinize gönderildi."}


@router.post("/verify-registration", response_model=AuthResponse)
def verify_web_registration(
    payload: WebVerificationRequest, request: Request, db: Session = Depends(get_db),
) -> AuthResponse:
    email = _normalized_email(payload.email)
    draft = db.query(RegistrationDraft).filter(func.lower(RegistrationDraft.email) == email).first()
    if not draft or not draft.password_hash:
        raise HTTPException(status_code=404, detail="Doğrulanacak web kaydı bulunamadı.")
    try:
        approved = verify_registration_code(db, draft.telegram_id, payload.code)
        user = finalize_registration(db, approved)
    except RegistrationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return _issue_session(user, request, db, "auth.email_registration")


@router.post("/telegram", response_model=AuthResponse)
def telegram_login(payload: AuthRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    settings = get_settings()
    try:
        identity = validate_init_data(payload.init_data, settings.bot_token, settings.telegram_auth_max_age_seconds)
    except TelegramAuthError as error:
        raise HTTPException(status_code=401, detail=str(error))
    user = db.query(User).filter_by(telegram_id=identity.telegram_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Kayıtlı hesap bulunamadı. Lütfen bot üzerinden kayıt olun.")
    user.telegram_username = identity.username
    user.telegram_display_name = identity.display_name
    user.telegram_photo_url = identity.photo_url
    user.last_login_at = datetime.now(timezone.utc)
    return _issue_session(user, request, db, "auth.telegram_login")
