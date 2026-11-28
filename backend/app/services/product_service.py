from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..core.exceptions import ApplicationError, ConflictError, InvalidQuantityError
from ..models.models import InventoryMovementModel, Producto, UserModel
from ..repositories.product_repo import ProductRepository
from ..schemas.schemas import (
    ProductoCreate,
    ProductoResponse,
    ProductoStockUpdate,
    ProductoUpdate,
)


class ProductService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)

    def list_products(self) -> list[ProductoResponse]:
        return self._with_audit(self.product_repo.get_all())

    def get_by_barcode(self, codigo_barras: str) -> ProductoResponse:
        producto = self.product_repo.get_by_barcode(codigo_barras)
        return self._with_audit([producto])[0]

    def create_product(
        self,
        datos: ProductoCreate,
        user_id: int,
    ) -> ProductoResponse:
        stock, peso_por_barra = self._resolve_stock(
            stock_actual=datos.stock_actual,
            es_pesable=datos.es_pesable,
            peso_por_barra_kg=datos.peso_por_barra_kg,
            cantidad_barras=datos.cantidad_barras,
        )
        producto_data = datos.model_dump(exclude={"cantidad_barras"})
        producto_data.update(
            stock_actual=stock,
            peso_por_barra_kg=peso_por_barra,
        )
        producto = Producto(**producto_data)
        try:
            self.product_repo.create(producto)
            self.db.add(
                InventoryMovementModel(
                    product_id=producto.id,
                    user_id=user_id,
                    change_type="CREACION",
                    quantity_changed=producto.stock_actual,
                )
            )
            self.db.commit()
            self.db.refresh(producto)
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "No se pudo crear el producto por un conflicto de datos."
            ) from exc
        except (ApplicationError, SQLAlchemyError):
            self.db.rollback()
            raise
        return self._with_audit([producto])[0]

    def update_product(
        self,
        product_id: int,
        datos: ProductoUpdate,
        user_id: int,
    ) -> ProductoResponse:
        try:
            producto = self.product_repo.get_by_id_for_update(product_id)
            peso_por_barra_input = (
                datos.peso_por_barra_kg
                if "peso_por_barra_kg" in datos.model_fields_set
                else producto.peso_por_barra_kg
            )
            stock, peso_por_barra = self._resolve_stock(
                stock_actual=datos.stock_actual,
                es_pesable=datos.es_pesable,
                peso_por_barra_kg=peso_por_barra_input,
                cantidad_barras=datos.cantidad_barras,
            )
            if (
                datos.codigo_barras
                and datos.codigo_barras != producto.codigo_barras
                and self.product_repo.find_by_barcode(datos.codigo_barras) is not None
            ):
                raise ConflictError(
                    "Ya existe un producto con ese código de barras."
                )

            stock_anterior = producto.stock_actual
            for campo, valor in datos.model_dump(
                exclude={"cantidad_barras", "stock_actual", "peso_por_barra_kg"},
            ).items():
                setattr(producto, campo, valor)
            producto.stock_actual = stock
            producto.peso_por_barra_kg = peso_por_barra
            self.db.flush()

            diferencia_stock = producto.stock_actual - stock_anterior
            self.db.add(
                InventoryMovementModel(
                    product_id=producto.id,
                    user_id=user_id,
                    change_type=(
                        "REPOSICION"
                        if diferencia_stock > 0
                        else "ACTUALIZACION"
                    ),
                    quantity_changed=diferencia_stock,
                )
            )
            self.db.commit()
            self.db.refresh(producto)
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "No se pudo actualizar el producto por un conflicto de datos."
            ) from exc
        except (ApplicationError, SQLAlchemyError):
            self.db.rollback()
            raise
        return self._with_audit([producto])[0]

    def update_stock(
        self,
        product_id: int,
        datos: ProductoStockUpdate,
        user_id: int,
    ) -> ProductoResponse:
        try:
            producto = self.product_repo.get_by_id_for_update(product_id)
            peso_por_barra = (
                datos.peso_por_barra_kg
                if datos.peso_por_barra_kg is not None
                else producto.peso_por_barra_kg
            )
            nuevo_stock, nuevo_peso_por_barra = self._resolve_stock(
                stock_actual=datos.stock_actual,
                es_pesable=producto.es_pesable,
                peso_por_barra_kg=peso_por_barra,
                cantidad_barras=datos.cantidad_barras,
            )
            diferencia = nuevo_stock - producto.stock_actual
            producto.stock_actual = nuevo_stock
            if datos.peso_por_barra_kg is not None:
                producto.peso_por_barra_kg = nuevo_peso_por_barra
            self.db.add(
                InventoryMovementModel(
                    product_id=producto.id,
                    user_id=user_id,
                    change_type=(
                        "REPOSICION" if diferencia > 0 else "ACTUALIZACION"
                    ),
                    quantity_changed=diferencia,
                )
            )
            self.db.commit()
            self.db.refresh(producto)
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "No se pudo actualizar el stock por un conflicto de datos."
            ) from exc
        except (ApplicationError, SQLAlchemyError):
            self.db.rollback()
            raise
        return self._with_audit([producto])[0]

    def deactivate_product(self, product_id: int, user_id: int) -> None:
        try:
            producto = self.product_repo.get_by_id_for_update(product_id)
            producto.activo = False
            self.db.add(
                InventoryMovementModel(
                    product_id=producto.id,
                    user_id=user_id,
                    change_type="BAJA",
                    quantity_changed=Decimal("0"),
                )
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "No se pudo dar de baja el producto por un conflicto de datos."
            ) from exc
        except (ApplicationError, SQLAlchemyError):
            self.db.rollback()
            raise

    def _with_audit(self, productos: list[Producto]) -> list[ProductoResponse]:
        if not productos:
            return []

        product_ids = [producto.id for producto in productos]
        creation_rows = self.db.execute(
            select(
                InventoryMovementModel.product_id,
                InventoryMovementModel.user_id,
                UserModel.username,
            )
            .join(UserModel, UserModel.id == InventoryMovementModel.user_id)
            .where(
                InventoryMovementModel.product_id.in_(product_ids),
                InventoryMovementModel.change_type == "CREACION",
            )
            .order_by(
                InventoryMovementModel.created_at,
                InventoryMovementModel.id,
            )
        ).all()
        creators: dict[int, tuple[int, str]] = {}
        for row in creation_rows:
            creators.setdefault(row.product_id, (row.user_id, row.username))

        ranked_updates = (
            select(
                InventoryMovementModel.product_id.label("product_id"),
                InventoryMovementModel.user_id.label("user_id"),
                InventoryMovementModel.created_at.label("created_at"),
                UserModel.username.label("username"),
                func.row_number()
                .over(
                    partition_by=InventoryMovementModel.product_id,
                    order_by=(
                        InventoryMovementModel.created_at.desc(),
                        InventoryMovementModel.id.desc(),
                    ),
                )
                .label("position"),
            )
            .join(UserModel, UserModel.id == InventoryMovementModel.user_id)
            .where(
                InventoryMovementModel.product_id.in_(product_ids),
                InventoryMovementModel.change_type != "CREACION",
            )
            .subquery()
        )
        update_rows = self.db.execute(
            select(ranked_updates).where(ranked_updates.c.position == 1),
        ).all()
        latest_updates = {row.product_id: row for row in update_rows}

        responses: list[ProductoResponse] = []
        for producto in productos:
            creator = creators.get(producto.id)
            update = latest_updates.get(producto.id)
            response_data = ProductoResponse.model_validate(producto).model_dump()
            response_data.update(
                creado_por_id=creator[0] if creator else None,
                creado_por=creator[1] if creator else None,
                actualizado_en=update.created_at if update else None,
                actualizado_por_id=update.user_id if update else None,
                actualizado_por=update.username if update else None,
            )
            responses.append(ProductoResponse.model_validate(response_data))
        return responses

    @staticmethod
    def _resolve_stock(
        *,
        stock_actual: Decimal | None,
        es_pesable: bool,
        peso_por_barra_kg: Decimal | None,
        cantidad_barras: Decimal | None,
    ) -> tuple[Decimal, Decimal | None]:
        if not es_pesable:
            if peso_por_barra_kg is not None or cantidad_barras is not None:
                raise InvalidQuantityError(
                    "El peso por barra y la cantidad de barras solo aplican a productos pesables."
                )
            if stock_actual is None:
                raise InvalidQuantityError("Indica el stock total del producto.")
            if stock_actual != stock_actual.to_integral_value():
                raise InvalidQuantityError(
                    "Los productos por unidad requieren un stock entero."
                )
            return stock_actual, None

        if cantidad_barras is not None:
            if peso_por_barra_kg is None:
                raise InvalidQuantityError(
                    "Indica el peso por barra para calcular el stock por cantidad de barras."
                )
            total_calculado = (
                cantidad_barras * peso_por_barra_kg
            ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            if stock_actual is not None and stock_actual != total_calculado:
                raise InvalidQuantityError(
                    "El stock total no coincide con cantidad de barras por peso por barra."
                )
            return total_calculado, peso_por_barra_kg

        if stock_actual is None:
            raise InvalidQuantityError("Indica el stock total o la cantidad de barras.")
        return stock_actual, peso_por_barra_kg
