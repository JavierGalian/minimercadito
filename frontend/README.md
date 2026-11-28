# Frontend

El frontend usa Vite y JavaScript Vanilla modular. La navegacion visual se
adapta al rol autenticado, pero la autorizacion efectiva siempre se valida en
el backend.

## Desarrollo y build

Desde esta carpeta:

```sh
npm ci
npm run dev
npm run build
```

La aplicacion usa `/api` como base del cliente HTTP y el proxy de Vite/Compose
para comunicarse con FastAPI.

## Modulos principales

- `src/main.js`: estado de sesion, navegacion y permisos visuales.
- `src/services/api.js`: cliente `fetch`, JWT y errores de API.
- `src/services/format.js`: cantidades y moneda; las unidades se muestran como
  enteros limpios y los pesables con tres decimales.
- `src/components/ProductSearch.js` y `CartTable.js`: busqueda y carrito; los
  pesables aceptan cantidades en kg, por ejemplo `0.250`.
- `src/components/InventoryForm.js` y `InventoryManagement.js`: alta,
  edicion, baja logica y reposicion, incluyendo `es_pesable` y
  `peso_por_barra_kg`.
- `src/components/CashRegister.js`: apertura, movimientos `INGRESO`/`EGRESO`,
  cierre con efectivo contado frente a esperado e historial de turnos cerrados
  para `ADMIN`.
- `src/components/SalesHistory.js` y `FinancialReports.js`: historial y
  reportes financieros.

No se incorpora escaner movil por camara, tuneles externos ni infraestructura
local de certificados SSL/CA.
