from __future__ import annotations

from datetime import datetime, timedelta, timezone
from secrets import randbelow

from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import RegistrationDraft, Role, User
from app.services.audit import write_audit

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class RegistrationError(ValueError):
    pass


class DuplicateEmailError(RegistrationError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_code() -> str:
    return f"{randbelow(1_000_000):06d}"


def create_or_replace_draft(
    db: Session,
    *,
    telegram_id: int,
    telegram_username: str | None,
    telegram_display_name: str,
    full_name: str,
    game_identifier: str,
    age: int,
    email: str,
    password_hash: str | None = None,
) -> tuple[RegistrationDraft, str]:
    settings = get_settings()
    email = email.strip().lower()
    if not 13 <= age <= 120:
        raise RegistrationError("Yaş bilgisi 13 ile 120 arasında olmalıdır.")
    if db.query(User).filter(User.email == email).first():
        raise DuplicateEmailError("Bu e-posta adresi başka bir hesaba bağlı.")
    if settings.founder_telegram_id == telegram_id and email != settings.founder_email.lower():
        raise RegistrationError("Kurucu hesabı yalnızca tanımlı kurucu e-postasıyla oluşturulabilir.")
    other_draft = db.query(RegistrationDraft).filter(
        RegistrationDraft.email == email, RegistrationDraft.telegram_id != telegram_id
    ).first()
    if other_draft:
        raise DuplicateEmailError("Bu e-posta adresi için zaten bekleyen bir kayıt var.")

    now = _now()
    code = _new_code()
    draft = db.query(RegistrationDraft).filter_by(telegram_id=telegram_id).first()
    values = dict(
        telegram_username=telegram_username,
        telegram_display_name=telegram_display_name,
        full_name=full_name.strip(), game_identifier=game_identifier.strip(), age=age,
        email=email, code_hash=pwd_context.hash(code),
        password_hash=password_hash,
        code_expires_at=now + timedelta(minutes=settings.verification_ttl_minutes),
        attempts=0, locked_until=None,
        resend_available_at=now + timedelta(seconds=settings.verification_resend_seconds),
    )
    if draft:
        for field, value in values.items():
            setattr(draft, field, value)
    else:
        draft = RegistrationDraft(telegram_id=telegram_id, **values)
        db.add(draft)
    write_audit(db, "registration.verification_requested", detail="E-posta doğrulama kodu oluşturuldu.", meta={"email": email})
    db.commit()
    db.refresh(draft)
    return draft, code


def verify_registration_code(db: Session, telegram_id: int, code: str) -> RegistrationDraft:
    settings = get_settings()
    draft = db.query(RegistrationDraft).filter_by(telegram_id=telegram_id).first()
    if not draft:
        raise RegistrationError("Doğrulanacak kayıt bulunamadı.")
    now = _now()
    locked_until = draft.locked_until
    if locked_until and locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    expires_at = draft.code_expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if locked_until and locked_until > now:
        raise RegistrationError("Çok fazla hatalı deneme yapıldı. Lütfen sonra tekrar deneyin.")
    if expires_at < now:
        raise RegistrationError("Kodun süresi doldu. Yeni kod isteyin.")
    if not pwd_context.verify(code, draft.code_hash):
        draft.attempts += 1
        if draft.attempts >= settings.verification_max_attempts:
            draft.locked_until = now + timedelta(minutes=settings.verification_ttl_minutes)
        write_audit(db, "registration.verification_failed", success=False, detail="Hatalı e-posta doğrulama kodu.")
        db.commit()
        remaining = max(0, settings.verification_max_attempts - draft.attempts)
        raise RegistrationError(f"Doğrulama kodu hatalı. Kalan deneme: {remaining}")
    return draft


def finalize_registration(db: Session, draft: RegistrationDraft) -> User:
    settings = get_settings()
    existing = db.query(User).filter_by(telegram_id=draft.telegram_id).first()
    if existing:
        return existing
    role = Role.FOUNDER if (
        settings.founder_telegram_id == draft.telegram_id
        or (settings.founder_email and draft.email.lower() == settings.founder_email.lower())
    ) else Role.USER
    user = User(
        telegram_id=draft.telegram_id,
        telegram_username=draft.telegram_username,
        telegram_display_name=draft.telegram_display_name,
        full_name=draft.full_name,
        game_identifier=draft.game_identifier,
        age=draft.age,
        email=draft.email,
        password_hash=draft.password_hash,
        email_verified_at=_now(),
        role=role,
        is_founder=role == Role.FOUNDER,
    )
    db.add(user)
    db.flush()
    user.user_number = f"YB-{user.id:06d}"
    if not user.is_founder:
        from app.notifications import notify
        founder = db.query(User).filter_by(role=Role.FOUNDER).first()
        if founder:
            notify(
                db, founder.id, "Yeni kullanıcı kaydı",
                f"{user.full_name} ({user.user_number}) hesabını oluşturdu.", kind="registration"
            )
    write_audit(
        db, "registration.completed", actor_id=user.id, target_user_id=user.id,
        detail="Kullanıcı hesabı oluşturuldu.", meta={"user_number": user.user_number},
    )
    db.delete(draft)
    db.commit()
    db.refresh(user)
    return user


def resend_verification_code(db: Session, telegram_id: int) -> tuple[RegistrationDraft, str]:
    """Invalidate the old code and issue a new one after the configured cooldown."""
    settings = get_settings()
    draft = db.query(RegistrationDraft).filter_by(telegram_id=telegram_id).first()
    if not draft:
        raise RegistrationError("Bekleyen kayıt bulunamadı.")
    now = _now()
    available_at = draft.resend_available_at
    if available_at.tzinfo is None:
        available_at = available_at.replace(tzinfo=timezone.utc)
    if available_at > now:
        seconds = max(1, int((available_at - now).total_seconds()))
        raise RegistrationError(f"Yeni kod için {seconds} saniye bekleyin.")
    code = _new_code()
    draft.code_hash = pwd_context.hash(code)
    draft.code_expires_at = now + timedelta(minutes=settings.verification_ttl_minutes)
    draft.resend_available_at = now + timedelta(seconds=settings.verification_resend_seconds)
    draft.attempts = 0
    draft.locked_until = None
    write_audit(db, "registration.verification_resent", detail="Yeni doğrulama kodu oluşturuldu.")
    db.commit()
    db.refresh(draft)
    return draft, code
