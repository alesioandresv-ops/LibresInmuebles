import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";

const register = vi.fn();
const navigate = vi.fn();

vi.mock("../context/AuthContext.jsx", () => ({
  useAuth: () => ({ register }),
}));
vi.mock("../hooks/usePageTitle.js", () => ({ default: () => {} }));
vi.mock("react-router-dom", () => ({
  useNavigate: () => navigate,
  useLocation: () => ({ state: null }),
  Link: ({ children, ...props }) => <a {...props}>{children}</a>,
}));

import Register from "./Register.jsx";

function fillCommon() {
  fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Ana" } });
  fireEvent.change(screen.getByLabelText("Apellido"), { target: { value: "Lopez" } });
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "ana@example.com" } });
  fireEvent.change(screen.getByLabelText(/Contraseña/), { target: { value: "clave-segura-123" } });
  fireEvent.change(screen.getByLabelText(/Teléfono/), { target: { value: "3782456789" } });
  fireEvent.click(screen.getByLabelText(/Términos y Condiciones/));
}

beforeEach(() => {
  register.mockReset();
  navigate.mockReset();
});

describe("Register", () => {
  it("para quien solo busca el teléfono es opcional y no pide declaración", () => {
    render(<Register />);
    fillCommon();

    expect(screen.queryByText(/Declaro bajo juramento/)).not.toBeInTheDocument();
    const button = screen.getByRole("button", { name: "Crear cuenta" });
    fireEvent.change(screen.getByLabelText(/Teléfono/), { target: { value: "" } });
    expect(button).toBeEnabled();

    fireEvent.click(button);
    expect(register).toHaveBeenCalledWith(
      expect.objectContaining({
        role: "buscador",
        phone: "",
        declaration_titular: false,
        has_title_or_authorization: false,
      })
    );
  });

  it("para dueños exige teléfono, declaración y respuesta 'Sí' sobre título/autorización", () => {
    render(<Register />);
    fillCommon();
    fireEvent.change(screen.getByLabelText("Quiero…"), { target: { value: "propietario" } });

    const button = screen.getByRole("button", { name: "Crear cuenta" });
    expect(button).toBeDisabled();

    fireEvent.click(screen.getByLabelText(/Declaro bajo juramento/));
    expect(button).toBeDisabled();

    fireEvent.click(screen.getByLabelText("Sí"));
    expect(button).toBeEnabled();
    // Teléfono sigue siendo obligatorio para dueño
    fireEvent.change(screen.getByLabelText(/Teléfono/), { target: { value: "" } });
    expect(button).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Teléfono/), { target: { value: "3782456789" } });
    expect(button).toBeEnabled();

    fireEvent.click(button);
    expect(register).toHaveBeenCalledWith(
      expect.objectContaining({
        role: "propietario",
        phone: "3782456789",
        declaration_titular: true,
        has_title_or_authorization: true,
      })
    );
  });

  it("con 'No' en título/autorización no permite crear cuenta de dueño", () => {
    render(<Register />);
    fillCommon();
    fireEvent.change(screen.getByLabelText("Quiero…"), { target: { value: "propietario" } });
    fireEvent.click(screen.getByLabelText(/Declaro bajo juramento/));
    fireEvent.click(screen.getByLabelText("No"));

    expect(screen.getByText(/Sin título de propiedad o autorización no podés publicar/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Crear cuenta" })).toBeDisabled();
  });
});
