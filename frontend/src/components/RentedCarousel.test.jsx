import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import RentedCarousel from "./RentedCarousel.jsx";

const PROP = (id, overrides = {}) => ({
  id,
  title: `Propiedad ${id}`,
  price: "50000.00",
  currency: "ARS",
  operation_type: "alquiler_permanente",
  property_type: "casa",
  neighborhood: "Centro",
  primary_image_url: null,
  featured_until: null,
  status: "alquilada",
  ...overrides,
});

vi.mock("../api/properties.js", () => ({
  searchProperties: vi.fn(),
}));
vi.mock("../api/client.js", () => ({
  assetUrl: (u) => u ?? null,
}));

import { searchProperties } from "../api/properties.js";

beforeEach(() => {
  searchProperties.mockReset();
});
afterEach(() => {
  cleanup();
});

function renderCarousel() {
  return render(
    <MemoryRouter>
      <RentedCarousel />
    </MemoryRouter>
  );
}

describe("RentedCarousel", () => {
  it("con menos de 2 alquiladas no renderiza nada", async () => {
    searchProperties.mockResolvedValue({ items: [PROP(1)] });
    const { container } = renderCarousel();
    await vi.waitFor(() => expect(searchProperties).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
    expect(searchProperties).toHaveBeenCalledWith({ status: "alquilada", limit: 8, sort: "newest" });
  });

  it("con 2+ alquiladas muestra título y tarjetas", async () => {
    searchProperties.mockResolvedValue({ items: [PROP(1), PROP(2)] });
    renderCarousel();
    expect(await screen.findByRole("heading", { name: /recientemente alquiladas/i })).toBeInTheDocument();
    expect(screen.getAllByText("Alquilada")).toHaveLength(2);
  });

  it("si la API falla no rompe la home (silencioso)", async () => {
    searchProperties.mockRejectedValue(new Error("network"));
    const { container } = renderCarousel();
    await vi.waitFor(() => expect(searchProperties).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
  });
});
