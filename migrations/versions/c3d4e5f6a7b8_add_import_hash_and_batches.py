"""add transaction import_hash and import batch tables

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-05-20 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

from migrations.idempotent import column_exists, index_exists, table_exists


revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not column_exists("transaction", "import_hash"):
        with op.batch_alter_table("transaction", schema=None) as batch_op:
            batch_op.add_column(sa.Column("import_hash", sa.String(), nullable=True))
            if not index_exists("transaction", "ix_transaction_import_hash"):
                batch_op.create_index(
                    "ix_transaction_import_hash", ["import_hash"], unique=False
                )

    if not table_exists("importbatch"):
        op.create_table(
            "importbatch",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("source", sa.String(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("undone_at", sa.DateTime(), nullable=True),
            sa.Column("summary_json", sqlite.JSON(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    if not index_exists("importbatch", "ix_importbatch_user_id"):
        op.create_index("ix_importbatch_user_id", "importbatch", ["user_id"], unique=False)

    if not table_exists("importbatchitem"):
        op.create_table(
            "importbatchitem",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("batch_id", sa.Integer(), nullable=False),
            sa.Column("row_number", sa.Integer(), nullable=True),
            sa.Column("action", sa.String(), nullable=False),
            sa.Column("asset_id", sa.Integer(), nullable=True),
            sa.Column("transaction_id", sa.Integer(), nullable=True),
            sa.Column("asset_created", sa.Boolean(), nullable=False),
            sa.Column("preview_json", sqlite.JSON(), nullable=False),
            sa.ForeignKeyConstraint(["batch_id"], ["importbatch.id"]),
            sa.ForeignKeyConstraint(["asset_id"], ["asset.id"]),
            sa.ForeignKeyConstraint(["transaction_id"], ["transaction.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    if not index_exists("importbatchitem", "ix_importbatchitem_batch_id"):
        op.create_index(
            "ix_importbatchitem_batch_id", "importbatchitem", ["batch_id"], unique=False
        )


def downgrade() -> None:
    if index_exists("importbatchitem", "ix_importbatchitem_batch_id"):
        op.drop_index("ix_importbatchitem_batch_id", table_name="importbatchitem")
    if table_exists("importbatchitem"):
        op.drop_table("importbatchitem")
    if index_exists("importbatch", "ix_importbatch_user_id"):
        op.drop_index("ix_importbatch_user_id", table_name="importbatch")
    if table_exists("importbatch"):
        op.drop_table("importbatch")
    if column_exists("transaction", "import_hash"):
        with op.batch_alter_table("transaction", schema=None) as batch_op:
            if index_exists("transaction", "ix_transaction_import_hash"):
                batch_op.drop_index("ix_transaction_import_hash")
            batch_op.drop_column("import_hash")
