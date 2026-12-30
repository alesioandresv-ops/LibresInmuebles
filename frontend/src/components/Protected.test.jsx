import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { PublicOnly, RequireAuth, RequireOwner, RequireStaff } from "./Protected.jsx";

vi.mock("../context/AuthContext.jsx", () => ({
  useAuth: vi.fn(),
}));

import { useAuth } from "../context/AuthContext.jsx";

function withRouter(initialEntry, element) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/" element={<div>PAGINA_INICIO</div>} />
        <Route path="/login" element={<div>PAGINA_LOGIN</div>} />
        <Route path="/publicar" element={<div>PAGINA_PUBLICAR</div>} />
        <Route path="/moderacion" element={<div>PAGINA_MODERAR</div>} />
        <Route path="*" element={element} />
      </Routes>
    </MemoryRouter>
  );
}

const auth = {
  isAuthenticated: true,
  isOwner: true,
  isStaff: false,
  loading: false,
  sessionError: null,
  retrySession: vi.fn(),
  logout: vi.fn(),
};

beforeEach(() => {
  useAuth.mockReturnValue({ ...auth });
});

describe("RequireAuth", () => {
  it("mientras carga no renderiza nada", () => {
    useAuth.mockReturnValue({ ...auth, loading: true });
    const { container } = withRouter("/privada", <RequireAuth>privado</RequireAuth>);
    expect(container).toBeEmptyDOMElement();
  });

  it("con sesión muestra el contenido", () => {
    withRouter("/privada", <RequireAuth>contenido_privado</RequireAuth>);
    expect(screen.getByText("contenido_privado")).toBeInTheDocument();
  });

  it("sin sesión redirige al login", async () => {
    useAuth.mockReturnValue({ ...auth, isAuthenticated: false });
    withRouter("/privada", <RequireAuth>contenido_privado</RequireAuth>);
    expect(await screen.findByText("PAGINA_LOGIN")).toBeInTheDocument();
    expect(screen.queryByText("contenido_privado")).not.toBeInTheDocument();
  });

  it("con error transitorio de sesión no manda al login y ofrece Reintentar", async () => {
    const retrySession = vi.fn();
    useAuth.mockReturnValue({
      ...auth,
      isAuthenticated: false,
      sessionError: "El servidor está tardando en responder.",
      retrySession,
    });
    withRouter("/privada", <RequireAuth>contenido_privado</RequireAuth>);
    expect(screen.getByText("No pudimos verificar tu sesión")).toBeInTheDocument();
    expect(screen.queryByText("PAGINA_LOGIN")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(retrySession).toHaveBeenCalledTimes(1);
  });
});

describe("PublicOnly", () => {
  it("redirige a / si ya hay sesión", async () => {
    withRouter("/entrar", <PublicOnly>form_login</PublicOnly>);
    expect(await screen.findByText("PAGINA_INICIO")).toBeInTheDocument();
    expect(screen.queryByText("form_login")).not.toBeInTheDocument();
  });

  it("muestra el formulario a visitantes", () => {
    useAuth.mockReturnValue({ ...auth, isAuthenticated: false });
    withRouter("/entrar", <PublicOnly>form_login</PublicOnly>);
    expect(screen.getByText("form_login")).toBeInTheDocument();
  });

  it("con error transitorio de sesión muestra aviso de reconexión", () => {
    useAuth.mockReturnValue({
      ...auth,
      isAuthenticated: false,
      sessionError: "El servidor está arrancando.",
    });
    withRouter("/entrar", <PublicOnly>form_login</PublicOnly>);
    expect(screen.getByText("No pudimos verificar tu sesión")).toBeInTheDocument();
    expect(screen.queryByText("form_login")).not.toBeInTheDocument();
  });
});

describe("RequireOwner", () => {
  it("invita a activar el perfil de dueño a los buscadores", async () => {
    useAuth.mockReturnValue({ ...auth, isOwner: false });
    withRouter("/crear", <RequireOwner>solo_dueño</RequireOwner>);
    expect(await screen.findByText(/Activá tu perfil de Dueño Directo/i)).toBeInTheDocument();
    expect(screen.queryByText("solo_dueño")).not.toBeInTheDocument();
  });

  it("deja pasar al dueño", () => {
    withRouter("/crear", <RequireOwner>solo_dueño</RequireOwner>);
    expect(screen.getByText("solo_dueño")).toBeInTheDocument();
  });

  it("deja pasar al staff aunque no sea dueño", () => {
    useAuth.mockReturnValue({ ...auth, isOwner: false, isStaff: true });
    withRouter("/crear", <RequireOwner>solo_dueño</RequireOwner>);
    expect(screen.getByText("solo_dueño")).toBeInTheDocument();
  });

  it("no activa el perfil sin declaración ni título/autorización", () => {
    const becomeOwner = vi.fn();
    useAuth.mockReturnValue({ ...auth, isOwner: false, becomeOwner });
    withRouter("/crear", <RequireOwner>solo_dueño</RequireOwner>);

    const button = screen.getByRole("button", { name: /Activar perfil de dueño/i });
    expect(button).toBeDisabled();

    fireEvent.click(screen.getByRole("checkbox"));
    expect(button).toBeDisabled(); // falta responder "Sí" a la titularidad

    fireEvent.click(screen.getByLabelText("Sí"));
    expect(button).toBeEnabled();

    fireEvent.click(button);
    expect(becomeOwner).toHaveBeenCalledWith(true, true);
  });
});

describe("RequireStaff", () => {
  it("bloquea a quien no es staff", async () => {
    useAuth.mockReturnValue({ ...auth, isStaff: false });
    withRouter("/panel", <RequireStaff>panel_moderar</RequireStaff>);
    expect(await screen.findByText("PAGINA_INICIO")).toBeInTheDocument();
  });

  it("deja pasar al staff", () => {
    useAuth.mockReturnValue({ ...auth, isStaff: true });
    withRouter("/panel", <RequireStaff>panel_moderar</RequireStaff>);
    expect(screen.getByText("panel_moderar")).toBeInTheDocument();
  });
});