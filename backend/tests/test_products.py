from fastapi.testclient import TestClient


def test_create_product(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    response = client.post(
        "/api/productos",
        json={
            "nombre": "Yerba mate",
            "codigo_barras": "7791234567890",
            "precio": "2450.50",
            "stock_actual": 12,
        },
        headers=admin_headers,
    )

    assert response.status_code == 201
    product = response.json()
    assert product["nombre"] == "Yerba mate"
    assert product["codigo_barras"] == "7791234567890"
    assert product["precio"] == "2450.50"
    assert product["stock_actual"] == "12.000"
    assert product["es_pesable"] is False


def test_create_weighable_product_accepts_fractional_stock(
    client: TestClient,
    repositor_headers: dict[str, str],
) -> None:
    response = client.post(
        "/api/productos",
        json={
            "nombre": "Queso cremoso",
            "precio": "8500.00",
            "stock_actual": "8.000",
            "es_pesable": True,
            "peso_por_barra_kg": "4.000",
            "cantidad_barras": 2,
        },
        headers=repositor_headers,
    )

    assert response.status_code == 201
    assert response.json()["stock_actual"] == "8.000"
    assert response.json()["es_pesable"] is True
    assert response.json()["peso_por_barra_kg"] == "4.000"


def test_unit_product_rejects_fractional_stock(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    response = client.post(
        "/api/productos",
        json={
            "nombre": "Manzanas por unidad",
            "precio": "250.00",
            "stock_actual": "1.500",
            "es_pesable": False,
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_duplicate_barcode_returns_structured_conflict(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    payload = {
        "nombre": "Producto",
        "codigo_barras": "7791234567890",
        "precio": "120.00",
        "stock_actual": 2,
    }
    assert client.post(
        "/api/productos",
        json=payload,
        headers=admin_headers,
    ).status_code == 201

    response = client.post(
        "/api/productos",
        json={**payload, "nombre": "Producto duplicado"},
        headers=admin_headers,
    )

    assert response.status_code == 409
    assert response.json() == {
        "code": "conflict",
        "detail": "Ya existe un producto con ese código de barras.",
    }


def test_missing_barcode_returns_structured_not_found(
    client: TestClient,
) -> None:
    response = client.get("/api/productos/codigo-barras/no-existe")

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "detail": "No se encontró el producto.",
    }
