import {
  addCashMovement,
  closeCashRegister,
  getCashRegisterHistory,
  getCurrentCashRegister,
  openCashRegister,
} from "../services/api.js";
import { formatCurrency } from "../services/format.js";

function expectedAmount(turn) {
  return (turn?.movimientos || []).reduce((total, movement) => {
    if (["APERTURA", "INGRESO", "VENTA"].includes(movement.tipo)) {
      return total + Number(movement.monto);
    }
    if (movement.tipo === "EGRESO") return total - Number(movement.monto);
    return total;
  }, 0);
}

const dateTimeFormatter = new Intl.DateTimeFormat("es-AR", {
  dateStyle: "short",
  timeStyle: "short",
});

function formatDate(value) {
  if (!value) return "No registrado";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : dateTimeFormatter.format(date);
}

export function createCashRegister({
  container,
  onError,
  onTurnChange,
  getCurrentRole = () => null,
}) {
  container.innerHTML = `
    <section class="panel cash-register-panel" aria-labelledby="cash-register-title">
      <div class="panel-heading">
        <div>
          <p class="section-kicker">EFECTIVO POR TURNO</p>
          <h2 id="cash-register-title">Caja y arqueo</h2>
        </div>
        <span class="cash-register-state" id="cash-register-state">Cargando</span>
      </div>
      <div id="cash-register-content"></div>
    </section>
  `;

  const content = container.querySelector("#cash-register-content");
  const stateLabel = container.querySelector("#cash-register-state");
  let turn = null;
  let history = [];
  let historyLoading = false;
  let loading = false;

  function renderHistory() {
    if (getCurrentRole() !== "ADMIN") return "";
    if (historyLoading) {
      return '<p class="cash-history-feedback">Cargando historial de turnos cerrados...</p>';
    }
    if (history.length === 0) {
      return '<p class="cash-history-feedback">No hay turnos cerrados para mostrar.</p>';
    }
    return `
      <section class="cash-history-section" aria-labelledby="cash-history-title">
        <div class="cash-history-heading">
          <div>
            <p class="section-kicker">CONTROL HISTÓRICO</p>
            <h3 id="cash-history-title">Turnos cerrados</h3>
          </div>
          <span class="cash-history-note">Ordenados por cierre reciente</span>
        </div>
        <div class="cash-history-table-wrap">
          <table class="cash-history-table">
            <thead>
              <tr>
                <th>Apertura</th>
                <th>Cierre</th>
                <th>Usuarios</th>
                <th>Inicial</th>
                <th>Esperado</th>
                <th>Contado</th>
                <th>Diferencia</th>
              </tr>
            </thead>
            <tbody>
              ${history.map((item) => `
                <tr>
                  <td>${formatDate(item.fecha_apertura)}</td>
                  <td>${formatDate(item.fecha_cierre)}</td>
                  <td>
                    <span class="cash-history-user">Apertura: ${item.usuario_apertura_username}</span>
                    <span class="cash-history-user">Cierre: ${item.usuario_cierre_username || "No registrado"}</span>
                  </td>
                  <td>${formatCurrency(item.monto_apertura)}</td>
                  <td>${formatCurrency(item.monto_esperado)}</td>
                  <td>${formatCurrency(item.monto_contado)}</td>
                  <td class="${Number(item.diferencia) < 0 ? "is-negative" : ""}">${formatCurrency(item.diferencia)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </section>
    `;
  }

  async function loadHistory() {
    if (getCurrentRole() !== "ADMIN") return;
    historyLoading = true;
    render();
    try {
      history = await getCashRegisterHistory();
    } catch (error) {
      onError(error);
    } finally {
      historyLoading = false;
      render();
    }
  }

  function render() {
    if (loading) {
      stateLabel.textContent = "Cargando";
      content.innerHTML = '<p class="cash-register-feedback">Consultando el turno...</p>';
      if (getCurrentRole() === "ADMIN") {
        content.insertAdjacentHTML("beforeend", renderHistory());
      }
      return;
    }
    if (!turn) {
      stateLabel.textContent = "Sin turno abierto";
      content.innerHTML = `
        <p class="cash-register-feedback">
          Abrí un turno para habilitar la registración de ventas. Ingresá el efectivo inicial; usá 0 si no hay cambio.
        </p>
        <form class="cash-register-form" id="cash-open-form">
          <label class="report-field">
            <span class="field-label">Monto inicial de apertura</span>
            <input class="text-input" name="monto_apertura" type="number" min="0" step="0.01" value="0.00" required />
          </label>
          <small class="form-caption">Este importe es el efectivo físico disponible al comenzar el turno.</small>
          <button class="primary-button" type="submit">Abrir turno</button>
        </form>
      `;
      content.insertAdjacentHTML("beforeend", renderHistory());
      content.querySelector("form").addEventListener("submit", async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        if (!form.reportValidity()) return;
        await run(async () => {
          turn = await openCashRegister(form.elements.monto_apertura.value);
          onTurnChange(turn);
          render();
        });
      });
      return;
    }

    stateLabel.textContent = "Turno abierto";
    const expected = expectedAmount(turn);
    content.innerHTML = `
      <div class="cash-register-summary">
        <div><span>Apertura</span><strong>${formatCurrency(turn.monto_apertura)}</strong></div>
        <div><span>Efectivo esperado (calculado)</span><strong>${formatCurrency(expected)}</strong></div>
        <div><span>Movimientos</span><strong>${turn.movimientos.length}</strong></div>
      </div>
      <div class="cash-register-actions">
        <form class="cash-register-form" id="cash-movement-form">
          <h3>Registrar movimiento</h3>
          <p class="form-caption">Usá INGRESO o EGRESO para registrar efectivo que no proviene de una venta.</p>
          <label class="report-field">
            <span class="field-label">Tipo de movimiento</span>
            <select class="text-input" name="tipo">
              <option value="INGRESO">Ingreso</option>
              <option value="EGRESO">Egreso</option>
            </select>
          </label>
          <label class="report-field">
            <span class="field-label">Monto del movimiento</span>
            <input class="text-input" name="monto" type="number" min="0.01" step="0.01" required />
          </label>
          <label class="report-field">
            <span class="field-label">Concepto o motivo</span>
            <input class="text-input" name="concepto" maxlength="200" placeholder="Ej.: cambio, retiro, gasto" />
          </label>
          <button class="secondary-button" type="submit">Guardar movimiento</button>
        </form>
        <form class="cash-register-form cash-close-form" id="cash-close-form">
          <h3>Cerrar y arquear</h3>
          <p class="form-caption">Compará el efectivo físico contado con el efectivo esperado calculado.</p>
          <label class="report-field">
            <span class="field-label">Efectivo contado (físico)</span>
            <input class="text-input" name="monto_contado" type="number" min="0" step="0.01" required />
          </label>
          <button class="primary-button" type="submit">Cerrar turno</button>
        </form>
      </div>
      <ul class="cash-register-movements">
        ${turn.movimientos.map((movement) => `
          <li><span>${movement.tipo}${movement.concepto ? ` · ${movement.concepto}` : ""}</span><strong>${formatCurrency(movement.monto)}</strong></li>
        `).join("")}
      </ul>
      ${renderHistory()}
    `;

    content.querySelector("#cash-movement-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      if (!form.reportValidity()) return;
      await run(async () => {
        turn = await addCashMovement({
          tipo: form.elements.tipo.value,
          monto: form.elements.monto.value,
          concepto: form.elements.concepto.value || null,
        });
        onTurnChange(turn);
        render();
      });
    });
    content.querySelector("#cash-close-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      if (!form.reportValidity()) return;
      await run(async () => {
        const closedTurn = await closeCashRegister(form.elements.monto_contado.value);
        onTurnChange(null, closedTurn);
        turn = null;
        await loadHistory();
        render();
      });
    });
  }

  async function run(action) {
    if (loading) return;
    loading = true;
    render();
    try {
      await action();
    } catch (error) {
      onError(error);
    } finally {
      loading = false;
      render();
    }
  }

  return {
    async load() {
      if (loading) return;
      loading = true;
      render();
      try {
        turn = await getCurrentCashRegister();
        onTurnChange(turn);
        await loadHistory();
      } catch (error) {
        onError(error);
      } finally {
        loading = false;
        render();
      }
    },
  };
}
