from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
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
    _seed_support_data()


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

