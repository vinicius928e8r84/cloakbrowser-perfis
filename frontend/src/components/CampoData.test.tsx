import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { dataLocal, exibirData } from "../lib/datasDoPainel";
import { CampoData, DataDoLancamento } from "./CampoData";
import { FiltroFinanceiro } from "./FiltroFinanceiro";

const botao = (name: string) => screen.getByRole("button", { name });
const digitar = (nome: string, value: string) => fireEvent.change(screen.getByLabelText(nome), { target: { value } });

it("conserva a data civil no formulário e rejeita dias inexistentes e datas incompletas", () => {
  render(<form aria-label="Receita"><DataDoLancamento name="data" rotulo="Vencimento" inicial="2024-02-29" required /></form>);
  const campo = screen.getByLabelText("Vencimento");
  const data = () => new FormData(screen.getByRole<HTMLFormElement>("form")).get("data");
  expect(campo).toHaveValue("29/02/2024");
  expect(data()).toBe("2024-02-29");
  for (const valor of ["29/02/2025", "31/04/2026", "13/04/20", "01/01/0000"]) {
    digitar("Vencimento", valor);
    expect(campo).toBeInvalid();
    expect(data()).toBe("");
  }
  digitar("Vencimento", "29022028");
  expect(campo).toHaveValue("29/02/2028");
  expect(data()).toBe("2028-02-29");
  digitar("Vencimento", "2026-12-31");
  expect(campo).toHaveValue("31/12/2026");
  expect(data()).toBe("2026-12-31");
  fireEvent.click(botao("Limpar Vencimento"));
  expect(campo).toBeInvalid();
  expect(data()).toBe("");
});

it("não envia um rascunho parcial ao salvar automaticamente o prazo", () => {
  const salvar = vi.fn();
  const { rerender } = render(<CampoData rotulo="Prazo" valor="2025-10-15" onChange={salvar} />);
  digitar("Prazo", "11");
  digitar("Prazo", "30132026");
  expect(salvar).not.toHaveBeenCalled();
  digitar("Prazo", "30112026");
  expect(salvar).toHaveBeenCalledWith("2026-11-30");
  rerender(<CampoData rotulo="Prazo" valor="2026-03-01" onChange={salvar} />);
  expect(screen.getByLabelText("Prazo")).toHaveValue("01/03/2026");
  fireEvent.click(botao("Limpar Prazo"));
  expect(salvar).toHaveBeenLastCalledWith("");
});

it("atravessa meses com o teclado e devolve o foco ao gatilho", () => {
  render(<DataDoLancamento rotulo="Prazo" inicial="2024-02-29" />);
  const gatilho = botao("Calendário de Prazo");
  fireEvent.keyDown(screen.getByLabelText("Prazo"), { key: "ArrowDown", altKey: true });
  expect(botao("29 de fevereiro de 2024")).toHaveFocus();
  fireEvent.keyDown(botao("29 de fevereiro de 2024"), { key: "ArrowRight" });
  expect(botao("1 de março de 2024")).toHaveFocus();
  fireEvent.click(botao("1 de março de 2024"));
  expect(screen.getByLabelText("Prazo")).toHaveValue("01/03/2024");
  expect(gatilho).toHaveFocus();
  fireEvent.click(gatilho);
  fireEvent.keyDown(botao("1 de março de 2024"), { key: "Escape" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(gatilho).toHaveFocus();
  fireEvent.click(gatilho);
  fireEvent.click(botao("Hoje"));
  expect(screen.getByLabelText("Prazo")).toHaveValue(exibirData(dataLocal(new Date())));
  fireEvent.click(gatilho);
  fireEvent.click(botao("Limpar data"));
  expect(screen.getByLabelText("Prazo")).toBeValid();
});

it("impõe limites por dia e mês na escolha e na digitação", () => {
  render(<DataDoLancamento rotulo="Data efetiva" inicial="2026-04-11" min="2026-04-10" max="2026-04-15" />);
  fireEvent.click(botao("Calendário de Data efetiva"));
  for (const nome of ["Mês anterior", "Próximo mês", "9 de abril de 2026", "16 de abril de 2026"]) {
    expect(botao(nome)).toBeDisabled();
  }
  expect(botao("10 de abril de 2026")).toBeEnabled();
  fireEvent.click(botao("15 de abril de 2026"));
  expect(screen.getByLabelText("Data efetiva")).toHaveValue("15/04/2026");
  digitar("Data efetiva", "16042026");
  expect(screen.getByLabelText("Data efetiva")).toBeInvalid();
  expect(screen.getByText("Use uma data até 15/04/2026.")).toBeVisible();
});

it("só aplica intervalos completos em ordem e mantém o diálogo ao fechar um calendário", () => {
  const aplicar = vi.fn();
  render(<FiltroFinanceiro moeda={null} periodo={{ nome: "Hoje", inicio: "2026-02-05", fim: "2026-02-05" }} aplicar={aplicar} />);
  digitar("Filtro de período", "Personalizado");
  fireEvent.click(botao("Calendário de Data final"));
  expect(botao("4 de fevereiro de 2026")).toBeDisabled();
  fireEvent.keyDown(botao("5 de fevereiro de 2026"), { key: "Escape" });
  expect(screen.getByRole("dialog", { name: "Período personalizado" })).toBeVisible();
  for (const valor of ["04/02/2026", "06/02", ""]) {
    digitar("Data final", valor);
    fireEvent.click(botao("Aplicar período"));
    expect(aplicar).not.toHaveBeenCalled();
  }
  digitar("Data final", "08022026");
  fireEvent.click(botao("Aplicar período"));
  expect(aplicar).toHaveBeenCalledWith({ nome: "Personalizado", inicio: "2026-02-05", fim: "2026-02-08" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});
