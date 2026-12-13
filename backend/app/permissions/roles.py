from app.models import Role


PERMISSIONS: dict[Role, set[str]] = {
    Role.FOUNDER: {"*"},
    Role.SUPER_ADMIN: {
        "dashboard.view", "users.view", "users.edit", "users.suspend", "users.notify",
        "email.view", "email.edit", "admins.view", "admins.assign", "settings.view", "logs.view",
        "support.view", "support.reply",
    },
    Role.ADMIN: {
        "dashboard.view", "users.view", "users.edit", "users.suspend", "users.notify",
        "email.view", "email.edit", "admins.view", "logs.view",
        "support.view", "support.reply",
    },
    Role.MODERATOR: {"dashboard.view", "users.view", "users.suspend", "support.view"},
    Role.SUPPORT: {"users.view", "users.notify", "support.view", "support.reply"},
    Role.EMAIL_MANAGER: {"email.view", "email.edit", "users.view"},
    Role.ANALYST: {"dashboard.view", "users.view", "logs.view"},
    Role.USER: set(),
}


def has_permission(role: Role, permission: str) -> bool:
    allowed = PERMISSIONS.get(role, set())
    return "*" in allowed or permission in allowed
