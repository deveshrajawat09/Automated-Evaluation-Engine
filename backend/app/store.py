from datetime import datetime, timezone
import json
import os
from pathlib import Path
from uuid import uuid4

from app.core.security import hash_password
from app.database import load_state, save_state as save_database_state

DATA_FILE = Path(__file__).resolve().parent.parent / "hackeval-data.json"

_development_accounts = {
    "participant-user": {
        "id": "participant-user",
        "name": "Participant User",
        "email": "participant@hackeval.ai",
        "role": "PARTICIPANT",
        "password_hash": hash_password("Participant123!"),
    },
    "admin-host-user": {
        "id": "admin-host-user",
        "name": "Admin Host",
        "email": "host@hackeval.ai",
        "role": "ORGANIZER",
        "password_hash": hash_password("HostAdmin123!"),
    },
    "judge-user": {
        "id": "judge-user",
        "name": "Judge User",
        "email": "judge@hackeval.ai",
        "role": "JUDGE",
        "password_hash": hash_password("Judge123!"),
    },
    "admin-user": {
        "id": "admin-user",
        "name": "Platform Admin",
        "email": "admin@hackeval.ai",
        "role": "ADMIN",
        "password_hash": hash_password("Admin123!"),
    },
}

users: dict[str, dict] = _development_accounts if os.getenv("APP_ENV", "development").lower() not in {"production", "staging"} else {}
hackathons: dict[str, dict] = {}
teams: dict[str, dict] = {}
submissions: dict[str, dict] = {}
uploads: dict[str, dict] = {}
audit_logs: list[dict] = []
refresh_sessions: dict[str, dict] = {}
judge_assignments: dict[str, dict] = {}
password_reset_tokens: dict[str, dict] = {}
platform_settings: dict[str, object] = {"student_registration_enabled": True}
team_members: dict[str, dict] = {}
evaluations: dict[str, dict] = {}


def _json_default(value: object) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Unsupported value: {type(value).__name__}")


def save_store() -> None:
    payload = {
        "users": users,
        "hackathons": hackathons,
        "teams": teams,
        "submissions": submissions,
        "uploads": uploads,
        "audit_logs": audit_logs,
        "refresh_sessions": refresh_sessions,
        "judge_assignments": judge_assignments,
        "password_reset_tokens": password_reset_tokens,
        "platform_settings": platform_settings,
        "team_members": team_members,
        "evaluations": evaluations,
    }
    database_url = __import__("os").getenv("DATABASE_URL", "")
    if database_url.startswith(("postgres://", "postgresql://", "postgresql+")):
        save_database_state(json.loads(json.dumps(payload, default=_json_default)))
    else:
        DATA_FILE.write_text(json.dumps(payload, default=_json_default, indent=2), encoding="utf-8")


def load_store() -> None:
    database_url = __import__("os").getenv("DATABASE_URL", "")
    production = os.getenv("APP_ENV", "development").lower() in {"production", "staging"}
    if production and not database_url.startswith(("postgres://", "postgresql://", "postgresql+")):
        raise RuntimeError("DATABASE_URL must use PostgreSQL in production or staging")
    payload = load_state() if database_url.startswith(("postgres://", "postgresql://", "postgresql+")) else (
        json.loads(DATA_FILE.read_text(encoding="utf-8")) if DATA_FILE.exists() else None
    )
    if not payload:
        return
    for user in payload.get("users", {}).values():
        user.setdefault("is_active", True)
        user.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        user.setdefault("updated_at", user["created_at"])
    for hackathon in payload.get("hackathons", {}).values():
        hackathon.setdefault("host_admin_id", None)
    users.update(payload.get("users", {}))
    hackathons.update(payload.get("hackathons", {}))
    teams.update(payload.get("teams", {}))
    submissions.update(payload.get("submissions", {}))
    uploads.update(payload.get("uploads", {}))
    audit_logs.extend(payload.get("audit_logs", []))
    refresh_sessions.update(payload.get("refresh_sessions", {}))
    judge_assignments.update(payload.get("judge_assignments", {}))
    password_reset_tokens.update(payload.get("password_reset_tokens", {}))
    platform_settings.update(payload.get("platform_settings", {}))
    team_members.update(payload.get("team_members", {}))
    evaluations.update(payload.get("evaluations", {}))
    for team in teams.values():
        for student_id in team.get("members", []):
            member_id = f"{team['id']}:{student_id}"
            team_members.setdefault(member_id, {"id": member_id, "team_id": team["id"], "student_id": student_id})


load_store()

for _user in users.values():
    _user.setdefault("is_active", True)
    _user.setdefault("created_at", datetime.now(timezone.utc).isoformat())
    _user.setdefault("updated_at", _user["created_at"])


def audit(actor_id: str, action: str, entity_type: str, entity_id: str, details: str) -> None:
    audit_logs.append({"id": str(uuid4()), "actor_id": actor_id, "action": action, "entity_type": entity_type, "entity_id": entity_id, "details": details, "created_at": datetime.now(timezone.utc)})
    save_store()
