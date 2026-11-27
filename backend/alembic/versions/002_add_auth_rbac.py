"""Add user status, hackathon ownership, sessions, and judge assignments."""

from alembic import op
import sqlalchemy as sa

revision = "002_add_auth_rbac"
down_revision = "001_create_relational_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    hackathon_columns = {column["name"] for column in inspector.get_columns("hackathons")}
    if "is_active" not in user_columns:
        op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    if "created_at" not in user_columns:
        op.add_column("users", sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    if "updated_at" not in user_columns:
        op.add_column("users", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    if "host_admin_id" not in hackathon_columns:
        op.add_column("hackathons", sa.Column("host_admin_id", sa.String(length=80), nullable=True))
    if not any(index["name"] == "ix_hackathons_host_admin_id" for index in inspector.get_indexes("hackathons")):
        op.create_index("ix_hackathons_host_admin_id", "hackathons", ["host_admin_id"])
    if not any(
        foreign_key.get("referred_table") == "users"
        and foreign_key.get("constrained_columns") == ["host_admin_id"]
        for foreign_key in inspector.get_foreign_keys("hackathons")
    ):
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("hackathons") as batch:
                batch.create_foreign_key(
                    "fk_hackathons_host_admin_id_users",
                    "users",
                    ["host_admin_id"],
                    ["id"],
                    ondelete="SET NULL",
                )
        else:
            op.create_foreign_key(
                "fk_hackathons_host_admin_id_users",
                "hackathons",
                "users",
                ["host_admin_id"],
                ["id"],
                ondelete="SET NULL",
            )
    existing_tables = set(inspector.get_table_names())
    if "refresh_sessions" not in existing_tables:
        op.create_table(
            "refresh_sessions",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column("user_id", sa.String(length=80), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("refresh_token_hash", sa.String(length=64), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("remember_me", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
        op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"])
        op.create_index("ix_refresh_sessions_refresh_token_hash", "refresh_sessions", ["refresh_token_hash"])
        op.create_index("ix_refresh_sessions_expires_at", "refresh_sessions", ["expires_at"])
    if "judge_assignments" not in existing_tables:
        op.create_table(
            "judge_assignments",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column("judge_id", sa.String(length=80), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("hackathon_id", sa.String(length=80), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False),
            sa.UniqueConstraint("judge_id", "hackathon_id", name="uq_judge_hackathon"),
        )
        op.create_index("ix_judge_assignments_judge_id", "judge_assignments", ["judge_id"])
        op.create_index("ix_judge_assignments_hackathon_id", "judge_assignments", ["hackathon_id"])


def downgrade() -> None:
    op.drop_index("ix_judge_assignments_hackathon_id", table_name="judge_assignments")
    op.drop_index("ix_judge_assignments_judge_id", table_name="judge_assignments")
    op.drop_table("judge_assignments")
    op.drop_index("ix_refresh_sessions_expires_at", table_name="refresh_sessions")
    op.drop_index("ix_refresh_sessions_refresh_token_hash", table_name="refresh_sessions")
    op.drop_index("ix_refresh_sessions_user_id", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")
    op.drop_constraint("fk_hackathons_host_admin_id_users", "hackathons", type_="foreignkey")
    op.drop_index("ix_hackathons_host_admin_id", table_name="hackathons")
    op.drop_column("hackathons", "host_admin_id")
    op.drop_column("users", "updated_at")
    op.drop_column("users", "created_at")
    op.drop_column("users", "is_active")
