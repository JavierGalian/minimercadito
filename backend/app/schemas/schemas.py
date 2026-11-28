from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _resolve_product_stock(
    stock_actual: Decimal | None,
    es_pesable: bool,
    peso_por_barra_kg: Decimal | None,
    cantidad_barras: Decimal | None,
    *,
    require_stock: bool,
) -> Decimal:
    if not es_pesable:
        if peso_por_barra_kg is not None or cantidad_barras is not None:
            raise ValueError(
                "El peso por barra y la cantidad de barras solo aplican a productos pesables."
            )
        if stock_actual is None:
            if require_stock:
                raise ValueError("Indica el stock total del producto.")
            return Decimal("0")
        if stock_actual != stock_actual.to_integral_value():
            raise ValueError("Los productos por unidad requieren un stock entero.")
        return stock_actual

    if cantidad_barras is not None:
        if peso_por_barra_kg is None:
            raise ValueError(
                "Indica el peso por barra para calcular el stock por cantidad de barras."
            )
        total_calculado = (cantidad_barras * peso_por_barra_kg).quantize(Decimal("0.001"))
        if stock_actual is not None and stock_actual != total_calculado:
            raise ValueError(
                "El stock total no coincide con cantidad de barras por peso por barra."
            )
        return total_calculado

    if stock_actual is None:
        if require_stock:
            raise ValueError("Indica el stock total o la cantidad de barras.")
        return Decimal("0")
    return stock_actual


class ProductoCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    descripcion: str | None = None
    codigo_barras: str | None = Field(default=None, min_length=1, max_length=64)
    precio: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    stock_actual: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=3,
    )
    es_pesable: bool = False
    peso_por_barra_kg: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=3,
    )
    cantidad_barras: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=3,
    )

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @model_validator(mode="after")
    def validate_stock_unit(self) -> "ProductoCreate":
        if (
            self.cantidad_barras is not None
            and self.cantidad_barras != self.cantidad_barras.to_integral_value()
        ):
            raise ValueError("La cantidad de barras debe ser un número entero.")
        self.stock_actual = _resolve_product_stock(
            self.stock_actual,
            self.es_pesable,
            self.peso_por_barra_kg,
            self.cantidad_barras,
            require_stock=False,
        )
        return self


class ProductoStockUpdate(BaseModel):
    stock_actual: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=3,
    )
    peso_por_barra_kg: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=3,
    )
    cantidad_barras: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=3,
    )

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_bar_quantity(self) -> "ProductoStockUpdate":
        if self.stock_actual is None and self.cantidad_barras is None:
            raise ValueError("Indica el stock total o la cantidad de barras.")
        if (
            self.cantidad_barras is not None
            and self.cantidad_barras != self.cantidad_barras.to_integral_value()
        ):
            raise ValueError("La cantidad de barras debe ser un número entero.")
        if self.cantidad_barras is not None and self.peso_por_barra_kg is None:
            raise ValueError(
                "Indica el peso por barra para calcular el stock por cantidad de barras."
            )
        if self.cantidad_barras is not None and self.stock_actual is not None:
            total_calculado = (
                self.cantidad_barras * self.peso_por_barra_kg
            ).quantize(Decimal("0.001"))
            if self.stock_actual != total_calculado:
                raise ValueError(
                    "El stock total no coincide con cantidad de barras por peso por barra."
                )
        return self


class ProductoUpdate(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    descripcion: str | None
    codigo_barras: str | None = Field(min_length=1, max_length=64)
    precio: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    stock_actual: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=3,
    )
    es_pesable: bool
    peso_por_barra_kg: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=3,
    )
    cantidad_barras: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=3,
    )

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @model_validator(mode="after")
    def validate_stock_unit(self) -> "ProductoUpdate":
        if (
            self.cantidad_barras is not None
            and self.cantidad_barras != self.cantidad_barras.to_integral_value()
        ):
            raise ValueError("La cantidad de barras debe ser un número entero.")
        self.stock_actual = _resolve_product_stock(
            self.stock_actual,
            self.es_pesable,
            self.peso_por_barra_kg,
            self.cantidad_barras,
            require_stock=True,
        )
        return self


class ProductoResponse(BaseModel):
    id: int
    nombre: str
    descripcion: str | None
    codigo_barras: str | None
    precio: Decimal
    stock_actual: Decimal
    es_pesable: bool
    peso_por_barra_kg: Decimal | None
    activo: bool
    creado_en: datetime
    creado_por_id: int | None = None
    creado_por: str | None = None
    actualizado_en: datetime | None = None
    actualizado_por_id: int | None = None
    actualizado_por: str | None = None

    model_config = ConfigDict(from_attributes=True)


class DetalleVentaCreate(BaseModel):
    producto_id: int = Field(gt=0)
    cantidad: Decimal = Field(gt=0, max_digits=12, decimal_places=3)

    model_config = ConfigDict(extra="forbid")


class VentaCreate(BaseModel):
    detalles: list[DetalleVentaCreate] = Field(min_length=1)

    model_config = ConfigDict(extra="forbid")


class DetalleVentaResponse(BaseModel):
    id: int
    venta_id: int
    producto_id: int
    cantidad: Decimal
    precio_unitario: Decimal

    model_config = ConfigDict(from_attributes=True)


class VentaResponse(BaseModel):
    id: int
    fecha: datetime
    total: Decimal
    turno_caja_id: int | None
    detalles: list[DetalleVentaResponse]

    model_config = ConfigDict(from_attributes=True)


class DetalleVentaHistorialResponse(BaseModel):
    nombre_producto: str
    cantidad: Decimal
    es_pesable: bool
    subtotal: Decimal

    model_config = ConfigDict(from_attributes=True)


class VentaHistorialResponse(BaseModel):
    id: int
    fecha: datetime
    total: Decimal
    cajero: str | None
    detalles: list[DetalleVentaHistorialResponse]

    model_config = ConfigDict(from_attributes=True)


class AperturaCajaCreate(BaseModel):
    monto_apertura: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    model_config = ConfigDict(extra="forbid")


class MovimientoCajaCreate(BaseModel):
    tipo: Literal["INGRESO", "EGRESO"]
    monto: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    concepto: str | None = Field(default=None, max_length=200)

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class CierreCajaCreate(BaseModel):
    monto_contado: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    model_config = ConfigDict(extra="forbid")


class MovimientoCajaResponse(BaseModel):
    id: int
    turno_id: int
    usuario_id: int
    venta_id: int | None
    tipo: Literal["APERTURA", "INGRESO", "EGRESO", "VENTA", "CIERRE"]
    monto: Decimal
    concepto: str | None
    creado_en: datetime

    model_config = ConfigDict(from_attributes=True)


class CajaTurnoResponse(BaseModel):
    id: int
    usuario_apertura_id: int
    usuario_apertura_username: str
    usuario_cierre_id: int | None
    usuario_cierre_username: str | None
    estado: Literal["ABIERTO", "CERRADO"]
    fecha_apertura: datetime
    fecha_cierre: datetime | None
    monto_apertura: Decimal
    monto_esperado: Decimal | None
    monto_contado: Decimal | None
    diferencia: Decimal | None
    movimientos: list[MovimientoCajaResponse]

    model_config = ConfigDict(from_attributes=True)


class ReporteVentasMensual(BaseModel):
    anio: int
    mes: int
    total: Decimal
    cantidad_ventas: int


class ReporteVentasPorMes(BaseModel):
    mes: int
    total: Decimal
    cantidad_ventas: int


class ReporteVentasAnual(BaseModel):
    anio: int
    meses: list[ReporteVentasPorMes]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=72)
    rol: Literal["ADMIN", "CAJERO", "REPOSITOR"]

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, password: str) -> str:
        if len(password.encode("utf-8")) > 72:
            raise ValueError("La contraseña no puede superar 72 bytes en UTF-8.")
        return password


class UserUpdate(BaseModel):
    username: str | None = Field(
        default=None,
        min_length=3,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    )
    password: str | None = Field(default=None, min_length=12, max_length=72)
    rol: Literal["ADMIN", "CAJERO", "REPOSITOR"] | None = None

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @model_validator(mode="after")
    def validate_changes(self) -> "UserUpdate":
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo para actualizar.")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Los campos enviados no pueden ser nulos.")
        if self.password is not None and len(self.password.encode("utf-8")) > 72:
            raise ValueError("La contraseña no puede superar 72 bytes en UTF-8.")
        return self


class UserResponse(BaseModel):
    id: int
    username: str
    rol: Literal["ADMIN", "CAJERO", "REPOSITOR"]
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class UserLogin(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    rol: Literal["ADMIN", "CAJERO", "REPOSITOR"]


class InventoryMovementResponse(BaseModel):
    id: int
    product_id: int
    user_id: int
    change_type: Literal[
        "CREACION",
        "ACTUALIZACION",
        "REPOSICION",
        "VENTA",
        "BAJA",
    ]
    quantity_changed: Decimal
    created_at: datetime
    product_name: str
    username: str

    model_config = ConfigDict(from_attributes=True)
