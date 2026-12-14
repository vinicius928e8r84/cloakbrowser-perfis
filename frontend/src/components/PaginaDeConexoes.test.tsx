import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { api, type Profile } from "../lib/api";
import { PaginaDeConexoes } from "./PaginaDeConexoes";

it("lista Shopify com Redirect e ignora logins avulsos e lojas web", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ cadastros: [], desvinculados: [] }) }));
  vi.spyOn(api, "getUserInfo").mockImplementation(async id => ({
    store_generation: { enabled: true, category: "info", platform: id === "1" ? "shopify" : "web", format: id === "1" ? "checkout" : "vitrine" },
    logins: { stripe: { email: "teste@example.com" }, shopify: id === "1" ? { apps: { redirect: { domain: "loja.myshopify.com", client_id: "id", client_secret: "teste" } } } : { email: "teste@example.com" } },
  }));
  const perfis = [{ id: "1", name: "Loja A" }, { id: "2", name: "Loja B" }] as Profile[];
  render(<PaginaDeConexoes perfis={perfis} onEdit={() => {}} />);
  expect(await screen.findAllByRole("rowheader")).toHaveLength(1);
  expect(screen.getAllByRole("columnheader").map(th => th.textContent)).toEqual(["Nome", "Domínio", "API Shopify", "Auth", "Produtos", "Status", "Ações"]);
  fireEvent.change(screen.getByLabelText("Formato"), { target: { value: "checkout" } });
  expect(screen.getAllByRole("rowheader")).toHaveLength(1);
  fireEvent.change(screen.getByLabelText("Plataforma"), { target: { value: "Shopify" } });
  expect(screen.getByRole("rowheader")).toHaveTextContent("Loja A");
  expect(screen.queryByText("Stripe")).toBeNull();
  fireEvent.change(screen.getByLabelText("Formato"), { target: { value: "vitrine" } });
  expect(screen.getByText("Nenhuma conexão corresponde aos filtros.")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Limpar filtros" }));
  expect(screen.getAllByRole("rowheader")).toHaveLength(1);
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
