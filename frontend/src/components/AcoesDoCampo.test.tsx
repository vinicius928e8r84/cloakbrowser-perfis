import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { EntradaComAcoes } from "./CampoComAcoes";
import { PerfilDoConvidado } from "./PerfilDoConvidado";

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

it("alterna apenas o campo indicado e sempre começa com os dois campos protegidos", () => {
  const enviar = vi.fn();
  render(<form onSubmit={enviar}>
    <EntradaComAcoes rotulo="Primeiro" type="password" readOnly value="amostra" />
    <EntradaComAcoes rotulo="Segundo" type="password" readOnly value="outro" />
  </form>);
  const primeiro = screen.getByLabelText("Primeiro") as HTMLInputElement;
  const segundo = screen.getByLabelText("Segundo") as HTMLInputElement;
  const mostrar = screen.getByRole("button", { name: "Mostrar Primeiro" });
  expect(mostrar.getAttribute("aria-controls")).toBe(primeiro.id);
  expect(primeiro.type).toBe("password");
  expect(segundo.type).toBe("password");
  fireEvent.click(mostrar);
  expect(primeiro.type).toBe("text");
  expect(segundo.type).toBe("password");
  fireEvent.click(screen.getByRole("button", { name: "Ocultar Primeiro" }));
  expect(primeiro.type).toBe("password");
  expect(enviar).not.toHaveBeenCalled();
});

it("distingue cópia, falha e campos vazios sem exibir o valor", async () => {
  const escrever = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error());
  vi.stubGlobal("navigator", { clipboard: { writeText: escrever } });
  render(<>
    <EntradaComAcoes rotulo="Código" type="password" readOnly value="amostra" />
    <EntradaComAcoes rotulo="Observação" readOnly value="" />
  </>);
  expect(screen.getByRole("button", { name: "Copiar Observação" }).hasAttribute("disabled")).toBe(true);
  expect(screen.queryByRole("button", { name: "Mostrar Observação" })).toBeNull();
  const copiar = screen.getByRole("button", { name: "Copiar Código" });
  fireEvent.click(copiar);
  expect(await screen.findByText("Copiado.")).toBeTruthy();
  expect(copiar.title).toBe("Copiado");
  fireEvent.click(copiar);
  expect(await screen.findByText("Não foi possível copiar.")).toBeTruthy();
  expect(copiar.title).toBe("Copiar Código");
  expect(escrever.mock.calls).toEqual([["amostra"], ["amostra"]]);
  expect(screen.getByLabelText("Código").getAttribute("type")).toBe("password");
});

it("confirma a cópia do convite e mantém a orientação de cópia manual se ela falhar", async () => {
  const escrever = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error());
  vi.stubGlobal("navigator", { clipboard: { writeText: escrever } });
  render(<PerfilDoConvidado convite={{ codigo: "amostra" }} fechar={vi.fn()} />);
  const copiar = screen.getByRole("button", { name: "Copiar código" });
  fireEvent.click(copiar);
  expect(await screen.findByText("Código copiado.")).toBeTruthy();
  expect(copiar.title).toBe("Copiado");
  fireEvent.click(copiar);
  expect(await screen.findByText("Selecione o código para copiá-lo manualmente.")).toBeTruthy();
  expect(copiar.title).toBe("Copiar código");
});

it("volta ao ícone de copiar três segundos após a cópia mais recente", async () => {
  vi.useFakeTimers();
  vi.stubGlobal("navigator", { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
  render(<EntradaComAcoes rotulo="E-mail" readOnly value="amostra@example.com" />);
  const copiar = screen.getByRole("button", { name: "Copiar E-mail" });
  await act(async () => { fireEvent.click(copiar); });
  expect(copiar.title).toBe("Copiado");
  act(() => { vi.advanceTimersByTime(2999); });
  expect(copiar.title).toBe("Copiado");
  await act(async () => { fireEvent.click(copiar); });
  act(() => { vi.advanceTimersByTime(2999); });
  expect(copiar.title).toBe("Copiado");
  act(() => { vi.advanceTimersByTime(1); });
  expect(copiar.title).toBe("Copiar E-mail");
  expect(screen.queryByText("Copiado.")).toBeNull();
});
