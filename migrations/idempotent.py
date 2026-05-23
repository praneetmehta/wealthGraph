"""Helpers for migrations on databases that may already have schema from SQLModel."""

from alembic import op
import sqlalchemy as sa


def column_exists(table: str, column: str) -> bool:
    """Return True if ``table`` has a column named ``column``."""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(c["name"] == column for c in insp.get_columns(table))


def table_exists(table: str) -> bool:
    """Return True if ``table`` exists."""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return insp.has_table(table)


def index_exists(table: str, index: str) -> bool:
    """Return True if ``index`` exists on ``table``."""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(i["name"] == index for i in insp.get_indexes(table))
