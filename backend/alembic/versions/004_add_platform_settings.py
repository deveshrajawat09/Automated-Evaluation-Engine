"""Persist platform-level settings."""

from alembic import op
import sqlalchemy as sa

revision = "004_add_platform_settings"
down_revision = "003_add_password_resets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "platform_settings" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "platform_settings",
            sa.Column("key", sa.String(length=100), primary_key=True),
            sa.Column("value", sa.JSON(), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("platform_settings")
