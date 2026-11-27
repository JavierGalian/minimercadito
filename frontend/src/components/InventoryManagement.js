import { formatCurrency, formatQuantity } from "../services/format.js";

const dateFormatter = new Intl.DateTimeFormat("es-AR", {
  dateStyle: "medium",
  timeStyle: "short",
});

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "No disponible" : dateFormatter.format(date);
}

function stockDescription(stock, isWeighable) {
  if (Number(stock) === 0) return "Sin stock";
  return isWeighable
    ? `${formatQuantity(stock, { isWeighable: true })} kg`
    : `${formatQuantity(stock)} ${Number(stock) === 1 ? "unidad" : "unidades"}`;
}

function createButton(label, className, action, product) {
  const button = document.createElement("button");
  button.className = className;
  button.type = "button";
  button.dataset.action = action;
  button.dataset.productId = String(product.id);
  button.textContent = label;
  return button;
}

export function createInventoryManagement({
  container,
  getCurrentRole,
  onSaveProduct,
  onDeactivateProduct,
  onExportPdf,
  onNotice,
}) {
  container.innerHTML = `
    <div class="inventory-toolbar">
      <label class="sr-only" for="inventory-filter-text">Buscar producto</label>
      <input
        class="text-input"
        id="inventory-filter-text"
        type="search"
        placeholder="Buscar por nombre o código"
        autocomplete="off"
      />
      <label class="sr-only" for="inventory-stock-filter">Filtrar por stock</label>
      <select class="text-input" id="inventory-stock-filter">
        <option value="all">Todos los niveles</option>
        <option value="low">Stock bajo (5 o menos)</option>
        <option value="empty">Sin stock</option>
      </select>
      <button
        class="table-action-button table-action-primary inventory-export-button"
        id="inventory-export-pdf"
        type="button"
        data-action="export-pdf"
      >
        Exportar PDF
      </button>
    </div>
    <p class="inventory-feedback" id="inventory-feedback" role="status" aria-live="polite">
      Cargando inventario…
    </p>
    <div class="inventory-table-wrap">
      <table class="inventory-table">
        <thead>
          <tr>
            <th scope="col">Producto</th>
            <th scope="col">Precio</th>
            <th scope="col">Stock</th>
            <th scope="col">Registrado</th>
            <th scope="col"><span class="sr-only">Acciones</span></th>
          </tr>
        </thead>
        <tbody id="inventory-table-body"></tbody>
      </table>
    </div>
  `;

  const queryInput = container.querySelector("#inventory-filter-text");
  const stockFilter = container.querySelector("#inventory-stock-filter");
  const feedback = container.querySelector("#inventory-feedback");
  const tableBody = container.querySelector("#inventory-table-body");
  const exportButton = container.querySelector("#inventory-export-pdf");
  let products = [];
  let isLoading = false;
  let errorMessage = "";
  let editingProductId = null;
  let busyProductId = null;
  let isExporting = false;

  function setFeedback(message, isError = false) {
    feedback.textContent = message;
    feedback.classList.toggle("is-error", isError);
    feedback.hidden = !message;
  }

  function getFilteredProducts() {
    const query = queryInput.value.trim().toLocaleLowerCase("es");
    const filter = stockFilter.value;
    return products.filter((product) => {
      const matchesQuery =
        !query ||
        product.nombre.toLocaleLowerCase("es").includes(query) ||
        (product.codigo_barras || "").toLocaleLowerCase("es").includes(query);
      const matchesStock =
        filter === "all" ||
        (filter === "low" && product.stock_actual > 0 && product.stock_actual <= 5) ||
        (filter === "empty" && Number(product.stock_actual) === 0);
      return matchesQuery && matchesStock;
    });
  }

  function renderRow(product) {
    const row = document.createElement("tr");
    const isEditing = editingProductId === product.id;
    const isBusy = busyProductId === product.id;

    const productCell = document.createElement("th");
    productCell.scope = "row";
    const productName = document.createElement("strong");
    productName.className = "inventory-table-name";
    productName.textContent = product.nombre;
    const productDetails = document.createElement("span");
    productDetails.className = "inventory-table-details";
    productDetails.textContent = product.codigo_barras || "Sin código de barras";
    productCell.append(productName, productDetails);
    let weighableInput = null;
    if (isEditing) {
      weighableInput = document.createElement("input");
      weighableInput.type = "checkbox";
      weighableInput.checked = product.es_pesable;
      weighableInput.dataset.field = "es_pesable";
      weighableInput.setAttribute("aria-label", `Producto pesable ${product.nombre}`);
      const weighableLabel = document.createElement("label");
      weighableLabel.className = "inventory-weighable-toggle";
      weighableLabel.append(weighableInput, " Pesable / kg");
      productCell.append(weighableLabel);
    } else {
      const unitBadge = document.createElement("span");
      unitBadge.className = "inventory-unit-badge";
      unitBadge.textContent = product.es_pesable ? "Pesable · kg" : "Por unidad";
      productCell.append(unitBadge);
    }

    const priceCell = document.createElement("td");
    if (isEditing) {
      const priceInput = document.createElement("input");
      priceInput.className = "text-input inventory-edit-input";
      priceInput.type = "number";
      priceInput.min = "0.01";
      priceInput.step = "0.01";
      priceInput.required = true;
      priceInput.value = String(product.precio);
      priceInput.dataset.field = "precio";
      priceInput.setAttribute("aria-label", `Precio de ${product.nombre}`);
      priceCell.append(priceInput);
    } else {
      priceCell.textContent = formatCurrency(product.precio);
    }

    const stockCell = document.createElement("td");
    if (isEditing) {
      const stockInput = document.createElement("input");
      stockInput.className = "text-input inventory-edit-input";
      stockInput.type = "number";
      stockInput.min = "0";
      stockInput.step = product.es_pesable ? "0.001" : "1";
      stockInput.required = true;
      stockInput.value = String(product.stock_actual);
      stockInput.dataset.field = "stock_actual";
      stockInput.setAttribute(
        "aria-label",
        `Stock final de ${product.nombre}`,
      );
      stockCell.append(stockInput);
      const referenceFields = document.createElement("div");
      referenceFields.className = "inventory-reference-fields";
      const weightInput = document.createElement("input");
      weightInput.className = "text-input inventory-edit-input";
      weightInput.type = "number";
      weightInput.min = "0.001";
      weightInput.step = "0.001";
      weightInput.placeholder = "kg/barra";
      weightInput.value = product.peso_por_barra_kg || "";
      weightInput.dataset.field = "peso_por_barra_kg";
      weightInput.setAttribute("aria-label", `Peso por barra de ${product.nombre}`);
      const barsInput = document.createElement("input");
      barsInput.className = "text-input inventory-edit-input";
      barsInput.type = "number";
      barsInput.min = "1";
      barsInput.step = "1";
      barsInput.placeholder = "barras";
      barsInput.dataset.field = "cantidad_barras";
      barsInput.setAttribute("aria-label", `Cantidad de barras de ${product.nombre}`);
      const referenceHelp = document.createElement("small");
      referenceHelp.className = "inventory-reference-help";
      referenceFields.append(weightInput, barsInput, referenceHelp);
      stockCell.append(referenceFields);

      const syncReferenceStock = () => {
        const barWeight = Number(weightInput.value);
        const barCount = Number(barsInput.value);
        const canCalculate =
          product.es_pesable &&
          Number.isFinite(barWeight) &&
          barWeight > 0 &&
          Number.isInteger(barCount) &&
          barCount > 0;
        referenceFields.hidden = !product.es_pesable;
        stockInput.disabled = canCalculate;
        if (canCalculate) {
          stockInput.value = (barWeight * barCount).toFixed(3);
          referenceHelp.textContent = `${barCount} × ${barWeight.toFixed(3)} kg = ${stockInput.value} kg`;
        } else {
          referenceHelp.textContent = "Sin barras: ingresá kg totales.";
        }
      };
      weightInput.addEventListener("input", syncReferenceStock);
      barsInput.addEventListener("input", syncReferenceStock);
      syncReferenceStock();
      weighableInput.addEventListener("change", () => {
        stockInput.step = weighableInput.checked ? "0.001" : "1";
        if (!weighableInput.checked) {
          stockInput.value = String(Math.trunc(Number(stockInput.value) || 0));
        }
        product.es_pesable = weighableInput.checked;
        syncReferenceStock();
      });
    } else {
      const stockBadge = document.createElement("span");
      stockBadge.className = `stock-badge ${
        Number(product.stock_actual) === 0
          ? "stock-empty"
          : product.stock_actual <= 5
            ? "stock-low"
            : "stock-good"
      }`;
      stockBadge.textContent = stockDescription(product.stock_actual, product.es_pesable);
      stockCell.append(stockBadge);
    }

    const auditCell = document.createElement("td");
    auditCell.className = "inventory-audit-cell";
    auditCell.textContent = `${formatDate(product.creado_en)} · ${
      product.creado_por || "Sin usuario"
    }`;

    const actionCell = document.createElement("td");
    actionCell.className = "inventory-actions-cell";
    if (isEditing) {
      const saveButton = createButton(
        isBusy ? "Guardando…" : "Guardar",
        "table-action-button table-action-primary",
        "save",
        product,
      );
      saveButton.disabled = isBusy;
      const cancelButton = createButton(
        "Cancelar",
        "table-action-button",
        "cancel",
        product,
      );
      cancelButton.disabled = isBusy;
      actionCell.append(saveButton, cancelButton);
    } else if (getCurrentRole() === "ADMIN" || getCurrentRole() === "REPOSITOR") {
      const editButton = createButton(
        "Editar",
        "table-action-button",
        "edit",
        product,
      );
      editButton.disabled = busyProductId !== null;
      const deactivateButton = createButton(
        "Dar de baja",
        "table-action-button table-action-danger",
        "deactivate",
        product,
      );
      deactivateButton.disabled = busyProductId !== null;
      actionCell.append(editButton, deactivateButton);
    }

    row.append(productCell, priceCell, stockCell, auditCell, actionCell);
    return row;
  }

  function render() {
    tableBody.replaceChildren();
    exportButton.hidden = !["ADMIN", "REPOSITOR"].includes(getCurrentRole());
    const filteredProducts = getFilteredProducts().sort((a, b) =>
      a.nombre.localeCompare(b.nombre, "es"),
    );
    container.closest(".inventory-list-panel")
      .querySelector("#inventory-count").textContent =
        `${filteredProducts.length} / ${products.length} ${
          products.length === 1 ? "producto" : "productos"
        }`;

    if (isLoading) {
      setFeedback("Cargando inventario…");
    } else if (errorMessage) {
      setFeedback(errorMessage, true);
    } else if (products.length === 0) {
      setFeedback("Todavía no hay productos cargados.");
    } else if (filteredProducts.length === 0) {
      setFeedback("No hay productos que coincidan con el filtro.");
    } else {
      setFeedback("");
    }

    for (const product of filteredProducts) {
      tableBody.append(renderRow(product));
    }
  }

  async function saveProduct(productId, row) {
    const product = products.find((item) => item.id === productId);
    const priceInput = row.querySelector('[data-field="precio"]');
    const stockInput = row.querySelector('[data-field="stock_actual"]');
    const price = Number(priceInput.value);
    const stock = Number(stockInput.value);
    const weighableInput = row.querySelector('[data-field="es_pesable"]');
    const isWeighable = weighableInput.checked;
    const weightInput = row.querySelector('[data-field="peso_por_barra_kg"]');
    const barsInput = row.querySelector('[data-field="cantidad_barras"]');
    const weight = weightInput.value ? Number(weightInput.value) : null;
    const bars = barsInput.value ? Number(barsInput.value) : null;

    if (!Number.isFinite(price) || price <= 0) {
      priceInput.setCustomValidity("Ingresá un precio mayor a cero.");
      priceInput.reportValidity();
      priceInput.setCustomValidity("");
      return;
    }
    if ((!isWeighable && !Number.isInteger(stock)) || stock < 0) {
      stockInput.setCustomValidity("Ingresá un stock entero igual o mayor a cero.");
      stockInput.reportValidity();
      stockInput.setCustomValidity("");
      return;
    }
    if (isWeighable && bars !== null &&
        (!Number.isFinite(weight) || weight <= 0 || !Number.isInteger(bars) || bars <= 0)) {
      onNotice("Ingresá un peso por barra y una cantidad de barras válidos.", "error");
      return;
    }

    busyProductId = productId;
    render();
    try {
      const updatedProduct = await onSaveProduct(product, {
        nombre: product.nombre,
        descripcion: product.descripcion,
        codigo_barras: product.codigo_barras,
        precio: price,
        stock_actual: stock,
        es_pesable: isWeighable,
        peso_por_barra_kg: isWeighable ? weight : null,
        cantidad_barras: isWeighable ? bars : null,
      });
      products = products.map((item) =>
        item.id === updatedProduct.id ? updatedProduct : item,
      );
      editingProductId = null;
      onNotice(`${updatedProduct.nombre} se actualizó correctamente.`, "success");
    } catch (error) {
      onNotice(error.message, "error");
    } finally {
      busyProductId = null;
      render();
    }
  }

  async function exportPdf() {
    if (isExporting) return;
    isExporting = true;
    exportButton.disabled = true;
    exportButton.textContent = "Generando…";
    try {
      const { blob, filename } = await onExportPdf();
      const objectUrl = URL.createObjectURL(blob);
      const downloadLink = document.createElement("a");
      downloadLink.href = objectUrl;
      downloadLink.download = filename;
      downloadLink.hidden = true;
      document.body.append(downloadLink);
      downloadLink.click();
      downloadLink.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
      onNotice("El inventario se descargó correctamente.", "success");
    } catch (error) {
      onNotice(error.message, "error");
    } finally {
      isExporting = false;
      exportButton.disabled = false;
      exportButton.textContent = "Exportar PDF";
    }
  }

  container.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action]");
    if (!button || button.disabled) return;
    if (button.dataset.action === "export-pdf") {
      await exportPdf();
      return;
    }
    const productId = Number(button.dataset.productId);
    const product = products.find((item) => item.id === productId);
    if (!product) return;

    if (button.dataset.action === "edit") {
      editingProductId = productId;
      render();
      container.querySelector('[data-field="precio"]')?.focus();
      return;
    }
    if (button.dataset.action === "cancel") {
      editingProductId = null;
      render();
      return;
    }
    if (button.dataset.action === "save") {
      await saveProduct(productId, button.closest("tr"));
      return;
    }
    if (button.dataset.action === "deactivate") {
      if (!window.confirm(`¿Dar de baja ${product.nombre}?`)) return;
      busyProductId = productId;
      render();
      try {
        await onDeactivateProduct(product);
        products = products.filter((item) => item.id !== productId);
        onNotice(`${product.nombre} se dio de baja.`, "success");
      } catch (error) {
        onNotice(error.message, "error");
      } finally {
        busyProductId = null;
        render();
      }
    }
  });

  queryInput.addEventListener("input", render);
  stockFilter.addEventListener("change", render);

  return {
    setProducts(nextProducts) {
      products = nextProducts;
      errorMessage = "";
      render();
    },
    setLoading(loading) {
      isLoading = loading;
      if (loading) errorMessage = "";
      render();
    },
    setError(error) {
      errorMessage = error;
      isLoading = false;
      render();
    },
    replaceProduct(updatedProduct) {
      products = products.map((product) =>
        product.id === updatedProduct.id ? updatedProduct : product,
      );
      render();
    },
    removeProduct(productId) {
      products = products.filter((product) => product.id !== productId);
      render();
    },
  };
}
