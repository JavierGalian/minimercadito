"""Support weighable products and fractional quantities.

Revision ID: f7b8c9d0e1a2
Revises: e4a7c2d91f60
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f7b8c9d0e1a2"
down_revision: Union[str, None] = "e4a7c2d91f60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("productos") as batch_op:
        batch_op.add_column(
            sa.Column(
                "es_pesable",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )
        batch_op.alter_column(
            "stock_actual",
            existing_type=sa.Integer(),
            type_=sa.Numeric(12, 3),
            existing_nullable=False,
        )

    with op.batch_alter_table("detalle_venta") as batch_op:
        batch_op.alter_column(
            "cantidad",
            existing_type=sa.Integer(),
            type_=sa.Numeric(12, 3),
            existing_nullable=False,
        )

    with op.batch_alter_table("movimientos_inventario") as batch_op:
        batch_op.alter_column(
            "quantity_changed",
            existing_type=sa.Integer(),
            type_=sa.Numeric(12, 3),
            existing_nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("movimientos_inventario") as batch_op:
        batch_op.alter_column(
            "quantity_changed",
            existing_type=sa.Numeric(12, 3),
            type_=sa.Integer(),
            existing_nullable=False,
        )

    with op.batch_alter_table("detalle_venta") as batch_op:
        batch_op.alter_column(
            "cantidad",
            existing_type=sa.Numeric(12, 3),
            type_=sa.Integer(),
            existing_nullable=False,
        )

    with op.batch_alter_table("productos") as batch_op:
        batch_op.alter_column(
            "stock_actual",
            existing_type=sa.Numeric(12, 3),
            type_=sa.Integer(),
            existing_nullable=False,
        )
        batch_op.drop_column("es_pesable")
