from copy import deepcopy
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import database


def _user(user_id: str, name: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    return {
        "id": user_id,
        "name": name,
        "email": f"{user_id}@example.com",
        "role": "PARTICIPANT",
        "password_hash": "hashed-password",
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }


def test_database_saves_only_changed_rows_and_preserves_concurrent_inserts(monkeypatch):
    test_engine = create_engine("sqlite://", poolclass=StaticPool)
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "_saved_snapshot", None)
    database.Base.metadata.create_all(test_engine)

    original = {"users": {"student-a": _user("student-a", "Student A"), "student-b": _user("student-b", "Student B")}}
    database.save_state(original)
    second_worker_snapshot = deepcopy(database._saved_snapshot)

    worker_a_state = deepcopy(original)
    worker_a_state["users"]["student-c"] = _user("student-c", "Student C")
    database.save_state(worker_a_state)

    worker_b_state = deepcopy(original)
    worker_b_state["users"]["student-a"]["name"] = "Updated Student A"
    worker_b_state["users"].pop("student-b")
    monkeypatch.setattr(database, "_saved_snapshot", second_worker_snapshot)
    database.save_state(worker_b_state)

    with Session(test_engine) as session:
        users = {user.id: user.name for user in session.scalars(select(database.UserRecord))}

    assert users == {"student-a": "Updated Student A", "student-c": "Student C"}


def test_authoritative_auth_queries_and_refresh_token_rotation(monkeypatch):
    test_engine = create_engine("sqlite://", poolclass=StaticPool)
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "_saved_snapshot", None)
    database.Base.metadata.create_all(test_engine)

    now = datetime.now(timezone.utc)
    user = _user("student-a", "Student A")
    session = {
        "id": "session-a",
        "user_id": "student-a",
        "refresh_token_hash": "old-token-hash",
        "expires_at": now + timedelta(hours=1),
        "created_at": now,
        "remember_me": False,
    }
    database.save_state({"users": {"student-a": user}, "refresh_sessions": {"session-a": session}})

    assert database.get_user_by_email("STUDENT-A@example.com")["id"] == "student-a"
    assert database.get_user_by_id("student-a")["is_active"]
    assert database.get_refresh_session_by_hash("old-token-hash")["id"] == "session-a"
    assert database.update_refresh_token("session-a", "old-token-hash", "new-token-hash")
    assert not database.update_refresh_token("session-a", "old-token-hash", "replayed-token-hash")
    assert database.get_refresh_session_by_hash("new-token-hash")["id"] == "session-a"
    assert database.delete_refresh_session("session-a")
    assert database.get_refresh_session_by_id("session-a") is None
