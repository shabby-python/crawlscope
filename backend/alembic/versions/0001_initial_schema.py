"""Initial schema — all 20 tables.

Revision ID: 0001
Revises:
Create Date: 2026-07-28

This migration is generated from `Base.metadata` directly (`create_all`/`drop_all`)
rather than via `alembic revision --autogenerate`, because autogenerate needs a
live database connection to diff against and none was reachable while this
project was built (see docs/known-limitations.md). Functionally this is
equivalent for a from-empty database: every table, column, index, and FK in
`app/models/*.py` is created. Once this has run against a real Postgres once,
switch back to normal `alembic revision --autogenerate -m "..."` for all
future schema changes — don't keep using this pattern going forward, since it
loses the per-change reviewable diff that's the point of migrations.
"""
from typing import Sequence, Union

from alembic import op

from app.database import Base
from app import models  # noqa: F401 — registers all models on Base.metadata

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
