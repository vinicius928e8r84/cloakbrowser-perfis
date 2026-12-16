import { simularGrupos } from "../lib/gruposDeTeste";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { crmApi } from "../lib/crmApi";

import { botao, clicar, grupo, painel, perfis } from "./apoioInteracoesDoPainel";

beforeEach(async () => {
  localStorage.clear();
  await simularGrupos(grupo);
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: null });
});
afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

it("mantém grupos independentes em Perfis, Tarefas, Membros e Metas", async () => {
  await simularGrupos({ ...grupo, members: {
    Equipe: [{ email: "membro@exemplo.test", role: "Membro", addedAt: "" }],
  } });
  painel();
  const menu = within(screen.getByRole("navigation", {name: "Seções do painel"}));
  const ir = (nome: string) => fireEvent.click(menu.getByRole("button", {name: nome}));
  const topo = within(screen.getAllByRole("banner")[0]);
  const escolher = (atual: string, proximo: string) => {
    fireEvent.click(topo.getByRole("button", {name: atual}));
    fireEvent.click(within(screen.getByRole("region", {name: "Grupos"})).getByRole("button", {name: proximo}));
  };
  clicar("Todos os grupos");
  clicar("Equipe");
  clicar("Equipe / Norte");
  ir("Tarefas");
  escolher("Todos os grupos", "Geral");
  ir("Membros");
  await screen.findByRole("heading", { name: "Equipe", level: 3 });
  escolher("Todos os grupos", "Equipe");
  ir("Metas");
  escolher("Todos os grupos", "Geral");
  ir("Tarefas");
  escolher("Geral", "Equipe");
  ir("Metas");
  expect(topo.getByRole("button", {name: "Geral"})).toBeVisible();
  ir("Membros");
  await screen.findByRole("heading", { name: "Equipe", level: 3 });
  escolher("Equipe", "Todos os grupos");
  ir("Perfis");
  expect(botao("Equipe / Norte")).toBeVisible();
  expect(botao("Gama")).toBeVisible();
  ir("Tarefas");
  expect(topo.getByRole("button", {name: "Equipe"})).toBeVisible();
  ir("Membros");
  expect(topo.getByRole("button", {name: "Todos os grupos"})).toBeVisible();
});

it("compartilha a operação entre Operações, Financeiro, Sync e Marketing", () => {
  painel();
  const menu = within(screen.getByRole("navigation", { name: "Seções do painel" }));
  const ir = (nome: string) => fireEvent.click(menu.getByRole("button", { name: nome }));
  ir("Operações");
  fireEvent.click(within(screen.getByRole("listitem", { name: "Demonstração 2" })).getByRole("button", { name: "Ativar" }));
  ir("Financeiro");
  clicar("Demonstração 2");
  clicar("Demonstração local");
  fireEvent.click(menu.getByText("Sync"));
  fireEvent.click(menu.getByText("Marketing"));
  for (const secao of ["Produtos", "Sincronização", "Mapeamento", "Comparação", "Checkout Pool", "Script", "Clientes", "Pop-up", "Fluxos", "E-mail", "SMS"]) {
    ir(secao);
    expect(botao("Demonstração local")).toBeVisible();
  }
  clicar("Demonstração local");
  clicar("Todas as operações");
  ir("Operações");
  expect(botao("Todas as operações")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Ativa" })).toBeNull();
});

it("só apaga o perfil da lixeira depois de confirmar pelo nome", async () => {
  const { api } = await import("../lib/api");
  const apagar = vi.spyOn(api, "purgeProfile").mockResolvedValue({ ok: true });
  painel([{ ...perfis[0], archived_at: "2026-12-01" }]);
  clicar("Lixeira");
  clicar("Apagar Alpha permanentemente");
  clicar("Cancelar");
  expect(apagar).not.toHaveBeenCalled();
  clicar("Apagar Alpha permanentemente");
  clicar("Apagar permanentemente");
  await waitFor(() => expect(apagar).toHaveBeenCalledWith("a"));
});

it("confirma uma vez e apaga apenas os perfis marcados na lixeira", async () => {
  const { api } = await import("../lib/api");
  const apagar = vi.spyOn(api, "purgeProfile").mockResolvedValue({ ok: true });
  painel(perfis.map(p => ({ ...p, archived_at: "2026-12-01" })));
  clicar("Lixeira");
  for (const nome of ["Alpha", "Beta"]) fireEvent.click(screen.getByLabelText("Selecionar " + nome));
  clicar("Apagar permanentemente");
  const dialogo = () => screen.getByRole("dialog", { name: "Apagar 2 perfis permanentemente?" });
  expect(dialogo()).toHaveTextContent("Alpha");
  expect(dialogo()).toHaveTextContent("Beta");
  expect(dialogo()).not.toHaveTextContent("Gama");
  clicar("Cancelar");
  expect(apagar).not.toHaveBeenCalled();
  clicar("Apagar permanentemente");
  fireEvent.click(within(dialogo()).getByRole("button", { name: "Apagar permanentemente" }));
  await waitFor(() => expect(screen.getByText("2 perfis apagados permanentemente.")).toBeVisible());
  expect(apagar.mock.calls).toEqual([["a"], ["b"]]);
});
