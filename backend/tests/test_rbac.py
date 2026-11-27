from copy import deepcopy
from datetime import datetime, timedelta, timezone
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.main import app
from app import store


class AllowAuth:
    def allow(self, _key: str) -> bool:
        return True


PORTAL_ACCESS_PASSWORD = "PortalAccessPassword-For-Tests"


@pytest.fixture
def rbac_client(monkeypatch):
    users = {
        user_id: {
            "id": user_id,
            "name": user_id.replace("-", " ").title(),
            "email": f"{user_id}@example.com",
            "role": role,
            "password_hash": hash_password("TestPassword123!"),
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        for user_id, role in {
            "student-a": "PARTICIPANT",
            "student-b": "PARTICIPANT",
            "host-a": "ORGANIZER",
            "host-b": "ORGANIZER",
            "judge-a": "JUDGE",
            "admin-a": "ADMIN",
        }.items()
    }
    hackathons = {
        f"event-{host[-1]}": {
            "id": f"event-{host[-1]}",
            "name": f"Event {host[-1]}",
            "description": "A test hackathon with enough description.",
            "status": "UPCOMING",
            "participants": 1,
            "teams": 1,
            "submissions": 1,
            "start_date": datetime.now(timezone.utc) + timedelta(days=1),
            "end_date": datetime.now(timezone.utc) + timedelta(days=3),
            "registration_deadline": datetime.now(timezone.utc) + timedelta(hours=12),
            "max_participants": 100,
            "max_team_size": 5,
            "rules": "Create an original project.",
            "rubric": [],
            "host_admin_id": host,
        }
        for host in ("host-a", "host-b")
    }
    teams = {
        "team-a": {
            "id": "team-a", "name": "Team A", "description": "Team A description",
            "hackathon_id": "event-a", "leader_id": "student-a", "members": ["student-a"],
            "invite_code": "INVITE-A",
        },
        "team-b": {
            "id": "team-b", "name": "Team B", "description": "Team B description",
            "hackathon_id": "event-b", "leader_id": "student-b", "members": ["student-b"],
            "invite_code": "INVITE-B",
        },
    }
    submissions = {
        f"submission-{suffix}": {
            "id": f"submission-{suffix}", "team_id": f"team-{suffix}", "hackathon_id": f"event-{suffix}",
            "team_name": f"Team {suffix.upper()}", "project_name": f"Project {suffix.upper()}",
            "project_description": "A project description long enough for an evaluation.",
            "problem_statement": "A sufficiently long problem statement.",
            "solution": "A sufficiently long solution description.",
            "technologies": ["Python"], "github_url": "https://github.com/example/project",
            "live_demo_url": None, "artifact_ids": [], "status": "SUBMITTED", "score": None, "risk": None,
        }
        for suffix in ("a", "b")
    }

    collections = {
        "users": users,
        "hackathons": hackathons,
        "teams": teams,
        "submissions": submissions,
        "uploads": {},
        "audit_logs": [],
        "refresh_sessions": {},
        "judge_assignments": {
            "assignment-a": {"id": "assignment-a", "judge_id": "judge-a", "hackathon_id": "event-a"}
        },
        "password_reset_tokens": {},
        "platform_settings": {"student_registration_enabled": True},
        "team_members": {},
        "evaluations": {},
    }
    original_state = {key: deepcopy(getattr(store, key)) for key in collections}
    for key, value in collections.items():
        target = getattr(store, key)
        if isinstance(target, dict):
            target.clear()
            target.update(value)
        else:
            target.clear()
            target.extend(value)

    monkeypatch.setattr(store, "save_store", lambda: None)
    monkeypatch.setattr("app.routers.auth.auth_limiter", AllowAuth())
    monkeypatch.setattr(
        "app.routers.auth.settings",
        replace(settings, portal_access_password=PORTAL_ACCESS_PASSWORD),
    )
    with TestClient(app) as client:
        yield client
    for key in collections:
        target = getattr(store, key)
        if isinstance(target, dict):
            target.clear()
            target.update(original_state[key])
        else:
            target.clear()
            target.extend(original_state[key])


def test_unauthenticated_access_returns_401(rbac_client):
    assert rbac_client.get("/api/hackathons").status_code == 401
    assert rbac_client.get("/api/submissions").status_code == 401


def sign_in(
    client: TestClient,
    email: str,
    portal: str,
    portal_access_password: str | None = None,
) -> dict:
    payload = {"email": email, "password": "TestPassword123!", "portal": portal}
    if portal in {"ORGANIZER", "JUDGE", "ADMIN"} or email == "admin-a@example.com":
        payload["portal_access_password"] = portal_access_password or PORTAL_ACCESS_PASSWORD
    elif portal_access_password is not None:
        payload["portal_access_password"] = portal_access_password
    response = client.post(
        "/api/auth/login",
        json=payload,
    )
    assert response.status_code == 200
    assert "access_token" not in response.json()
    assert "httponly" in response.headers["set-cookie"].lower()
    return response.json()


def test_login_is_portal_scoped_and_session_is_http_only(rbac_client):
    client = rbac_client
    response = client.post(
        "/api/auth/login",
        json={"email": "student-a@example.com", "password": "TestPassword123!", "portal": "JUDGE"},
    )
    assert response.status_code == 403
    user = sign_in(client, "student-a@example.com", "PARTICIPANT")
    assert user["role"] == "PARTICIPANT"
    assert client.get("/api/auth/me").json()["id"] == "student-a"


@pytest.mark.parametrize(
    ("email", "portal"),
    [
        ("host-a@example.com", "ORGANIZER"),
        ("judge-a@example.com", "JUDGE"),
        ("admin-a@example.com", "ADMIN"),
    ],
)
def test_privileged_portal_gate_is_required_and_server_verified(rbac_client, email, portal):
    client = rbac_client
    base_payload = {
        "email": email,
        "password": "TestPassword123!",
        "portal": portal,
    }
    assert client.post("/api/auth/login", json=base_payload).status_code == 403
    assert client.post(
        "/api/auth/login",
        json={**base_payload, "portal_access_password": "wrong-password"},
    ).status_code == 403
    assert client.post(
        "/api/auth/portal-access/verify",
        json={"password": "wrong-password"},
    ).status_code == 401
    assert client.post(
        "/api/auth/portal-access/verify",
        json={"password": PORTAL_ACCESS_PASSWORD},
    ).json() == {"verified": True}
    assert client.post(
        "/api/auth/login",
        json={**base_payload, "portal_access_password": PORTAL_ACCESS_PASSWORD},
    ).status_code == 200


def test_privileged_portal_gate_fails_closed_when_unconfigured(rbac_client, monkeypatch):
    monkeypatch.setattr(
        "app.routers.auth.settings",
        replace(settings, portal_access_password=""),
    )
    response = rbac_client.post(
        "/api/auth/portal-access/verify",
        json={"password": PORTAL_ACCESS_PASSWORD},
    )

    assert response.status_code == 503


def test_postgres_backed_authorization_uses_current_database_role(rbac_client, monkeypatch):
    now = datetime.now(timezone.utc)
    user = deepcopy(store.users["admin-a"])
    user["role"] = "PARTICIPANT"
    monkeypatch.setattr("app.routers.dependencies.database.postgres_storage_enabled", lambda: True)
    monkeypatch.setattr("app.routers.dependencies.database.get_user_by_id", lambda _user_id: user)
    monkeypatch.setattr(
        "app.routers.dependencies.database.get_refresh_session_by_id",
        lambda _session_id: {
            "id": "session-a",
            "user_id": "admin-a",
            "expires_at": now + timedelta(hours=1),
        },
    )
    rbac_client.cookies.set(
        "hackeval_access",
        create_access_token("admin-a", "ADMIN", "session-a"),
    )

    assert rbac_client.get("/api/admin/users").status_code == 403


def test_postgres_backed_authorization_rejects_revoked_database_session(rbac_client, monkeypatch):
    now = datetime.now(timezone.utc)
    user = deepcopy(store.users["student-a"])
    monkeypatch.setattr("app.routers.dependencies.database.postgres_storage_enabled", lambda: True)
    monkeypatch.setattr("app.routers.dependencies.database.get_user_by_id", lambda _user_id: user)
    monkeypatch.setattr(
        "app.routers.dependencies.database.get_refresh_session_by_id",
        lambda _session_id: None,
    )
    rbac_client.cookies.set(
        "hackeval_access",
        create_access_token("student-a", "PARTICIPANT", "revoked-session"),
    )

    assert rbac_client.get("/api/auth/me").status_code == 401


def test_students_only_see_their_own_teams_and_submissions(rbac_client):
    client = rbac_client
    sign_in(client, "student-a@example.com", "PARTICIPANT")
    assert [item["id"] for item in client.get("/api/submissions").json()] == ["submission-a"]
    assert client.get("/api/submissions/submission-b").status_code == 403
    assert client.get("/api/teams/team-b").status_code == 403
    assert client.get("/api/admin/users").status_code == 403


def test_hosts_and_judges_are_scoped_to_owned_or_assigned_events(rbac_client):
    client = rbac_client
    sign_in(client, "host-b@example.com", "ORGANIZER")
    assert [item["id"] for item in client.get("/api/hackathons").json()] == ["event-b"]
    assert client.get("/api/hackathons/event-a").status_code == 403
    assert client.patch("/api/hackathons/event-a", json={"description": "Changed by another host."}).status_code == 403

    client.post("/api/auth/logout")
    sign_in(client, "judge-a@example.com", "JUDGE")
    assert [item["id"] for item in client.get("/api/submissions").json()] == ["submission-a"]
    response = client.post(
        "/api/submissions/judges/evaluate",
        json={"submission_id": "submission-b", "score": 90, "comments": "Good work.", "approved": True},
    )
    assert response.status_code == 403
    assigned = client.post(
        "/api/submissions/judges/evaluate",
        json={"submission_id": "submission-a", "score": 90, "comments": "Good work.", "approved": True},
    )
    assert assigned.status_code == 200


def test_admin_portal_access_does_not_depend_on_client_role(rbac_client):
    client = rbac_client
    sign_in(client, "admin-a@example.com", "PARTICIPANT", PORTAL_ACCESS_PASSWORD)
    assert client.get("/api/admin/users").status_code == 200
    assert client.get("/api/hackathons/event-a").status_code == 200


def test_logout_revokes_the_access_session(rbac_client):
    client = rbac_client
    sign_in(client, "student-a@example.com", "PARTICIPANT")
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401


def test_expired_session_is_rejected(rbac_client):
    client = rbac_client
    sign_in(client, "student-a@example.com", "PARTICIPANT")
    session_id = next(iter(store.refresh_sessions))
    store.refresh_sessions[session_id]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert client.get("/api/auth/me").status_code == 401
