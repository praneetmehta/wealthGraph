"""add corporate action table

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-05-21 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

from migrations.idempotent import index_exists, table_exists


revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not table_exists("corporateaction"):
        op.create_table(
            "corporateaction",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("asset_id", sa.Integer(), nullable=False),
            sa.Column("action_type", sa.String(), nullable=False),
            sa.Column("effective_at", sa.DateTime(), nullable=False),
            sa.Column("ratio_numerator", sa.Float(), nullable=False),
            sa.Column("ratio_denominator", sa.Float(), nullable=False),
            sa.Column("ticker", sa.String(), nullable=False),
            sa.Column("source", sa.String(), nullable=False),
            sa.Column("external_id", sa.String(), nullable=True),
            sa.Column("note", sa.String(), nullable=True),
            sa.Column("undo_json", sqlite.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("undone_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["asset_id"], ["asset.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    if not index_exists("corporateaction", "ix_corporateaction_user_id"):
        op.create_index("ix_corporateaction_user_id", "corporateaction", ["user_id"], unique=False)
    if not index_exists("corporateaction", "ix_corporateaction_asset_id"):
        op.create_index("ix_corporateaction_asset_id", "corporateaction", ["asset_id"], unique=False)
    if not index_exists("corporateaction", "ix_corporateaction_external_id"):
        op.create_index("ix_corporateaction_external_id", "corporateaction", ["external_id"], unique=False)


def downgrade() -> None:
    if table_exists("corporateaction"):
        if index_exists("corporateaction", "ix_corporateaction_external_id"):
            op.drop_index("ix_corporateaction_external_id", table_name="corporateaction")
        if index_exists("corporateaction", "ix_corporateaction_asset_id"):
            op.drop_index("ix_corporateaction_asset_id", table_name="corporateaction")
        if index_exists("corporateaction", "ix_corporateaction_user_id"):
            op.drop_index("ix_corporateaction_user_id", table_name="corporateaction")
        op.drop_table("corporateaction")
