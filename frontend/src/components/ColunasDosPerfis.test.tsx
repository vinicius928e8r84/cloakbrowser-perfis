import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { useColunasDosPerfis } from "./ColunasDosPerfis";

function Lista() {
  const { colunas, menu } = useColunasDosPerfis(false, vi.fn());
  return <>{menu}<output>{colunas.join(",")}</output></>;
}

it("arrasta pelo ícone, mantém as caixas e restaura a ordem sem ocultar os controles fixos", () => {
  localStorage.clear();
  const tela = render(<Lista />);
  fireEvent.click(screen.getByRole("button", { name: "Personalizar colunas" }));
  const menu = screen.getByRole("group");
  expect(within(menu).getAllByRole("checkbox")).toHaveLength(6);
  menu.setPointerCapture = vi.fn();
  menu.hasPointerCapture = () => true;
  Array.from(menu.children).forEach((linha, i) => {
    linha.getBoundingClientRect = () => new DOMRect(0, i * 34, 200, 34);
  });
  fireEvent.pointerDown(screen.getByLabelText("Mover Fixar"), { button: 0, pointerId: 1 });
  fireEvent.pointerMove(menu, { clientY: 10, pointerId: 1 });
  fireEvent.lostPointerCapture(menu);
  expect(screen.getByRole("status")).toHaveTextContent("fixar,perfil,conexao,tag,descricao,processo");
  fireEvent.keyDown(screen.getByLabelText("Mover Perfil"), { key: "ArrowDown" });
  tela.unmount();
  render(<Lista />);
  expect(screen.getByRole("status")).toHaveTextContent("fixar,conexao,perfil,tag,descricao,processo");
  localStorage.clear();
});
