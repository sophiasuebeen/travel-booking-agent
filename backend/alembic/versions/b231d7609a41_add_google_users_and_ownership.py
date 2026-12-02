"""Add Google accounts and nullable plan/conversation ownership.

Revision ID: b231d7609a41
Revises: 79b6077650aa
"""
from alembic import op
import sqlalchemy as sa

revision = "b231d7609a41"
down_revision = "79b6077650aa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("google_sub", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("picture", sa.String(2048), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("google_sub"),
    )
    op.create_table(
        "conversation_sessions",
        sa.Column("session_id", sa.String(128), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("session_id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index("ix_conversation_sessions_user_id", "conversation_sessions", ["user_id"])
    with op.batch_alter_table("plans") as batch:
        batch.add_column(sa.Column("user_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key("fk_plans_user_id_users", "users", ["user_id"], ["id"])
        batch.create_index("ix_plans_user_id", ["user_id"])


def downgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.drop_index("ix_plans_user_id")
        batch.drop_constraint("fk_plans_user_id_users", type_="foreignkey")
        batch.drop_column("user_id")
    op.drop_index("ix_conversation_sessions_user_id", table_name="conversation_sessions")
    op.drop_table("conversation_sessions")
    op.drop_table("users")
