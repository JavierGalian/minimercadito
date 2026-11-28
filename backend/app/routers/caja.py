from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..api.deps import require_role
from ..core.database import get_db
from ..models.models import CajaTurno, UserModel
from ..schemas.schemas import (
    AperturaCajaCreate,
    CajaTurnoResponse,
    CierreCajaCreate,
    MovimientoCajaCreate,
)
from ..services.cash_register_service import CashRegisterService

router = APIRouter()
cashier_or_admin = require_role(["ADMIN", "CAJERO"])


@router.get("/actual", response_model=CajaTurnoResponse | None)
def obtener_turno_actual(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(cashier_or_admin),
) -> CajaTurno | None:
    return CashRegisterService(db).get_current(current_user.id)


@router.post(
    "/apertura",
    response_model=CajaTurnoResponse,
    status_code=status.HTTP_201_CREATED,
)
def abrir_turno(
    datos: AperturaCajaCreate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(cashier_or_admin),
) -> CajaTurno:
    return CashRegisterService(db).open_turn(datos, current_user.id)


@router.post("/movimientos", response_model=CajaTurnoResponse)
def registrar_movimiento(
    datos: MovimientoCajaCreate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(cashier_or_admin),
) -> CajaTurno:
    return CashRegisterService(db).register_movement(datos, current_user.id)


@router.post("/cierre", response_model=CajaTurnoResponse)
def cerrar_turno(
    datos: CierreCajaCreate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(cashier_or_admin),
) -> CajaTurno:
    return CashRegisterService(db).close_turn(datos, current_user.id)


@router.get("/historial", response_model=list[CajaTurnoResponse])
def listar_historial_caja(
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_role(["ADMIN"])),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[CajaTurno]:
    return CashRegisterService(db).list_history(limit, offset)
