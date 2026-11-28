from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models.models import CajaTurno, MovimientoCaja, Venta


def product_payload() -> dict[str, str | int]:
    return {
        "nombre": "Agua mineral",
        "codigo_barras": "7790000000200",
        "precio": "30.00",
        "stock_actual": 10,
    }


def test_cash_register_open_movements_sale_and_close(
    client: TestClient,
    admin_headers: dict[str, str],
    cashier_headers: dict[str, str],
    engine: Engine,
) -> None:
    product = client.post(
        "/api/productos",
        json=product_payload(),
        headers=admin_headers,
    ).json()
    opened = client.post(
        "/api/caja/apertura",
        json={"monto_apertura": "100.00"},
        headers=cashier_headers,
    )
    assert opened.status_code == 201
    assert opened.json()["estado"] == "ABIERTO"
    assert opened.json()["monto_apertura"] == "100.00"
    assert opened.json()["movimientos"][0]["tipo"] == "APERTURA"

    income = client.post(
        "/api/caja/movimientos",
        json={"tipo": "INGRESO", "monto": "50.00", "concepto": "Cambio"},
        headers=cashier_headers,
    )
    expense = client.post(
        "/api/caja/movimientos",
        json={"tipo": "EGRESO", "monto": "20.00", "concepto": "Flete"},
        headers=cashier_headers,
    )
    assert income.status_code == expense.status_code == 200

    sale = client.post(
        "/api/ventas",
        json={"detalles": [{"producto_id": product["id"], "cantidad": 1}]},
        headers=cashier_headers,
    )
    assert sale.status_code == 201
    sale_id = sale.json()["id"]
    assert sale.json()["turno_caja_id"] == opened.json()["id"]

    closed = client.post(
        "/api/caja/cierre",
        json={"monto_contado": "160.00"},
        headers=cashier_headers,
    )
    assert closed.status_code == 200
    assert closed.json()["estado"] == "CERRADO"
    assert closed.json()["monto_esperado"] == "160.00"
    assert closed.json()["monto_contado"] == "160.00"
    assert closed.json()["diferencia"] == "0.00"
    assert closed.json()["fecha_cierre"]

    current = client.get("/api/caja/actual", headers=cashier_headers)
    assert current.status_code == 200
    assert current.json() is None

    history = client.get("/api/caja/historial", headers=admin_headers)
    assert history.status_code == 200
    assert history.json()[0] == {
        "id": opened.json()["id"],
        "usuario_apertura_id": 2,
        "usuario_apertura_username": "cajero",
        "usuario_cierre_id": 2,
        "usuario_cierre_username": "cajero",
        "estado": "CERRADO",
        "fecha_apertura": history.json()[0]["fecha_apertura"],
        "fecha_cierre": history.json()[0]["fecha_cierre"],
        "monto_apertura": "100.00",
        "monto_esperado": "160.00",
        "monto_contado": "160.00",
        "diferencia": "0.00",
        "movimientos": history.json()[0]["movimientos"],
    }

    with Session(engine) as db:
        turn = db.scalar(select(CajaTurno))
        assert turn is not None
        assert turn.estado == "CERRADO"
        assert turn.monto_esperado == Decimal("160.00")
        sale_record = db.get(Venta, sale_id)
        assert sale_record is not None
        assert sale_record.turno_caja_id == turn.id
        movements = db.scalars(
            select(MovimientoCaja).where(MovimientoCaja.turno_id == turn.id)
        ).all()
        assert {movement.tipo for movement in movements} == {
            "APERTURA",
            "INGRESO",
            "EGRESO",
            "VENTA",
            "CIERRE",
        }


def test_cash_register_requires_open_turn_and_enforces_roles(
    client: TestClient,
    admin_headers: dict[str, str],
    cashier_headers: dict[str, str],
    repositor_headers: dict[str, str],
) -> None:
    no_turn_sale = client.post(
        "/api/ventas",
        json={"detalles": [{"producto_id": 999, "cantidad": 1}]},
        headers=cashier_headers,
    )
    assert no_turn_sale.status_code == 404
    assert "turno de caja" in no_turn_sale.json()["detail"]

    forbidden = client.post(
        "/api/caja/apertura",
        json={"monto_apertura": "10.00"},
        headers=repositor_headers,
    )
    assert forbidden.status_code == 403

    first = client.post(
        "/api/caja/apertura",
        json={"monto_apertura": "10.00"},
        headers=cashier_headers,
    )
    duplicate = client.post(
        "/api/caja/apertura",
        json={"monto_apertura": "20.00"},
        headers=cashier_headers,
    )
    assert first.status_code == 201
    assert duplicate.status_code == 409

    admin_open = client.post(
        "/api/caja/apertura",
        json={"monto_apertura": "5.00"},
        headers=admin_headers,
    )
    assert admin_open.status_code == 201
    admin_history = client.get("/api/caja/historial", headers=admin_headers)
    assert admin_history.status_code == 200
    assert admin_history.json() == []
