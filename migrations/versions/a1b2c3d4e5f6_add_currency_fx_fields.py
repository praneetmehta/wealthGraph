"""add currency fx fields

Revision ID: a1b2c3d4e5f6
Revises: 5fff8c8db986
Create Date: 2026-05-20 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = '5fff8c8db986'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('transaction', schema=None) as batch_op:
        batch_op.add_column(sa.Column('purchase_currency', sa.VARCHAR(), nullable=True))
        batch_op.add_column(sa.Column('purchase_price', sa.FLOAT(), nullable=True))
        batch_op.add_column(sa.Column('fx_rate', sa.FLOAT(), nullable=True))
        batch_op.add_column(sa.Column('fx_date', sa.DATE(), nullable=True))

    with op.batch_alter_table('userprofile', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('display_currency', sa.VARCHAR(), nullable=False, server_default='USD')
        )


def downgrade() -> None:
    with op.batch_alter_table('userprofile', schema=None) as batch_op:
        batch_op.drop_column('display_currency')

    with op.batch_alter_table('transaction', schema=None) as batch_op:
        batch_op.drop_column('fx_date')
        batch_op.drop_column('fx_rate')
        batch_op.drop_column('purchase_price')
        batch_op.drop_column('purchase_currency')
