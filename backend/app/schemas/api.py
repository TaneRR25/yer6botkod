from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AuthRequest(BaseModel):
    init_data: str = Field(min_length=1, max_length=8192)


class EmailPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class WebRegistrationRequest(EmailPasswordRequest):
    full_name: str = Field(min_length=3, max_length=150)
    age: int = Field(default=18, ge=13, le=120)
    game_identifier: str = Field(default="web-user", min_length=2, max_length=100)


class WebVerificationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    code: str = Field(pattern=r"^\d{6}$")


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_number: str | None
    telegram_id: int
    telegram_username: str | None
    telegram_display_name: str
    full_name: str
    game_identifier: str
    age: int
    email: str
    email_verified_at: datetime | None
    role: str
    status: str
    is_founder: bool
    created_at: datetime
    last_login_at: datetime | None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class UserListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_number: str | None
    full_name: str
    telegram_username: str | None
    email: str
    role: str
    status: str
    created_at: datetime


class UserStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|suspended|blocked)$")
    confirmation: str = Field(min_length=8, max_length=128)


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=150)
    game_identifier: str | None = Field(default=None, min_length=2, max_length=100)
    age: int | None = Field(default=None, ge=13, le=120)


class AdminDashboard(BaseModel):
    total_users: int
    active_users: int
    registered_today: int
    registered_week: int
    registered_month: int
    online_users: int
    verified_emails: int
    unverified_emails: int
    blocked_users: int
    admin_count: int
    recent_registrations: list[UserListItem]
