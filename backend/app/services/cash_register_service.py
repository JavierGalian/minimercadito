from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.exceptions import ConflictError, NotFoundError
from ..models.models import CajaTurno, MovimientoCaja
from ..schemas.schemas import (
    AperturaCajaCreate,
    CierreCajaCreate,
    MovimientoCajaCreate,
)


class CashRegisterService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _open_turn(
        self,
        usuario_id: int,
        *,
        lock: bool = False,
        with_movements: bool = False,
    ) -> CajaTurno | None:
        statement = select(CajaTurno).where(
            CajaTurno.usuario_apertura_id == usuario_id,
            CajaTurno.estado == "ABIERTO",
        )
        if with_movements:
            statement = statement.options(
                selectinload(CajaTurno.movimientos),
            )
        if lock:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def get_current(self, usuario_id: int) -> CajaTurno | None:
        return self._open_turn(usuario_id, with_movements=True)

    def open_turn(
        self,
        datos: AperturaCajaCreate,
        usuario_id: int,
    ) -> CajaTurno:
        if self._open_turn(usuario_id) is not None:
            raise ConflictError("Ya tenés un turno de caja abierto.")

        turno = CajaTurno(
            usuario_apertura_id=usuario_id,
            monto_apertura=datos.monto_apertura,
            estado="ABIERTO",
        )
        self.db.add(turno)
        self.db.flush()
        self.db.add(
            MovimientoCaja(
                turno_id=turno.id,
                usuario_id=usuario_id,
                tipo="APERTURA",
                monto=datos.monto_apertura,
                concepto="Apertura de caja",
            ),
        )
        self.db.commit()
        self.db.refresh(turno)
        return turno

    def register_movement(
        self,
        datos: MovimientoCajaCreate,
        usuario_id: int,
    ) -> CajaTurno:
        turno = self._open_turn(usuario_id, lock=True)
        if turno is None:
            raise NotFoundError("No tenés un turno de caja abierto.")

        self.db.add(
            MovimientoCaja(
                turno_id=turno.id,
                usuario_id=usuario_id,
                tipo=datos.tipo,
                monto=datos.monto,
                concepto=datos.concepto,
            ),
        )
        self.db.commit()
        return self.get_current(usuario_id)  # type: ignore[return-value]

    def close_turn(
        self,
        datos: CierreCajaCreate,
        usuario_id: int,
    ) -> CajaTurno:
        turno = self._open_turn(usuario_id, lock=True, with_movements=True)
        if turno is None:
            raise NotFoundError("No tenés un turno de caja abierto.")

        esperado = turno.monto_apertura
        for movimiento in turno.movimientos:
            if movimiento.tipo in {"INGRESO", "VENTA"}:
                esperado += movimiento.monto
            elif movimiento.tipo == "EGRESO":
                esperado -= movimiento.monto

        esperado = esperado.quantize(Decimal("0.01"))
        contado = datos.monto_contado.quantize(Decimal("0.01"))
        turno.estado = "CERRADO"
        turno.usuario_cierre_id = usuario_id
        turno.fecha_cierre = datetime.now(timezone.utc)
        turno.monto_esperado = esperado
        turno.monto_contado = contado
        turno.diferencia = (contado - esperado).quantize(Decimal("0.01"))
        self.db.add(
            MovimientoCaja(
                turno_id=turno.id,
                usuario_id=usuario_id,
                tipo="CIERRE",
                monto=contado,
                concepto="Cierre y arqueo de caja",
            ),
        )
        self.db.commit()
        self.db.refresh(turno)
        return turno

    def list_history(self, limit: int, offset: int) -> list[CajaTurno]:
        statement = (
            select(CajaTurno)
            .options(
                selectinload(CajaTurno.movimientos),
                selectinload(CajaTurno.usuario_apertura),
                selectinload(CajaTurno.usuario_cierre),
            )
            .where(CajaTurno.estado == "CERRADO")
            .order_by(CajaTurno.fecha_cierre.desc(), CajaTurno.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(statement).all())
