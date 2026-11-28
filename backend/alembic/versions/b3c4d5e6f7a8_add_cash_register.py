"""Add cash register shifts and cash movements.

Revision ID: b3c4d5e6f7a8
Revises: a8c9d0e1f2b3
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b3c4d5e6f7a8"
down_revision: Union[str, None] = "a8c9d0e1f2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "caja_turnos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_apertura_id", sa.Integer(), nullable=False),
        sa.Column("usuario_cierre_id", sa.Integer(), nullable=True),
        sa.Column("estado", sa.String(length=10), server_default="ABIERTO", nullable=False),
        sa.Column("fecha_apertura", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("fecha_cierre", sa.DateTime(timezone=True), nullable=True),
        sa.Column("monto_apertura", sa.Numeric(12, 2), nullable=False),
        sa.Column("monto_esperado", sa.Numeric(12, 2), nullable=True),
        sa.Column("monto_contado", sa.Numeric(12, 2), nullable=True),
        sa.Column("diferencia", sa.Numeric(12, 2), nullable=True),
        sa.CheckConstraint(
            "estado IN ('ABIERTO', 'CERRADO')",
            name="ck_caja_turnos_estado_valido",
        ),
        sa.CheckConstraint(
            "monto_apertura >= 0",
            name="ck_caja_turnos_apertura_no_negativa",
        ),
        sa.CheckConstraint(
            "monto_contado IS NULL OR monto_contado >= 0",
            name="ck_caja_turnos_contado_no_negativo",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_apertura_id"],
            ["usuarios.id"],
            name="fk_caja_turnos_apertura_usuario",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_cierre_id"],
            ["usuarios.id"],
            name="fk_caja_turnos_cierre_usuario",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_caja_turnos_usuario_apertura_id",
        "caja_turnos",
        ["usuario_apertura_id"],
    )
    op.create_index(
        "ix_caja_turnos_usuario_cierre_id",
        "caja_turnos",
        ["usuario_cierre_id"],
    )

    with op.batch_alter_table("ventas") as batch_op:
        batch_op.add_column(sa.Column("turno_caja_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_ventas_turno_caja_id_caja_turnos",
            "caja_turnos",
            ["turno_caja_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index("ix_ventas_turno_caja_id", ["turno_caja_id"])

    op.create_table(
        "movimientos_caja",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("turno_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("venta_id", sa.Integer(), nullable=True),
        sa.Column("tipo", sa.String(length=10), nullable=False),
        sa.Column("monto", sa.Numeric(12, 2), nullable=False),
        sa.Column("concepto", sa.String(length=200), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "tipo IN ('APERTURA', 'INGRESO', 'EGRESO', 'VENTA', 'CIERRE')",
            name="ck_movimientos_caja_tipo_valido",
        ),
        sa.CheckConstraint(
            "monto >= 0",
            name="ck_movimientos_caja_monto_no_negativo",
        ),
        sa.CheckConstraint(
            "tipo IN ('APERTURA', 'CIERRE') OR monto > 0",
            name="ck_movimientos_caja_operacion_positiva",
        ),
        sa.ForeignKeyConstraint(
            ["turno_id"],
            ["caja_turnos.id"],
            name="fk_movimientos_caja_turno_id_caja_turnos",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name="fk_movimientos_caja_usuario_id_usuarios",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["venta_id"],
            ["ventas.id"],
            name="fk_movimientos_caja_venta_id_ventas",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_movimientos_caja_turno_id", "movimientos_caja", ["turno_id"])
    op.create_index("ix_movimientos_caja_usuario_id", "movimientos_caja", ["usuario_id"])
    op.create_index("ix_movimientos_caja_venta_id", "movimientos_caja", ["venta_id"])


def downgrade() -> None:
    op.drop_index("ix_movimientos_caja_venta_id", table_name="movimientos_caja")
    op.drop_index("ix_movimientos_caja_usuario_id", table_name="movimientos_caja")
    op.drop_index("ix_movimientos_caja_turno_id", table_name="movimientos_caja")
    op.drop_table("movimientos_caja")

    with op.batch_alter_table("ventas") as batch_op:
        batch_op.drop_index("ix_ventas_turno_caja_id")
        batch_op.drop_constraint(
            "fk_ventas_turno_caja_id_caja_turnos",
            type_="foreignkey",
        )
        batch_op.drop_column("turno_caja_id")

    op.drop_index("ix_caja_turnos_usuario_cierre_id", table_name="caja_turnos")
    op.drop_index("ix_caja_turnos_usuario_apertura_id", table_name="caja_turnos")
    op.drop_table("caja_turnos")
