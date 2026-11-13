import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Heart, MapPin } from "lucide-react";
import { Link } from "react-router-dom";
import { searchProperties } from "../api/properties.js";
import { assetUrl } from "../api/client.js";
import { formatPrice, OPERATION_LABELS, operationPeriod, TYPE_LABELS } from "../constants.js";

/**
 * Carrusel "Recientemente alquiladas": prueba social en la home.
 * Se oculta si no hay al menos 2 propiedades alquiladas para publicar.
 */
export default function RentedCarousel() {
  const [items, setItems] = useState([]);
  const trackRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    searchProperties({ status: "alquilada", limit: 8, sort: "newest" })
      .then((res) => {
        if (!cancelled) setItems(res.items ?? []);
      })
      .catch(() => {
        if (!cancelled) setItems([]); // fallo silencioso: la home no debe romperse
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (items.length < 2) return null;

  const scrollBy = (dir) => {
    trackRef.current?.scrollBy({ left: dir * 320, behavior: "smooth" });
  };

  return (
    <section aria-label="Propiedades recientemente alquiladas" className="app-container pb-2 pt-10 md:pt-14">
      <div className="mb-4 flex items-end justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-brand-900 md:text-3xl">Recientemente alquiladas</h2>
          <p className="mt-1 text-sm text-slate-500">
            Publicaciones que ya concretaron su alquiler por dueño directo.
          </p>
        </div>
        <div className="hidden gap-2 sm:flex">
          <button
            onClick={() => scrollBy(-1)}
            aria-label="Anterior"
            className="grid h-9 w-9 place-items-center rounded-full border border-slate-200 bg-white text-slate-600 transition hover:border-brand-500 hover:text-brand-700"
          >
            <ChevronLeft size={18} />
          </button>
          <button
            onClick={() => scrollBy(1)}
            aria-label="Siguiente"
            className="grid h-9 w-9 place-items-center rounded-full border border-slate-200 bg-white text-slate-600 transition hover:border-brand-500 hover:text-brand-700"
          >
            <ChevronRight size={18} />
          </button>
        </div>
      </div>

      <div
        ref={trackRef}
        className="-mx-1 flex snap-x snap-mandatory gap-4 overflow-x-auto pb-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {items.map((p) => (
          <Link
            key={p.id}
            to={`/properties/${p.id}`}
            className="group w-64 shrink-0 snap-start overflow-hidden rounded-xl border border-slate-100 bg-white shadow-card transition duration-200 hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-card-hover"
          >
            <div className="relative aspect-[4/3] overflow-hidden">
              {p.primary_image_url ? (
                <img
                  src={assetUrl(p.primary_image_url)}
                  alt={p.title}
                  loading="lazy"
                  className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                />
              ) : (
                <div className="grid h-full w-full place-items-center bg-gradient-to-br from-brand-50 to-brand-100 text-brand-300">
                  <Heart size={38} strokeWidth={1.5} />
                </div>
              )}
              <span className="absolute left-2.5 top-2.5 rounded-md bg-blue-600/95 px-2.5 py-1 text-xs font-semibold text-white shadow-sm">
                Alquilada
              </span>
            </div>
            <div className="p-4">
              <div className="flex items-baseline gap-1">
                <span className="text-lg font-extrabold tracking-tight text-brand-900">
                  {formatPrice(p.currency, p.price)}
                </span>
                {operationPeriod(p.operation_type) && (
                  <span className="text-xs font-semibold text-brand-600">{operationPeriod(p.operation_type)}</span>
                )}
              </div>
              <p className="mt-1 truncate text-sm font-semibold text-slate-800">{p.title}</p>
              <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
                <MapPin size={13} strokeWidth={2} className="text-brand-600" />
                {TYPE_LABELS[p.property_type]} · {p.neighborhood}
              </p>
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}
