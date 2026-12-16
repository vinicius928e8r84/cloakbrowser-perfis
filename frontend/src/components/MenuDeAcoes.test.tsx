import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { SeletorDoTopo } from "./SeletorDoTopo";

afterEach(cleanup);

function exemplo(excluir = vi.fn()) {
  return <MenuDeAcoes rotulo="Opções de demonstração" itens={[
    { title: "Editar", action: vi.fn() },
    { title: "Duplicar", action: vi.fn(), disabled: true },
    { title: "Excluir", action: excluir, perigo: true, separador: true },
  ]} />;
}

const gatilho = () => screen.getByRole("button", { name: "Opções de demonstração" });
const menu = () => screen.getByRole("group", { name: "Opções de demonstração" });

it("navega em ambos os sentidos sem selecionar ações indisponíveis e devolve o foco", () => {
  const excluir = vi.fn();
  render(exemplo(excluir));
  fireEvent.keyDown(gatilho(), { key: "ArrowUp" });
  const editar = within(menu()).getByText("Editar").closest("button");
  const ultima = within(menu()).getByRole("button", { name: "Excluir" });
  expect(ultima).toHaveFocus();
  expect(ultima).toHaveAttribute("data-perigo");
  expect(ultima).toHaveAttribute("data-separador");
  fireEvent.keyDown(ultima, { key: "ArrowDown" });
  expect(editar).toHaveFocus();
  fireEvent.keyDown(menu(), { key: "ArrowUp" });
  expect(ultima).toHaveFocus();
  fireEvent.keyDown(menu(), { key: "Home" });
  expect(editar).toHaveFocus();
  fireEvent.keyDown(menu(), { key: "End" });
  expect(ultima).toHaveFocus();
  fireEvent.click(ultima);
  expect(excluir).toHaveBeenCalledTimes(1);
  expect(gatilho()).toHaveFocus();
  expect(gatilho()).toHaveAttribute("aria-expanded", "false");
});

it("mantém o seletor de grupos ao abrir ações e fecha apenas o nível ativo com Escape", () => {
  render(<SeletorDoTopo rotulo="Grupos">{() => exemplo()}</SeletorDoTopo>);
  const grupos = screen.getByRole("button", { name: "Grupos" });
  fireEvent.click(grupos);
  gatilho().focus();
  fireEvent.click(gatilho());
  expect(menu()).toBeVisible();
  fireEvent.keyDown(menu(), { key: "Escape" });
  expect(gatilho()).toHaveFocus();
  expect(grupos).toHaveAttribute("aria-expanded", "true");
  fireEvent.keyDown(gatilho(), { key: "Escape" });
  expect(grupos).toHaveFocus();
  expect(grupos).toHaveAttribute("aria-expanded", "false");
});

it("abre no diálogo, fecha com clique externo e não dispara nenhuma ação", () => {
  const excluir = vi.fn();
  render(<dialog open>{exemplo(excluir)}<button>Voltar</button></dialog>);
  fireEvent.click(gatilho());
  expect(screen.getByRole("dialog")).toContainElement(menu());
  fireEvent.pointerDown(screen.getByText("Voltar"));
  expect(gatilho()).toHaveAttribute("aria-expanded", "false");
  expect(excluir).not.toHaveBeenCalled();
});
