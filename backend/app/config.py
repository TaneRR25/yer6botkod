from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./yer6bot.db"
    bot_token: str = ""
    web_app_url: str = "http://localhost:8000"
    founder_telegram_id: int | None = None
    founder_email: str = ""
    founder_password: str = ""
    jwt_secret: str = Field(default="", min_length=0)
    jwt_expire_minutes: int = 60
    telegram_auth_max_age_seconds: int = 3600
    web_origins: list[str] | str = "http://localhost:8000"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "Yer6Bot"
    smtp_starttls: bool = True
    verification_ttl_minutes: int = 5
    verification_max_attempts: int = 5
    verification_resend_seconds: int = 60
    online_window_minutes: int = 10
    support_webhook_url: str = ""

    @field_validator("web_origins", mode="before")
    @classmethod
    def split_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, list):
            return value
        return [item.strip() for item in value.split(",") if item.strip()]

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from_email)

    @property
    def auth_configured(self) -> bool:
        return bool(self.bot_token and self.jwt_secret)

    @property
    def founder_login_configured(self) -> bool:
        return bool(
            self.founder_email and len(self.founder_password) >= 12
            and self.founder_password not in {
                "SET_A_STRONG_PASSWORD_HERE", "CHANGE_ME", "PASTE_PASSWORD_HERE"
            }
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()

