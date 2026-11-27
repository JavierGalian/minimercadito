"""Add the reference weight for weighable product bars.

Revision ID: a8c9d0e1f2b3
Revises: f7b8c9d0e1a2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a8c9d0e1f2b3"
down_revision: Union[str, None] = "f7b8c9d0e1a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("productos") as batch_op:
        batch_op.add_column(
            sa.Column("peso_por_barra_kg", sa.Numeric(12, 3), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("productos") as batch_op:
        batch_op.drop_column("peso_por_barra_kg")
