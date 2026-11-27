"""Provision the first platform administrator from one-time environment values."""

from datetime import datetime, timezone
from os import getenv
from uuid import uuid4

from app.core.security import hash_password
from app.schemas import Role
from app.store import audit, users


def main() -> None:
    email = getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    name = getenv("BOOTSTRAP_ADMIN_NAME", "").strip()
    password = getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    if not email or not name or len(password) < 16:
        raise RuntimeError(
            "Set BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_NAME, and a BOOTSTRAP_ADMIN_PASSWORD of at least 16 characters"
        )
    if any(user["role"] == Role.ADMIN.value for user in users.values()):
        raise RuntimeError("A platform administrator already exists; bootstrap is only for the initial account")
    if any(user["email"].lower() == email for user in users.values()):
        raise RuntimeError("An account with the bootstrap email already exists")

    now = datetime.now(timezone.utc).isoformat()
    user_id = str(uuid4())
    users[user_id] = {
        "id": user_id,
        "name": name,
        "email": email,
        "role": Role.ADMIN.value,
        "password_hash": hash_password(password),
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    audit(user_id, "BOOTSTRAP_ADMIN", "user", user_id, "Created initial platform administrator")
    print(f"Initial platform administrator created for {email}. Remove bootstrap environment values.")


if __name__ == "__main__":
    main()
