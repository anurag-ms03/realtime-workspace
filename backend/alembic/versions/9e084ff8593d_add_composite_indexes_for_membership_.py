"""add composite indexes for membership and task lookups

Revision ID: 9e084ff8593d
Revises: aa70f681787a
Create Date: 2026-09-13 20:49:36.830454

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9e084ff8593d'
down_revision: Union[str, Sequence[str], None] = 'aa70f681787a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_workspace_members_workspace_user",
        "workspace_members",
        ["workspace_id", "user_id"],
        unique=True,
    )
    op.create_index(
        "ix_tasks_project_status",
        "tasks",
        ["project_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_tasks_project_status", table_name="tasks")
    op.drop_index("ix_workspace_members_workspace_user", table_name="workspace_members")