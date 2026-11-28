# Backend

## Configuración

Configura `DATABASE_URL` y `JWT_SECRET_KEY` en el entorno. La clave JWT debe
tener al menos 32 caracteres aleatorios; genera una con:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

No uses la clave de pruebas ni guardes secretos en el repositorio. La
aplicación valida su configuración al iniciar.

## Migraciones

Desde esta carpeta, aplica el esquema:

```powershell
alembic upgrade head
```

## Aprovisionamiento de usuarios

No hay registro público. Crea el primer administrador desde un entorno
confiable después de aplicar las migraciones; el comando solicita la contraseña
interactivamente y almacena únicamente su hash:

```powershell
python -m app.cli create-user --username admin --role ADMIN
```

Luego crea usuarios de caja con `--role CAJERO` o de reposición con
`--role REPOSITOR`. Los endpoints de productos permiten `ADMIN` y `REPOSITOR`;
las ventas permiten `ADMIN` y `CAJERO`. Un administrador autenticado puede listar y
crear usuarios en `/api/users`, además de desactivar a otros usuarios con
`DELETE /api/users/{user_id}`. La desactivación conserva el registro y bloquea
el inicio de sesión; un administrador no puede desactivarse a sí mismo.

El historial paginado de ventas está disponible para `ADMIN` y `CAJERO` en
`GET /api/ventas/historial?limit=50&offset=0`. Los reportes son exclusivos de
`ADMIN`: `GET /api/ventas/reportes/mensual?anio=2026&mes=6` y
`GET /api/ventas/reportes/anual?anio=2026`. Los periodos de reporte se calculan
en UTC; el reporte anual incluye los doce meses, también los que no tuvieron
ventas.

## Pruebas

```powershell
pip install -r requirements-dev.txt
pytest
```

## Productos pesables y caja / arqueo

`Producto` conserva el campo `activo` para la baja logica y admite productos
pesables con `es_pesable=true`. En ese caso, stock y precio se expresan en kg y
el stock usa `Numeric(12, 3)`. La reposicion puede recibirse como kg totales o
calcularse con `cantidad_barras * peso_por_barra_kg`; los valores son positivos
y admiten hasta tres decimales. Los productos por unidad rechazan cantidades
fraccionarias. Ventas, stock y subtotales usan `Decimal`.

`CajaTurno` y `MovimientoCaja` conservan la trazabilidad de apertura,
movimientos manuales y cierre. Las rutas principales son:

- `POST /api/caja/apertura`: abre un turno con monto inicial.
- `POST /api/caja/movimientos`: registra `INGRESO` o `EGRESO` con monto y
  concepto.
- `POST /api/caja/cierre`: guarda efectivo esperado, contado, diferencia y la
  fecha real de cierre.
- `GET /api/caja/actual`: consulta el turno abierto propio.
- `GET /api/caja/historial?limit=50&offset=0`: devuelve solo turnos cerrados y
  requiere `ADMIN`.

`ADMIN` y `CAJERO` operan su caja; `ADMIN` consulta el historial global. Las
ventas se asocian al turno abierto dentro de la misma transaccion y se
mantienen las restricciones RBAC del backend.

Las pruebas cubren productos pesables, cantidades con tres decimales,
movimientos de inventario, ventas y caja (`test_cash_register.py`).
