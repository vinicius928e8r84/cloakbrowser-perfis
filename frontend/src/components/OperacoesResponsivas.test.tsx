import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";
import { PaginaFinanceiro } from "./ResumoOperacao";
import { PaginaSync } from "./sync/PaginaSync";

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
});

it.each(["Receitas", "Despesas"])("permite alcançar a tabela de %s pelo teclado", aba => {
  render(<PaginaFinanceiro />);
  fireEvent.click(screen.getByRole("button", { name: aba }));
  const regiao = screen.getByRole("region", { name: "Lançamentos de " + aba.toLowerCase() });
  expect(regiao).toHaveAttribute("tabindex", "0");
  expect(within(regiao).getByRole("table")).toBeVisible();
  expect(within(regiao).getByRole("columnheader", { name: "Opções" })).toBeInTheDocument();
});

it("mantém o calendário no lugar até terminar o clique de cancelamento", () => {
  render(<PaginaFinanceiro />);
  fireEvent.click(screen.getByRole("button", { name: "Receitas" }));
  fireEvent.click(screen.getByRole("button", { name: "Adicionar receita" }));
  const vencimento = screen.getByRole("button", { name: "Calendário de Vencimento" });
  const cancelar = screen.getByRole("button", { name: "Cancelar" });
  fireEvent.click(vencimento);
  fireEvent.blur(vencimento, { relatedTarget: cancelar });
  expect(screen.getByRole("dialog", { name: "Calendário de Vencimento" })).toBeVisible();
  fireEvent.click(cancelar);
  expect(screen.queryByRole("dialog")).toBeNull();
});

it.each([
  ["Mapeamento", "Novo mapeamento"],
  ["Checkout Pool", "Adicionar checkout"],
  ["Sincronização", "Nova sincronização"],
] as const)("oferece cancelamento sem gravar alterações em %s", (secao, acao) => {
  render(<PaginaSync secao={secao} />);
  fireEvent.click(screen.getByRole("button", { name: acao }));
  const modal = screen.getByRole("dialog", { name: acao });
  fireEvent.click(within(modal).getByRole("button", { name: "Cancelar" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(sessionStorage.getItem("clocap.sync.preview.v1.demo-local")).toBeNull();
});
