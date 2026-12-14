import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { NovaConexao, type PerfilRedirect } from "./NovaConexao";

afterEach(() => vi.unstubAllGlobals());

function abrir(perfis: PerfilRedirect[] = []) {
  const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ dominio: "teste.myshopify.com" }) });
  vi.stubGlobal("fetch", fetch);
  render(<NovaConexao perfis={perfis} carregando={false} falhas={false} fechar={vi.fn()} recarregar={vi.fn()} salvar={vi.fn()} />);
  return fetch;
}

it("usa o formato do perfil e exige escolha quando falta", () => {
  const fetch = abrir([{ id: "a", nome: "Loja A", formato: "vitrine", cadastrado: false },
    { id: "b", nome: "Loja B", cadastrado: false }, { id: "c", nome: "Loja C", cadastrado: true }]);
  fireEvent.click(screen.getByRole("button", { name: "Selecionar perfil" }));
  const seletor = screen.getByLabelText("Perfil com Redirect");
  expect(screen.getByRole("option", { name: /Loja C/ })).toBeDisabled();
  fireEvent.change(seletor, { target: { value: "b" } });
  expect(screen.getByLabelText("Formato da conexão")).toBeRequired();
  expect(screen.getByRole("button", { name: "Conectar Shopify" })).toBeDisabled();
  fireEvent.change(seletor, { target: { value: "a" } });
  expect(screen.queryByLabelText("Formato da conexão")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Conectar Shopify" }));
  expect(fetch).toHaveBeenCalledWith("/api/conexoes/shopify/perfis/a", expect.objectContaining({ body: '{"formato":"vitrine"}' }));
});

it("envia os dados manuais do app com o formato escolhido", () => {
  const fetch = abrir();
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", Object.assign(Object.create(navigator), { clipboard: { writeText } }));
  fireEvent.click(screen.getByRole("button", { name: "Conexão manual" }));
  for (const rotulo of ["URL", "Escopos"]) {
    const campo = screen.getByLabelText(rotulo) as HTMLInputElement;
    fireEvent.click(screen.getByRole("button", { name: "Copiar " + rotulo }));
    expect(writeText).toHaveBeenLastCalledWith(campo.value);
  }
  for (const [campo, value] of [["Nome", "Loja A"], ["Tipo", "checkout"], ["Domínio Shopify", "teste.myshopify.com"], ["Client ID", "id"],
    ["Client Secret", "segredo"]]) {
    fireEvent.change(screen.getByLabelText(campo!), { target: { value } });
  }
  fireEvent.click(screen.getByRole("button", { name: "Conectar Shopify" }));
  expect(fetch).toHaveBeenCalledWith("/api/conexoes/shopify/manual", expect.objectContaining({
    body: JSON.stringify({ nome: "Loja A", formato: "checkout", domain: "teste.myshopify.com", client_id: "id", client_secret: "segredo" }),
  }));
});
