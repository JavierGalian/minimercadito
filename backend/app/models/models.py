from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base


class UserModel(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint(
            "rol IN ('ADMIN', 'CAJERO', 'REPOSITOR')",
            name="ck_usuarios_rol_valido",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    rol: Mapped[str] = mapped_column(String(10), nullable=False)
    activo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    ventas: Mapped[list["Venta"]] = relationship(back_populates="usuario")
    movimientos_inventario: Mapped[list["InventoryMovementModel"]] = relationship(
        back_populates="usuario",
    )
    turnos_apertura: Mapped[list["CajaTurno"]] = relationship(
        back_populates="usuario_apertura",
        foreign_keys="CajaTurno.usuario_apertura_id",
    )
    turnos_cierre: Mapped[list["CajaTurno"]] = relationship(
        back_populates="usuario_cierre",
        foreign_keys="CajaTurno.usuario_cierre_id",
    )
    movimientos_caja: Mapped[list["MovimientoCaja"]] = relationship(
        back_populates="usuario",
    )


class Producto(Base):
    __tablename__ = "productos"
    __table_args__ = (
        CheckConstraint("stock_actual >= 0", name="ck_productos_stock_no_negativo"),
        CheckConstraint("precio > 0", name="ck_productos_precio_positivo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    codigo_barras: Mapped[str | None] = mapped_column(String(64), unique=True)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    stock_actual: Mapped[Decimal] = mapped_column(
        Numeric(12, 3),
        nullable=False,
        default=Decimal("0.000"),
    )
    es_pesable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    peso_por_barra_kg: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3),
        nullable=True,
    )
    activo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    detalles_venta: Mapped[list["DetalleVenta"]] = relationship(
        back_populates="producto",
    )
    movimientos_inventario: Mapped[list["InventoryMovementModel"]] = relationship(
        back_populates="producto",
    )


class Venta(Base):
    __tablename__ = "ventas"
    __table_args__ = (
        CheckConstraint("total >= 0", name="ck_ventas_total_no_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    turno_caja_id: Mapped[int | None] = mapped_column(
        ForeignKey("caja_turnos.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )

    detalles: Mapped[list["DetalleVenta"]] = relationship(
        back_populates="venta",
        cascade="all, delete-orphan",
        order_by="DetalleVenta.id",
    )
    usuario: Mapped[UserModel | None] = relationship(back_populates="ventas")
    turno_caja: Mapped["CajaTurno | None"] = relationship(back_populates="ventas")

    @property
    def cajero(self) -> str | None:
        return self.usuario.username if self.usuario is not None else None


class DetalleVenta(Base):
    __tablename__ = "detalle_venta"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="ck_detalle_venta_cantidad_positiva"),
        CheckConstraint(
            "precio_unitario > 0",
            name="ck_detalle_venta_precio_positivo",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    venta_id: Mapped[int] = mapped_column(
        ForeignKey("ventas.id", ondelete="CASCADE"),
        nullable=False,
    )
    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    cantidad: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    venta: Mapped[Venta] = relationship(back_populates="detalles")
    producto: Mapped[Producto] = relationship(back_populates="detalles_venta")

    @property
    def nombre_producto(self) -> str:
        return self.producto.nombre

    @property
    def es_pesable(self) -> bool:
        return self.producto.es_pesable

    @property
    def subtotal(self) -> Decimal:
        return (self.precio_unitario * self.cantidad).quantize(Decimal("0.01"))


class InventoryMovementModel(Base):
    __tablename__ = "movimientos_inventario"
    __table_args__ = (
        CheckConstraint(
            "change_type IN ('CREACION', 'ACTUALIZACION', 'REPOSICION', 'VENTA', 'BAJA')",
            name="ck_movimientos_inventario_tipo_valido",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    change_type: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity_changed: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    producto: Mapped[Producto] = relationship(
        back_populates="movimientos_inventario",
    )
    usuario: Mapped[UserModel] = relationship(
        back_populates="movimientos_inventario",
    )

    @property
    def product_name(self) -> str:
        return self.producto.nombre

    @property
    def username(self) -> str:
        return self.usuario.username


class CajaTurno(Base):
    __tablename__ = "caja_turnos"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('ABIERTO', 'CERRADO')",
            name="ck_caja_turnos_estado_valido",
        ),
        CheckConstraint(
            "monto_apertura >= 0",
            name="ck_caja_turnos_apertura_no_negativa",
        ),
        CheckConstraint(
            "monto_contado IS NULL OR monto_contado >= 0",
            name="ck_caja_turnos_contado_no_negativo",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_apertura_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    usuario_cierre_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    estado: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="ABIERTO",
        server_default="ABIERTO",
    )
    fecha_apertura: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    fecha_cierre: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    monto_apertura: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )
    monto_esperado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    monto_contado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    diferencia: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    usuario_apertura: Mapped[UserModel] = relationship(
        back_populates="turnos_apertura",
        foreign_keys=[usuario_apertura_id],
    )
    usuario_cierre: Mapped[UserModel | None] = relationship(
        back_populates="turnos_cierre",
        foreign_keys=[usuario_cierre_id],
    )
    ventas: Mapped[list[Venta]] = relationship(back_populates="turno_caja")
    movimientos: Mapped[list["MovimientoCaja"]] = relationship(
        back_populates="turno",
        order_by="MovimientoCaja.id",
    )

    @property
    def usuario_apertura_username(self) -> str:
        return self.usuario_apertura.username

    @property
    def usuario_cierre_username(self) -> str | None:
        return self.usuario_cierre.username if self.usuario_cierre else None


class MovimientoCaja(Base):
    __tablename__ = "movimientos_caja"
    __table_args__ = (
        CheckConstraint(
            "tipo IN ('APERTURA', 'INGRESO', 'EGRESO', 'VENTA', 'CIERRE')",
            name="ck_movimientos_caja_tipo_valido",
        ),
        CheckConstraint(
            "monto >= 0",
            name="ck_movimientos_caja_monto_no_negativo",
        ),
        CheckConstraint(
            "tipo IN ('APERTURA', 'CIERRE') OR monto > 0",
            name="ck_movimientos_caja_operacion_positiva",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    turno_id: Mapped[int] = mapped_column(
        ForeignKey("caja_turnos.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    venta_id: Mapped[int | None] = mapped_column(
        ForeignKey("ventas.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    concepto: Mapped[str | None] = mapped_column(String(200), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    turno: Mapped[CajaTurno] = relationship(back_populates="movimientos")
    usuario: Mapped[UserModel] = relationship(back_populates="movimientos_caja")
    venta: Mapped[Venta | None] = relationship()
