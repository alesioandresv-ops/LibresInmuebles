export const REVIEW_STATUS_LABELS = {
  pendiente: "Pendiente",
  aprobada: "Aprobada",
  rechazada: "Rechazada",
};

export const REVIEW_STATUS_STYLE = {
  pendiente: "bg-amber-50 text-amber-700 border-amber-200",
  aprobada: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rechazada: "bg-gray-100 text-gray-600 border-gray-200",
};

export const PROPERTY_STATUS_LABELS = {
  disponible: "Disponible",
  en_negociacion: "En negociación",
  finalizada: "Finalizada",
  vendida: "Vendida",
  alquilada: "Alquilada",
};

export const PROPERTY_STATUS_OPTIONS = [
  { value: "disponible", label: "Disponible" },
  { value: "en_negociacion", label: "En negociación" },
  { value: "finalizada", label: "Finalizada" },
  { value: "vendida", label: "Vendida" },
  { value: "alquilada", label: "Alquilada" },
];

export const PAYMENT_KIND_LABELS = {
  publicacion: "Publicación",
  destacado: "Destacado",
};

export const PAYMENT_STATUS_LABELS = {
  pendiente: "Pendiente",
  aprobado: "Aprobado",
  rechazado: "Rechazado",
};

export const REPORT_REASONS = [];

export function formatPrice(currency, price) {
  return `${currency} ${Number(price).toLocaleString("es-AR")}`;
}

export function formatDateTime(value) {
  if (!value) return "—";
  const d = new Date(value);
  return d.toLocaleString("es-AR");
}

export function isFeatured(featuredUntil) {
  if (!featuredUntil) return false;
  return new Date(featuredUntil) > new Date();
}