import { Home, Mail, MapPin } from "lucide-react";
import { Link } from "react-router-dom";
import { whatsappUrl } from "../lib/whatsapp.js";

function InstagramIcon({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <rect x="2" y="2" width="20" height="20" rx="5" />
      <circle cx="12" cy="12" r="4" />
      <circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}

function FacebookIcon({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z" />
    </svg>
  );
}

function XIcon({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      <path d="M18.9 2h3.7l-8.1 9.3L24 22h-7.5l-5.9-7.7L3.8 22H.1l8.7-9.9L0 2h7.7l5.3 7 5.9-7Z" />
    </svg>
  );
}

const INSTAGRAM_URL = "https://www.instagram.com/libreinmuebles";
const WHATSAPP_NUMBER = "5493772468309";

const SOCIALS = [
  { label: "Instagram", icon: InstagramIcon, href: INSTAGRAM_URL },
  { label: "Facebook", icon: FacebookIcon, href: null },
  { label: "X (Twitter)", icon: XIcon, href: null },
];

function WhatsAppIcon({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      <path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2 22l5.25-1.38a9.9 9.9 0 0 0 4.79 1.22h.01c5.46 0 9.9-4.45 9.9-9.91 0-2.65-1.03-5.14-2.9-7.01A9.82 9.82 0 0 0 12.04 2Zm5.8 14.03c-.25.69-1.44 1.32-1.98 1.37-.53.05-1.03.24-3.47-.73-2.93-1.16-4.77-4.2-4.91-4.39-.14-.19-1.16-1.55-1.16-2.96 0-1.4.73-2.09 1-2.38.25-.29.55-.36.73-.36.19 0 .37 0 .53.01.17.01.4-.06.62.48.24.56.79 1.94.86 2.08.07.14.11.31.02.5-.1.19-.15.31-.29.48-.14.17-.3.38-.43.51-.14.14-.29.29-.13.58.17.29.75 1.24 1.61 2.01 1.11.99 2.04 1.3 2.33 1.44.29.14.46.12.63-.07.17-.19.72-.84.92-1.13.19-.29.38-.24.65-.14.26.09 1.68.79 1.97.94.29.14.48.22.55.34.07.12.07.72-.18 1.42Z" />
    </svg>
  );
}

export default function Footer() {
  return (
    <footer className="bg-brand-900 text-brand-100">
      <div className="app-container grid gap-10 py-12 md:grid-cols-3 md:py-16">
        <div>
          <Link to="/" className="flex items-center gap-2">
            <span className="grid h-9 w-9 place-items-center rounded-lg bg-brand-600 text-white">
              <Home size={20} strokeWidth={2.2} />
            </span>
            <span className="text-lg font-bold text-white">
              Libre<span className="text-accent-400">Inmuebles</span>
            </span>
          </Link>
          <p className="mt-4 max-w-xs text-sm leading-relaxed text-brand-200">
            Publicá y buscá inmuebles en Paso de los Libres conectando dueños directos con interesados, sin
            intermediarios ni comisiones.
          </p>
        </div>

        <nav aria-label="Enlaces del sitio" className="md:justify-self-center">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-white">Secciones</h3>
          <ul className="mt-4 space-y-3 text-sm">
            <li>
              <Link to="/" className="transition hover:text-white">
                Inicio
              </Link>
            </li>
            <li>
              <Link to="/publicar" className="transition hover:text-white">
                Publicar inmueble
              </Link>
            </li>
            <li>
              <Link to="/legal" className="transition hover:text-white">
                Modelos de contratos
              </Link>
            </li>
          </ul>
        </nav>

        <div className="md:justify-self-end">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-white">Paso de los Libres, Corrientes</h3>
          <p className="mt-4 flex items-center gap-2 text-sm text-brand-200">
            <MapPin size={16} className="text-accent-400" />
            Paso de los Libres, Corrientes, Argentina
          </p>
          <p className="mt-2 flex items-center gap-2 text-sm text-brand-200">
            <Mail size={16} className="text-accent-400" />
            soportelibreinmuebles@gmail.com
          </p>
          <a
            href={whatsappUrl(WHATSAPP_NUMBER, "Hola LibreInmuebles, tengo una consulta.")}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-2 flex items-center gap-2 text-sm text-brand-200 transition hover:text-white"
          >
            <WhatsAppIcon size={16} />
            WhatsApp: +54 9 377 468-309
          </a>
          <div className="mt-5 flex items-center gap-3">
            {SOCIALS.map(({ label, icon: Icon, href }) => (
              <a
                key={label}
                href={href || "#"}
                target={href ? "_blank" : undefined}
                rel={href ? "noopener noreferrer" : undefined}
                aria-label={label}
                className="grid h-9 w-9 place-items-center rounded-lg bg-white/10 text-brand-100 transition hover:bg-brand-600 hover:text-white"
              >
                <Icon />
              </a>
            ))}
          </div>
        </div>
      </div>

      <div className="border-t border-white/10">
        <div className="app-container flex flex-col items-center justify-between gap-3 py-5 text-xs text-brand-300 sm:flex-row">
          <p>© {new Date().getFullYear()} LibreInmuebles — Dueño Directo</p>
          <nav className="flex items-center gap-5">
            <Link to="/terminos" className="transition hover:text-white">
              Términos y condiciones
            </Link>
            <Link to="/privacidad" className="transition hover:text-white">
              Política de privacidad
            </Link>
          </nav>
        </div>
      </div>
    </footer>
  );
}