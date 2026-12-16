import "@testing-library/jest-dom/vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { crmApi } from "../lib/crmApi";
import { simularGrupos } from "../lib/gruposDeTeste";
import { readGroups } from "../lib/localGroups";
import { clicar, grupo, painel } from "./apoioInteracoesDoPainel";

afterEach(() => vi.restoreAllMocks());

it("cria uma tag em Perfis sem exigir nem alterar um grupo", async () => {
  await simularGrupos({ ...grupo, groups: [], subdivisions: {}, tagsPastas: {} });
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: null });
  painel();
  clicar("Nova tag");
  fireEvent.change(screen.getByLabelText("Nova tag"), { target: { value: "Só em Perfis" } });
  clicar("Adicionar tag");
  expect(await screen.findByRole("button", { name: "Só em Perfis" })).toBeVisible();
  expect(readGroups().tagsPerfis?.map(t => t.tag)).toContain("Só em Perfis");
  expect(readGroups().tagsPastas).toEqual({});
});

it("grava uma nova tag individual apenas no perfil editado", async () => {
  await simularGrupos(grupo);
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: null });
  const update = painel();
  clicar("Editar tags de Alpha");
  fireEvent.change(screen.getByLabelText("Nova tag"), { target: { value: "Só no Alpha" } });
  clicar("Salvar");
  await waitFor(() => expect(update).toHaveBeenCalledWith("a", {
    tags: [{ tag: "Loja", color: null }, { tag: "Só no Alpha", color: "#0672ea" }],
  }));
  expect(readGroups().tagsPerfis).toEqual(grupo.tagsPerfis);
  expect(readGroups().tagsPastas).toEqual(grupo.tagsPastas);
});
