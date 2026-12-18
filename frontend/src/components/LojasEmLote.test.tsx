import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api, type UserInfo } from "../lib/api";
import * as publicacao from "../lib/publicacaoLoja";
import { perfis } from "./apoioInteracoesDoPainel";
import { LojasEmLote } from "./LojasEmLote";

function dados(id: string, enabled = true): UserInfo {
  return {
    store_generation: { enabled, platform: "shopify", category: "info", format: "checkout" },
    logins: { shopify: { apps: { online_store: { domain: `${id}.myshopify.com` } } } },
  };
}

beforeEach(() => {
  vi.spyOn(api, "getUserInfo").mockImplementation(async id => dados(id));
  vi.spyOn(api, "statusGeracaoLoja").mockResolvedValue({ etapa: "idle" });
  vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
  vi.spyOn(api, "gerarLoja").mockResolvedValue({ etapa: "running" });
  vi.spyOn(publicacao, "publicarLoja").mockResolvedValue({ etapa: "running", publicando: true });
});
afterEach(() => { vi.restoreAllMocks(); });

it("ativa a configuração salva e isola falhas sem publicar nem repetir gerações", async () => {
  vi.mocked(api.getUserInfo).mockImplementation(async id => dados(id, id !== "a"));
  vi.mocked(api.statusGeracaoLoja).mockImplementation(async id => ({ etapa: id === "c" ? "running" : "idle" }));
  vi.mocked(api.gerarLoja).mockImplementation(async id => {
    if (id === "b") throw new Error("Faltam produtos");
    return { etapa: "running" };
  });
  render(<LojasEmLote perfis={perfis} operacao="Gerar loja" fechar={vi.fn()} />);
  const iniciar = await screen.findByText("Iniciar geração (2)");
  expect(api.saveUserInfo).not.toHaveBeenCalled();
  expect(api.gerarLoja).not.toHaveBeenCalled();
  fireEvent.click(iniciar);
  await screen.findByText("Concluir");
  expect(api.saveUserInfo).toHaveBeenCalledWith("a", dados("a"));
  expect(api.gerarLoja).toHaveBeenCalledTimes(2);
  expect(api.gerarLoja).not.toHaveBeenCalledWith("c");
  expect(screen.getByText("Faltam produtos")).toBeVisible();
  expect(screen.getByText("Geração em andamento")).toBeVisible();
  expect(publicacao.publicarLoja).not.toHaveBeenCalled();
});

it("só publica as versões revisadas após confirmação", async () => {
  vi.mocked(api.statusGeracaoLoja).mockImplementation(async id => ({
    etapa: "ready", shopify: "pronto", versao: `v-${id}`, pacote: true, desatualizada: id === "b",
  }));
  render(<LojasEmLote perfis={perfis} operacao="Publicar loja" fechar={vi.fn()} />);
  const iniciar = await screen.findByText("Publicar pela API (2)");
  expect(publicacao.publicarLoja).not.toHaveBeenCalled();
  expect(screen.getByText("Atualize a loja no perfil")).toBeVisible();
  fireEvent.click(iniciar);
  await screen.findByText("Concluir");
  expect(publicacao.publicarLoja).toHaveBeenCalledTimes(2);
  expect(publicacao.publicarLoja).toHaveBeenCalledWith("a", "v-a");
  expect(publicacao.publicarLoja).toHaveBeenCalledWith("c", "v-c");
  expect(api.gerarLoja).not.toHaveBeenCalled();
});

it("bloqueia domínios repetidos e perfis travados", async () => {
  vi.mocked(api.getUserInfo).mockResolvedValue(dados("mesma"));
  const lista = perfis.map(p => p.id === "c" ? { ...p, trava: { mac: "Outro", desde: "hoje" } } : p);
  render(<LojasEmLote perfis={lista} operacao="Gerar loja" fechar={vi.fn()} />);
  expect(await screen.findByText("Iniciar geração (0)")).toBeDisabled();
  expect(screen.getAllByText("Domínio repetido na seleção")).toHaveLength(2);
  expect(screen.getByText("Perfil bloqueado")).toBeVisible();
});
