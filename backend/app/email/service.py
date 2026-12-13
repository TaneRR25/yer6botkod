from __future__ import annotations

from email.message import EmailMessage

import aiosmtplib

from app.config import get_settings


class EmailDeliveryError(RuntimeError):
    pass


async def send_verification_email(recipient: str, code: str) -> None:
    settings = get_settings()
    if not settings.smtp_configured:
        raise EmailDeliveryError("SMTP ayarları tamamlanmadığı için e-posta gönderilemedi.")
    message = EmailMessage()
    message["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    message["To"] = recipient
    message["Subject"] = "Yer6Bot | Hesap Doğrulama"
    message.set_content(
        "Merhabalar,\n\n"
        "Yer6Bot platformundaki hesap oluşturma işleminizi tamamlamak için "
        "e-posta adresinizi doğrulamanız gerekmektedir.\n\n"
        f"Doğrulama kodunuz: {code}\n\n"
        f"Bu kod {settings.verification_ttl_minutes} dakika boyunca geçerlidir.\n\n"
        "Yer6Bot Yönetim Ekibi"
    )
    try:
        await aiosmtplib.send(
            message,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username or None,
            password=settings.smtp_password or None,
            start_tls=settings.smtp_starttls,
            timeout=15,
        )
    except Exception as error:  # provider-specific exceptions are intentionally not leaked
        raise EmailDeliveryError("Doğrulama e-postası gönderilemedi.") from error
