export function createInventoryForm({ container, onSubmit, onError }) {
  container.innerHTML = `
    <form class="inventory-form">
      <label class="field-label" for="product-name">Nombre del producto</label>
      <input
        class="text-input"
        id="product-name"
        name="nombre"
        type="text"
        maxlength="150"
        placeholder="Ej. Yerba mate 1 kg"
        required
      />

      <label class="field-label" for="product-barcode">
        Código de barras <span class="optional-label">OPCIONAL</span>
      </label>
      <input
        class="text-input"
        id="product-barcode"
        name="codigo_barras"
        type="text"
        maxlength="64"
        placeholder="Escaneá o escribí el código"
      />

      <div class="form-row">
        <div>
          <label class="field-label" for="product-price">Precio de venta (por Kg.)</label>
          <div class="input-with-prefix">
            <span>$</span>
            <input
              class="text-input"
              id="product-price"
              name="precio"
              type="number"
              min="0.01"
              step="0.01"
              placeholder="0,00"
              required
            />
          </div>
        </div>
        <div>
          <label class="field-label" for="product-stock">Stock inicial</label>
          <input
            class="text-input"
            id="product-stock"
            name="stock_actual"
            type="number"
            min="0"
            step="1"
            value="0"
            required
          />
        </div>
      </div>

      <label class="checkbox-field">
        <input id="product-weighable" name="es_pesable" type="checkbox" />
        <span>Producto pesable/fraccionado (stock y venta en kg)</span>
      </label>

      <div class="weighable-fields" id="weighable-fields" hidden>
        <p class="form-caption">Podés ingresar kg totales directamente o calcularlos con barras.</p>
        <div class="form-row">
          <div>
            <label class="field-label" for="product-bar-weight">Peso por barra (kg)</label>
            <input
              class="text-input"
              id="product-bar-weight"
              name="peso_por_barra_kg"
              type="number"
              min="0.001"
              step="0.001"
              placeholder="Ej. 4.000"
            />
          </div>
          <div>
            <label class="field-label" for="product-bar-count">Cantidad de barras</label>
            <input
              class="text-input"
              id="product-bar-count"
              name="cantidad_barras"
              type="number"
              min="1"
              step="1"
              placeholder="Ej. 2"
            />
          </div>
        </div>
        <p class="form-caption" id="stock-calculation-help">
          Sin cantidad de barras, el stock se toma como kg totales.
        </p>
      </div>

      <label class="field-label" for="product-description">
        Descripción <span class="optional-label">OPCIONAL</span>
      </label>
      <textarea
        class="text-input text-area"
        id="product-description"
        name="descripcion"
        rows="3"
        placeholder="Una nota para identificarlo mejor"
      ></textarea>

      <button class="primary-button add-inventory-button" type="submit">
        <span aria-hidden="true">＋</span> Guardar producto
      </button>
      <p class="form-caption">El producto quedará disponible de inmediato en la caja.</p>
    </form>
  `;

  const form = container.querySelector("form");
  const submitButton = form.querySelector('button[type="submit"]');
  const weighableInput = form.querySelector("#product-weighable");
  const stockInput = form.querySelector("#product-stock");
  const weighableFields = form.querySelector("#weighable-fields");
  const barWeightInput = form.querySelector("#product-bar-weight");
  const barCountInput = form.querySelector("#product-bar-count");
  const stockCalculationHelp = form.querySelector("#stock-calculation-help");

  function syncWeighableFields() {
    const isWeighable = weighableInput.checked;
    weighableFields.hidden = !isWeighable;
    stockInput.step = isWeighable ? "0.001" : "1";
    if (!isWeighable) {
      stockInput.disabled = false;
      stockInput.value = String(Math.trunc(Number(stockInput.value) || 0));
      return;
    }

    const barWeight = Number(barWeightInput.value);
    const barCount = Number(barCountInput.value);
    const canCalculate =
      Number.isFinite(barWeight) &&
      barWeight > 0 &&
      Number.isInteger(barCount) &&
      barCount > 0;
    stockInput.disabled = canCalculate;
    if (canCalculate) {
      stockInput.value = (barWeight * barCount).toFixed(3);
      stockCalculationHelp.textContent =
        `Stock calculado: ${stockInput.value} kg (${barCount} × ${barWeight.toFixed(3)} kg).`;
    } else {
      stockCalculationHelp.textContent =
        "Sin cantidad de barras, el stock se toma como kg totales.";
    }
  }

  weighableInput.addEventListener("change", () => {
    syncWeighableFields();
  });
  barWeightInput.addEventListener("input", syncWeighableFields);
  barCountInput.addEventListener("input", syncWeighableFields);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity() || submitButton.disabled) return;

    const data = new FormData(form);
    const codigoBarras = data.get("codigo_barras").trim();
    const descripcion = data.get("descripcion").trim();
    const payload = {
      nombre: data.get("nombre").trim(),
      codigo_barras: codigoBarras || null,
      descripcion: descripcion || null,
      precio: Number(data.get("precio")),
      stock_actual: Number(stockInput.value),
      es_pesable: weighableInput.checked,
      peso_por_barra_kg: weighableInput.checked && barWeightInput.value
        ? Number(barWeightInput.value)
        : null,
      cantidad_barras: weighableInput.checked && barCountInput.value
        ? Number(barCountInput.value)
        : null,
    };

    submitButton.disabled = true;
    submitButton.textContent = "Guardando…";
    try {
      await onSubmit(payload);
      form.reset();
      stockInput.value = "0";
      weighableInput.checked = false;
      stockInput.step = "1";
      barWeightInput.value = "";
      barCountInput.value = "";
      syncWeighableFields();
      form.querySelector("#product-name").focus();
    } catch (error) {
      onError(error);
    } finally {
      submitButton.disabled = false;
      submitButton.innerHTML = "<span aria-hidden=\"true\">＋</span> Guardar producto";
    }
  });
}
