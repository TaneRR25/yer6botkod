from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timezone

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # Imports register all model metadata before table creation.
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_compatible_columns()
    _seed_support_data()
    _seed_founder_account()


def _ensure_compatible_columns() -> None:
    additions = {
        "users": {"password_hash": "VARCHAR(255)"},
        "registration_drafts": {"password_hash": "VARCHAR(255)"},
    }
    with engine.begin() as connection:
        for table, expected in additions.items():
            columns = {column["name"] for column in inspect(connection).get_columns(table)}
            for name, sql_type in expected.items():
                if name not in columns:
                    try:
                        connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
                    except OperationalError:
                        refreshed = {column["name"] for column in inspect(connection).get_columns(table)}
                        if name not in refreshed:
                            raise


def _seed_founder_account() -> None:
    from app.auth.passwords import hash_password
    from app.config import get_settings
    from app.models import AccountStatus, Role, User

    settings = get_settings()
    email = settings.founder_email.strip().lower()
    if not email or not settings.founder_login_configured:
        return
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).first()
        if user is None:
            lowest_id = db.query(User.telegram_id).filter(User.telegram_id < 0).order_by(User.telegram_id).first()
            telegram_id = settings.founder_telegram_id or ((lowest_id[0] - 1) if lowest_id else -1)
            user = User(
                telegram_id=telegram_id,
                telegram_display_name="Yer6Bot Kurucusu",
                full_name="Yer6Bot Kurucusu",
                game_identifier="web-founder",
                age=18,
                email=email,
                password_hash=hash_password(settings.founder_password),
                role=Role.FOUNDER,
                status=AccountStatus.ACTIVE,
                is_founder=True,
                email_verified_at=datetime.now(timezone.utc),
            )
            db.add(user)
            db.flush()
            user.user_number = f"YB-{user.id:06d}"
        else:
            user.role = Role.FOUNDER
            user.is_founder = True
            if settings.founder_telegram_id and user.telegram_id < 0:
                user.telegram_id = settings.founder_telegram_id
            if user.password_hash is None:
                user.password_hash = hash_password(settings.founder_password)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.query(User).filter_by(email=email).first() is None:
                raise


def _seed_support_data() -> None:
    from app.models import CannedResponse, KnowledgeArticle

    with SessionLocal() as db:
        if db.query(KnowledgeArticle).count() == 0:
            db.add_all([
                KnowledgeArticle(title="Telegram giriş problemi", category="technical",
                                 keywords="telegram mini app giriş login oturum",
                                 body="Telegram uygulamasından botu açın, /start komutunu çalıştırın ve uygulama düğmesine tekrar basın."),
                KnowledgeArticle(title="Hesap doğrulama", category="account",
                                 keywords="e-posta kod doğrulama kayıt",
                                 body="Kayıt ekranındaki 6 haneli kodu süresi dolmadan girin. Gelen kod gelmediyse güvenli yeniden gönderim süresini bekleyin."),
                KnowledgeArticle(title="Güvenlik bildirimi", category="security",
                                 keywords="şüpheli oturum hesap güvenlik",
                                 body="Aktif oturumlar ekranından bilinmeyen oturumları sonlandırın ve destek talebi açın."),
            ])
        if db.query(CannedResponse).count() == 0:
            db.add_all([
                CannedResponse(title="Talebi aldık", category="general",
                               body="Talebiniz incelemeye alınmıştır. Gerekli kontroller tamamlandığında bu konu üzerinden bilgi vereceğiz."),
                CannedResponse(title="Ek bilgi gerekli", category="general",
                               body="Lütfen talebe ilişik ekran görüntüsü, hata tarihi/saatleri ve kullandığınız cihaz/uygulama sürümünü ekleyin."),
                CannedResponse(title="Sorun çözüldü", category="general",
                               body="Sorununuz çözüldü olarak işaretlenmiştir. Talep kapanmadan önce test etmeniz ve değerlendirme yapmanız rica olunur."),
            ])
        db.commit()

