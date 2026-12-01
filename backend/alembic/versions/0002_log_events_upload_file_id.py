"""Link each log event to the file it was parsed from.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-01

Lets a single uploaded file be removed together with its log events
(ON DELETE CASCADE). Nullable because events parsed before this migration
only know their upload batch. Written with IF NOT EXISTS because 0001 builds
the schema from the current models, so on a fresh database the column and
index already exist by the time this runs.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE log_events ADD COLUMN IF NOT EXISTS upload_file_id UUID "
        "REFERENCES upload_files(id) ON DELETE CASCADE"
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_log_events_upload_file_id ON log_events (upload_file_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_log_events_upload_file_id")
    op.execute("ALTER TABLE log_events DROP COLUMN IF EXISTS upload_file_id")
