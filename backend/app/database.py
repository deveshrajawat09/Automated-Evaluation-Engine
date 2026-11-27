from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from os import getenv
from threading import RLock
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, create_engine, delete, select, update
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class UserRecord(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    hosted_hackathons: Mapped[list["HackathonRecord"]] = relationship(back_populates="host_admin")
    judge_assignments: Mapped[list["JudgeAssignmentRecord"]] = relationship(back_populates="judge")
    team_memberships: Mapped[list["TeamMemberRecord"]] = relationship(back_populates="student")


class HackathonRecord(Base):
    __tablename__ = "hackathons"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(30))
    participants: Mapped[int] = mapped_column(default=0)
    teams: Mapped[int] = mapped_column(default=0)
    submissions: Mapped[int] = mapped_column(default=0)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    registration_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    max_participants: Mapped[int] = mapped_column()
    max_team_size: Mapped[int] = mapped_column()
    rules: Mapped[str] = mapped_column(String(10000))
    rubric: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    host_admin_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    host_admin: Mapped["UserRecord | None"] = relationship(back_populates="hosted_hackathons")
    judge_assignments: Mapped[list["JudgeAssignmentRecord"]] = relationship(back_populates="hackathon")


class TeamRecord(Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(500))
    hackathon_id: Mapped[str] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), index=True)
    leader_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    members: Mapped[list[str]] = mapped_column(JSON, default=list)
    invite_code: Mapped[str] = mapped_column(String(20), unique=True)
    member_records: Mapped[list["TeamMemberRecord"]] = relationship(back_populates="team")


class SubmissionRecord(Base):
    __tablename__ = "submissions"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"))
    hackathon_id: Mapped[str] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), index=True)
    team_name: Mapped[str] = mapped_column(String(80))
    project_name: Mapped[str] = mapped_column(String(120))
    project_description: Mapped[str] = mapped_column(String(4000))
    problem_statement: Mapped[str] = mapped_column(String(2000))
    solution: Mapped[str] = mapped_column(String(4000))
    technologies: Mapped[list[str]] = mapped_column(JSON, default=list)
    github_url: Mapped[str] = mapped_column(String(2048))
    live_demo_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    artifact_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(30))
    score: Mapped[float | None] = mapped_column(nullable=True)
    risk: Mapped[float | None] = mapped_column(nullable=True)
    judge_score: Mapped[float | None] = mapped_column(nullable=True)
    judge_comments: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    judge_criteria: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    evaluations: Mapped[list["EvaluationRecord"]] = relationship(back_populates="submission")


class UploadRecord(Base):
    __tablename__ = "uploads"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120))
    size: Mapped[int] = mapped_column()
    path: Mapped[str] = mapped_column(String(2048))
    status: Mapped[str] = mapped_column(String(30))


class AuditLogRecord(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str] = mapped_column(String(80))
    details: Mapped[str] = mapped_column(String(4000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor: Mapped["UserRecord | None"] = relationship()


class RefreshSessionRecord(Base):
    __tablename__ = "refresh_sessions"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    remember_me: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class JudgeAssignmentRecord(Base):
    __tablename__ = "judge_assignments"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    judge_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    hackathon_id: Mapped[str] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), index=True)
    judge: Mapped["UserRecord"] = relationship(back_populates="judge_assignments")
    hackathon: Mapped["HackathonRecord"] = relationship(back_populates="judge_assignments")

    __table_args__ = (Index("uq_judge_hackathon", "judge_id", "hackathon_id", unique=True),)


class PasswordResetRecord(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PlatformSettingRecord(Base):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)


class TeamMemberRecord(Base):
    __tablename__ = "team_members"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    team: Mapped["TeamRecord"] = relationship(back_populates="member_records")
    student: Mapped["UserRecord"] = relationship(back_populates="team_memberships")

    __table_args__ = (Index("uq_team_student", "team_id", "student_id", unique=True),)


class EvaluationRecord(Base):
    __tablename__ = "evaluations"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    submission_id: Mapped[str] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), index=True)
    judge_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column()
    feedback: Mapped[str] = mapped_column(String(2000))
    criteria: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submission: Mapped["SubmissionRecord"] = relationship(back_populates="evaluations")
    judge: Mapped["UserRecord"] = relationship()


def _database_url() -> str:
    return getenv("DATABASE_URL", "sqlite:///./hackeval-local.db").replace("postgres://", "postgresql+psycopg://", 1)


def postgres_storage_enabled() -> bool:
    return getenv("DATABASE_URL", "").startswith(("postgres://", "postgresql://", "postgresql+"))


engine = create_engine(_database_url(), pool_pre_ping=True)
_save_lock = RLock()
_saved_snapshot: dict[str, dict[str, dict[str, Any]]] | None = None


def init_database() -> None:
    Base.metadata.create_all(engine)


def _record_to_dict(record: Any) -> dict[str, Any]:
    return {column.name: getattr(record, column.name) for column in record.__table__.columns}


def get_user_by_id(user_id: str) -> dict[str, Any] | None:
    with Session(engine) as session:
        record = session.get(UserRecord, user_id)
        return _record_to_dict(record) if record else None


def get_user_by_email(email: str) -> dict[str, Any] | None:
    with Session(engine) as session:
        record = session.scalar(select(UserRecord).where(UserRecord.email.ilike(email)))
        return _record_to_dict(record) if record else None


def get_refresh_session_by_id(session_id: str) -> dict[str, Any] | None:
    with Session(engine) as session:
        record = session.get(RefreshSessionRecord, session_id)
        return _record_to_dict(record) if record else None


def get_refresh_session_by_hash(token_hash: str) -> dict[str, Any] | None:
    with Session(engine) as session:
        record = session.scalar(
            select(RefreshSessionRecord).where(RefreshSessionRecord.refresh_token_hash == token_hash)
        )
        return _record_to_dict(record) if record else None


def get_hackathon_by_id(hackathon_id: str) -> dict[str, Any] | None:
    with Session(engine) as session:
        record = session.get(HackathonRecord, hackathon_id)
        return _record_to_dict(record) if record else None


def has_judge_assignment(judge_id: str, hackathon_id: str) -> bool:
    with Session(engine) as session:
        assignment_id = session.scalar(
            select(JudgeAssignmentRecord.id).where(
                JudgeAssignmentRecord.judge_id == judge_id,
                JudgeAssignmentRecord.hackathon_id == hackathon_id,
            )
        )
        return assignment_id is not None


def update_refresh_token(session_id: str, expected_hash: str, token_hash: str) -> bool:
    with Session(engine) as session:
        with session.begin():
            result = session.execute(
                update(RefreshSessionRecord)
                .where(
                    RefreshSessionRecord.id == session_id,
                    RefreshSessionRecord.refresh_token_hash == expected_hash,
                )
                .values(refresh_token_hash=token_hash)
            )
            return result.rowcount == 1


def delete_refresh_session(session_id: str) -> bool:
    with Session(engine) as session:
        with session.begin():
            result = session.execute(
                delete(RefreshSessionRecord).where(RefreshSessionRecord.id == session_id)
            )
            return result.rowcount == 1


def _as_datetime(value: datetime | str) -> datetime:
    return datetime.fromisoformat(value) if isinstance(value, str) else value


def _normalize_dates(row: dict[str, Any], *fields: str) -> dict[str, Any]:
    normalized = dict(row)
    for field in fields:
        if normalized.get(field) is not None:
            normalized[field] = _as_datetime(normalized[field])
    return normalized


def _comparison_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _comparison_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_comparison_value(item) for item in value]
    return value


def _state_rows(state: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    rows: dict[str, dict[str, dict[str, Any]]] = {
        "users": dict(state.get("users", {})),
        "hackathons": dict(state.get("hackathons", {})),
        "teams": dict(state.get("teams", {})),
        "submissions": dict(state.get("submissions", {})),
        "uploads": dict(state.get("uploads", {})),
        "audit_logs": {row["id"]: row for row in state.get("audit_logs", [])},
        "refresh_sessions": dict(state.get("refresh_sessions", {})),
        "judge_assignments": dict(state.get("judge_assignments", {})),
        "password_reset_tokens": dict(state.get("password_reset_tokens", {})),
        "platform_settings": {
            key: {"key": key, "value": value}
            for key, value in state.get("platform_settings", {}).items()
        },
        "team_members": {},
        "evaluations": dict(state.get("evaluations", {})),
    }
    rows["team_members"] = {
        f"{team['id']}:{student_id}": {
            "id": f"{team['id']}:{student_id}",
            "team_id": team["id"],
            "student_id": student_id,
        }
        for team in state.get("teams", {}).values()
        for student_id in team.get("members", [])
    }
    date_fields = {
        "users": ("created_at", "updated_at"),
        "hackathons": ("start_date", "end_date", "registration_deadline"),
        "submissions": ("submitted_at",),
        "audit_logs": ("created_at",),
        "refresh_sessions": ("expires_at", "created_at"),
        "password_reset_tokens": ("expires_at", "created_at"),
        "evaluations": ("evaluated_at",),
    }
    return {
        collection: {
            key: _normalize_dates(row, *date_fields.get(collection, ()))
            for key, row in collection_rows.items()
        }
        for collection, collection_rows in rows.items()
    }


def load_state() -> dict[str, Any] | None:
    global _saved_snapshot
    init_database()
    with Session(engine) as session:
        users = [_record_to_dict(row) for row in session.scalars(select(UserRecord))]
        hackathons = [_record_to_dict(row) for row in session.scalars(select(HackathonRecord))]
        teams = [_record_to_dict(row) for row in session.scalars(select(TeamRecord))]
        submissions = [_record_to_dict(row) for row in session.scalars(select(SubmissionRecord))]
        uploads = [_record_to_dict(row) for row in session.scalars(select(UploadRecord))]
        audit_logs = [_record_to_dict(row) for row in session.scalars(select(AuditLogRecord).order_by(AuditLogRecord.created_at))]
        refresh_sessions = [_record_to_dict(row) for row in session.scalars(select(RefreshSessionRecord))]
        judge_assignments = [_record_to_dict(row) for row in session.scalars(select(JudgeAssignmentRecord))]
        password_reset_tokens = [_record_to_dict(row) for row in session.scalars(select(PasswordResetRecord))]
        platform_settings = {
            row["key"]: row["value"]
            for row in (_record_to_dict(record) for record in session.scalars(select(PlatformSettingRecord)))
        }
        team_members = [_record_to_dict(row) for row in session.scalars(select(TeamMemberRecord))]
        evaluations = [_record_to_dict(row) for row in session.scalars(select(EvaluationRecord))]
    if not any((users, hackathons, teams, submissions, uploads, audit_logs, refresh_sessions, judge_assignments, password_reset_tokens, platform_settings, team_members, evaluations)):
        _saved_snapshot = _state_rows({})
        return None
    state = {
        "users": {row["id"]: row for row in users},
        "hackathons": {row["id"]: row for row in hackathons},
        "teams": {row["id"]: row for row in teams},
        "submissions": {row["id"]: row for row in submissions},
        "uploads": {row["id"]: row for row in uploads},
        "audit_logs": audit_logs,
        "refresh_sessions": {row["id"]: row for row in refresh_sessions},
        "judge_assignments": {row["id"]: row for row in judge_assignments},
        "password_reset_tokens": {row["id"]: row for row in password_reset_tokens},
        "platform_settings": platform_settings,
        "team_members": {row["id"]: row for row in team_members},
        "evaluations": {row["id"]: row for row in evaluations},
    }
    _saved_snapshot = _state_rows(state)
    return state


def save_state(state: dict[str, Any]) -> None:
    global _saved_snapshot
    init_database()
    current = _state_rows(state)
    models = {
        "users": UserRecord,
        "hackathons": HackathonRecord,
        "teams": TeamRecord,
        "submissions": SubmissionRecord,
        "uploads": UploadRecord,
        "audit_logs": AuditLogRecord,
        "refresh_sessions": RefreshSessionRecord,
        "judge_assignments": JudgeAssignmentRecord,
        "password_reset_tokens": PasswordResetRecord,
        "platform_settings": PlatformSettingRecord,
        "team_members": TeamMemberRecord,
        "evaluations": EvaluationRecord,
    }
    primary_keys = {
        "platform_settings": "key",
    }
    delete_order = (
        "refresh_sessions",
        "password_reset_tokens",
        "judge_assignments",
        "evaluations",
        "team_members",
        "submissions",
        "teams",
        "hackathons",
        "uploads",
        "audit_logs",
        "platform_settings",
        "users",
    )
    save_order = (
        "users",
        "hackathons",
        "teams",
        "uploads",
        "submissions",
        "audit_logs",
        "refresh_sessions",
        "judge_assignments",
        "password_reset_tokens",
        "platform_settings",
        "team_members",
        "evaluations",
    )
    with _save_lock:
        previous = _saved_snapshot or _state_rows({})
        with Session(engine) as session:
            with session.begin():
                for collection in delete_order:
                    model = models[collection]
                    primary_key = primary_keys.get(collection, "id")
                    removed = set(previous[collection]) - set(current[collection])
                    for key in removed:
                        session.execute(delete(model).where(getattr(model, primary_key) == key))
                for collection in save_order:
                    model = models[collection]
                    primary_key = primary_keys.get(collection, "id")
                    for key, row in current[collection].items():
                        old_row = previous[collection].get(key)
                        if old_row is None:
                            session.add(model(**row))
                            session.flush()
                            continue
                        changed = {
                            column: value
                            for column, value in row.items()
                            if _comparison_value(value) != _comparison_value(old_row.get(column))
                            and column != primary_key
                        }
                        if changed:
                            session.execute(
                                update(model)
                                .where(getattr(model, primary_key) == key)
                                .values(**changed)
                            )
                    session.flush()
        _saved_snapshot = deepcopy(current)
