import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { TabelaConexoes } from "./TabelaConexoes";

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it.each(["perfil", "manual"])("edita a conexão %s pelo lápis", async origem => {
  const dados = { nome: "Loja", formato: "vitrine", domain: "loja.myshopify.com", client_id: "demo-id", client_secret: "demo-secret" };
  vi.spyOn(api, "getUserInfo").mockResolvedValue({ logins: { shopify: { apps: { redirect: dados } } } });
  const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => dados });
  vi.stubGlobal("fetch", fetch);
  const atualizar = vi.fn();
  const id = origem === "perfil" ? "p1" : "";
  render(<TabelaConexoes linhas={[{ plataforma: "Shopify", id, nome: dados.nome, formato: "vitrine", dominio: dados.domain, cadastrada: !id }]}
    atualizar={atualizar} onEdit={vi.fn()} autorizar={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Editar · Loja" }));
  expect(await screen.findByRole("dialog", { name: "Editar conexão" })).toBeVisible();
  for (const [label, value] of Object.entries({ Nome: dados.nome, Tipo: dados.formato, "Domínio Shopify": dados.domain,
    "Client ID": dados.client_id, "Client Secret": dados.client_secret })) expect(screen.getByLabelText(label)).toHaveValue(value);
  expect(screen.getByLabelText("Client Secret")).toHaveAttribute("type", "password");
  fireEvent.change(screen.getByLabelText("Nome"), { target: { value: "Loja editada" } });
  fireEvent.click(screen.getByRole("button", { name: "Salvar alterações" }));
  await waitFor(() => expect(atualizar).toHaveBeenCalledOnce());
  const rota = id ? "/perfis/p1" : "/manual/" + dados.domain;
  expect(fetch).toHaveBeenCalledWith("/api/conexoes/shopify" + rota, expect.objectContaining({
    method: "PUT", body: JSON.stringify({ ...dados, nome: "Loja editada" }),
  }));
});
