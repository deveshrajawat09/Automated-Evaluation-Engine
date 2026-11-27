"""Add relational team memberships, evaluations, and submission relationships."""

from alembic import op
import sqlalchemy as sa

revision = "005_normalize_members_eval"
down_revision = "004_add_platform_settings"
branch_labels = None
depends_on = None


def _ensure_foreign_key(table: str, name: str, target: str, local_column: str, remote_column: str, ondelete: str) -> None:
    inspector = sa.inspect(op.get_bind())
    if any(
        foreign_key.get("referred_table") == target
        and foreign_key.get("constrained_columns") == [local_column]
        for foreign_key in inspector.get_foreign_keys(table)
    ):
        return
    if inspector.bind.dialect.name == "sqlite":
        with op.batch_alter_table(table) as batch:
            batch.create_foreign_key(name, target, [local_column], [remote_column], ondelete=ondelete)
    else:
        op.create_foreign_key(name, table, target, [local_column], [remote_column], ondelete=ondelete)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "submitted_at" not in {column["name"] for column in inspector.get_columns("submissions")}:
        op.add_column(
            "submissions",
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    existing_tables = set(inspector.get_table_names())
    if "team_members" not in existing_tables:
        op.create_table(
            "team_members",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column("team_id", sa.String(length=80), sa.ForeignKey("teams.id", ondelete="CASCADE"), nullable=False),
            sa.Column("student_id", sa.String(length=80), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.UniqueConstraint("team_id", "student_id", name="uq_team_student"),
        )
        op.create_index("ix_team_members_team_id", "team_members", ["team_id"])
        op.create_index("ix_team_members_student_id", "team_members", ["student_id"])
    if "evaluations" not in existing_tables:
        op.create_table(
            "evaluations",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column("submission_id", sa.String(length=80), sa.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False),
            sa.Column("judge_id", sa.String(length=80), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("score", sa.Float(), nullable=False),
            sa.Column("feedback", sa.String(length=2000), nullable=False),
            sa.Column("criteria", sa.JSON(), nullable=False),
            sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_evaluations_submission_id", "evaluations", ["submission_id"])
        op.create_index("ix_evaluations_judge_id", "evaluations", ["judge_id"])

    audit_actor = next(column for column in inspector.get_columns("audit_logs") if column["name"] == "actor_id")
    if not audit_actor["nullable"]:
        with op.batch_alter_table("audit_logs") as batch:
            batch.alter_column("actor_id", existing_type=sa.String(length=80), nullable=True)
    _ensure_foreign_key("teams", "fk_teams_hackathon_id_hackathons", "hackathons", "hackathon_id", "id", "CASCADE")
    _ensure_foreign_key("teams", "fk_teams_leader_id_users", "users", "leader_id", "id", "CASCADE")
    _ensure_foreign_key("submissions", "fk_submissions_team_id_teams", "teams", "team_id", "id", "CASCADE")
    _ensure_foreign_key("submissions", "fk_submissions_hackathon_id_hackathons", "hackathons", "hackathon_id", "id", "CASCADE")
    _ensure_foreign_key("uploads", "fk_uploads_owner_id_users", "users", "owner_id", "id", "CASCADE")
    _ensure_foreign_key("audit_logs", "fk_audit_logs_actor_id_users", "users", "actor_id", "id", "SET NULL")


def downgrade() -> None:
    for table, constraint in (
        ("audit_logs", "fk_audit_logs_actor_id_users"),
        ("uploads", "fk_uploads_owner_id_users"),
        ("submissions", "fk_submissions_hackathon_id_hackathons"),
        ("submissions", "fk_submissions_team_id_teams"),
        ("teams", "fk_teams_leader_id_users"),
        ("teams", "fk_teams_hackathon_id_hackathons"),
    ):
        op.drop_constraint(constraint, table, type_="foreignkey")
    op.drop_index("ix_evaluations_judge_id", table_name="evaluations")
    op.drop_index("ix_evaluations_submission_id", table_name="evaluations")
    op.drop_table("evaluations")
    op.drop_index("ix_team_members_student_id", table_name="team_members")
    op.drop_index("ix_team_members_team_id", table_name="team_members")
    op.drop_table("team_members")
    op.drop_column("submissions", "submitted_at")
