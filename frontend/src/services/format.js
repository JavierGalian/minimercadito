const currencyFormatter = new Intl.NumberFormat("es-AR", {
  style: "currency",
  currency: "ARS",
});

export function formatCurrency(value) {
  return currencyFormatter.format(Number(value));
}

export function formatQuantity(value, { isWeighable = false } = {}) {
  const numericValue = Number(value);
  if (!Number.isFinite(numericValue)) return String(value ?? "");
  return isWeighable ? numericValue.toFixed(3) : String(numericValue);
}
