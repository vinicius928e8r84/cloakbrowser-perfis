import "@testing-library/jest-dom/vitest";
import { useState } from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { LayoutGrid, List } from "lucide-react";
import { expect, it, vi } from "vitest";
import { Segmentado } from "./Segmentado";

function Opcoes({ abas = false }: { abas?: boolean }) {
  const [aba, definir] = useState("Conta");
  return <Segmentado rotulo="Seções da loja" abas={abas} itens={["Conta", "Marca", "Produtos", "Resultado"]}
    desativado={nome => nome === "Marca"} valor={aba} alterar={definir} />;
}

it("mantém uma única aba no percurso do Tab e pula opções indisponíveis ao mover o foco", () => {
  render(<Opcoes abas />);
  const grupo = within(screen.getByRole("tablist", { name: "Seções da loja" }));
  const conta = grupo.getByRole("tab", { name: "Conta", selected: true });
  const produtos = grupo.getByRole("tab", { name: "Produtos" });
  expect(grupo.getByRole("tab", { name: "Marca" })).toBeDisabled();
  expect(conta.tabIndex).toBe(0);
  expect(produtos.tabIndex).toBe(-1);
  conta.focus();
  fireEvent.keyDown(conta, { key: "ArrowRight" });
  expect(produtos).toHaveFocus();
  expect(produtos).toHaveAttribute("aria-selected", "true");
  expect(produtos).not.toHaveAttribute("aria-pressed");
  expect(produtos.tabIndex).toBe(0);
  expect(conta.tabIndex).toBe(-1);
  fireEvent.keyDown(produtos, { key: "ArrowLeft" });
  expect(conta).toHaveFocus();
  expect(conta).toHaveAttribute("aria-selected", "true");
});

it("mantém os botões de filtro acessíveis por Tab e oferece navegação circular, Home e End", () => {
  render(<Opcoes />);
  const grupo = within(screen.getByRole("group", { name: "Seções da loja" }));
  const inicio = grupo.getByRole("button", { name: "Conta", pressed: true });
  const fim = grupo.getByRole("button", { name: "Resultado" });
  expect(fim.tabIndex).toBe(0);
  fireEvent.keyDown(inicio, { key: "ArrowLeft" });
  expect(fim).toHaveFocus();
  expect(fim).toHaveAttribute("aria-pressed", "true");
  fireEvent.keyDown(fim, { key: "ArrowRight" });
  expect(inicio).toHaveFocus();
  fireEvent.keyDown(inicio, { key: "End" });
  expect(fim).toHaveFocus();
  fireEvent.keyDown(fim, { key: "Home" });
  expect(inicio).toHaveFocus();
  expect(inicio).not.toHaveAttribute("aria-selected");
});

it("nomeia os ícones e não envia o formulário nem captura atalhos do navegador", () => {
  const enviar = vi.fn();
  const alterar = vi.fn();
  render(<form onSubmit={enviar}>
    <Segmentado rotulo="Visualização" itens={[false, true]} valor={false} alterar={alterar}
      texto={grade => grade ? "Cartões" : "Lista"} icone={grade => grade ? LayoutGrid : List} />
  </form>);
  const opcao = screen.getByRole("button", { name: "Lista" });
  expect(fireEvent.keyDown(opcao, { key: "ArrowRight", altKey: true })).toBe(true);
  expect(alterar).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Cartões" }));
  expect(alterar).toHaveBeenCalledWith(true);
  expect(enviar).not.toHaveBeenCalled();
});

it("preserva uma entrada por teclado mesmo se a aba selecionada ficar indisponível", () => {
  render(<Segmentado abas rotulo="Etapas" itens={["Início", "Detalhes", "Resumo"]} valor="Detalhes"
    desativado={valor => valor === "Detalhes"} alterar={vi.fn()} />);
  expect(screen.getByRole("tab", { name: "Detalhes" })).toBeDisabled();
  expect(screen.getByRole("tab", { name: "Início" }).tabIndex).toBe(0);
  expect(screen.getByRole("tab", { name: "Resumo" }).tabIndex).toBe(-1);
});
