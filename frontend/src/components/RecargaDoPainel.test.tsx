import "@testing-library/jest-dom/vitest";
import { cleanup, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { crmApi } from "../lib/crmApi";
import { botao, clicar, painel, perfis } from "./apoioInteracoesDoPainel";

function recarregar(dados = perfis) {
  const entrada = history.state;
  cleanup();
  history.replaceState(entrada, "");
  painel(dados);
}

afterEach(() => {
  cleanup();
  history.replaceState(null, "");
  vi.restoreAllMocks();
});

it("reabre Metas e a Lixeira com dados novos na mesma entrada do histórico", async () => {
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: null });
  history.replaceState({ outro: 42 }, "");
  painel();
  clicar("Metas");
  expect(botao("Metas")).toHaveAttribute("aria-current", "page");
  recarregar();
  expect(botao("Metas")).toHaveAttribute("aria-current", "page");
  clicar("Perfis");
  clicar("Lixeira");
  recarregar([{ ...perfis[0], name: "Atualizado", archived_at: "2026-12-01" }]);
  expect(screen.getByRole("heading", { name: "Lixeira" })).toBeVisible();
  expect(await screen.findByText("Atualizado")).toBeVisible();
  expect(history.state.outro).toBe(42);
});
