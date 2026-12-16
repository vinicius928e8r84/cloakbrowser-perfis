import "@testing-library/jest-dom/vitest";
import { useState } from "react";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { GuiaVisual } from "./GuiaVisual";
import { ModalDoPainel } from "./ModalDoPainel";

afterEach(cleanup);

it.each([
  ["Compacta · 440 px", "compacto", "Renomear grupo"],
  ["Padrão · 540 px", "padrao", "Editar grupo"],
  ["Ampla · 680 px", "amplo", "Editar detalhes do grupo"],
])("mantém título, fechamento e ordem das ações em %s", (nome, tamanho, titulo) => {
  render(<GuiaVisual componentes navegar={vi.fn()} />);
  const origem = screen.getByRole("button", { name: nome });
  origem.focus();
  fireEvent.click(origem);
  const janela = screen.getByRole("dialog", { name: titulo });
  expect(janela).toHaveAttribute("data-tamanho", tamanho);
  const modal = within(janela);
  expect(modal.getByRole("heading", { level: 2, name: titulo })).toBeVisible();
  const botoes = Array.from(janela.querySelectorAll("footer button"), botao => botao.textContent);
  expect(botoes).toEqual(["Cancelar", "Salvar"]);
  const campo = modal.getByLabelText("Nome do grupo");
  expect(campo).toHaveFocus();
  fireEvent.change(campo, { target: { value: "Outro nome" } });
  fireEvent.click(modal.getByRole("button", { name: "Cancelar" }));
  expect(origem).toHaveFocus();
  fireEvent.click(origem);
  const reaberta = within(screen.getByRole("dialog", { name: titulo }));
  expect(reaberta.getByLabelText("Nome do grupo")).toHaveValue("Estúdio");
  fireEvent.click(reaberta.getByRole("button", { name: "Fechar" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(origem).toHaveFocus();
});

it("fecha apenas a janela de cima e devolve o foco à ação anterior", () => {
  const fechar = vi.fn();
  function Exemplo() {
    const [aberto, abrir] = useState(false);
    return <ModalDoPainel title="Despesa" onClose={fechar}>
      <button onClick={() => abrir(true)}>Adicionar conta</button>
      {aberto && <ModalDoPainel title="Conta" onClose={() => abrir(false)}>
        <div className="campos-modal"><input aria-label="Nome" /></div>
      </ModalDoPainel>}
    </ModalDoPainel>;
  }
  render(<Exemplo />);
  const principal = screen.getByRole("dialog", { name: "Despesa" });
  const origem = screen.getByRole("button", { name: "Adicionar conta" });
  origem.focus();
  fireEvent.click(origem);
  expect(principal).toHaveAttribute("data-coberto");
  expect(screen.getByLabelText("Nome")).toHaveFocus();
  fireEvent(screen.getByRole("dialog", { name: "Conta" }), new Event("cancel", { cancelable: true }));
  expect(fechar).not.toHaveBeenCalled();
  expect(principal).not.toHaveAttribute("data-coberto");
  expect(origem).toHaveFocus();
});
