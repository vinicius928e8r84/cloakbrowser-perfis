import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { GuiaVisual } from "./GuiaVisual";

it("demonstra interruptores, bloqueio e escolha única no guia", () => {
  const navegar = vi.fn();
  render(<GuiaVisual componentes navegar={navegar} />);
  const avisos = screen.getByRole("switch", { name: "Notificações" });
  expect(avisos).toBeChecked();
  expect(screen.getByRole("switch", { name: "Lembretes" })).not.toBeChecked();
  expect(screen.getByRole("switch", { name: "Sincronização indisponível" })).toBeDisabled();
  fireEvent.click(avisos);
  expect(avisos).not.toBeChecked();
  const pdf = screen.getByRole("radio", { name: "PDF" });
  const csv = screen.getByRole("radio", { name: "CSV" });
  expect(pdf).toBeChecked();
  fireEvent.click(csv);
  expect(csv).toBeChecked();
  expect(pdf).not.toBeChecked();
  expect(navegar).not.toHaveBeenCalled();
});

it("sincroniza a marca parcial da seleção múltipla do guia", () => {
  render(<GuiaVisual componentes navegar={vi.fn()} />);
  const todos = screen.getByRole("checkbox", { name: "Selecionar tudo" });
  const tarefas = screen.getByRole("checkbox", { name: "Tarefas" });
  expect(todos).toBePartiallyChecked();
  fireEvent.click(todos);
  expect(todos).toBeChecked();
  expect(tarefas).toBeChecked();
  fireEvent.click(tarefas);
  expect(todos).toBePartiallyChecked();
  fireEvent.click(screen.getByRole("checkbox", { name: "Perfis" }));
  expect(todos).not.toBePartiallyChecked();
  expect(todos).not.toBeChecked();
});
