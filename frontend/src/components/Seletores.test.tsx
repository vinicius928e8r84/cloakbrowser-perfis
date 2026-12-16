import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { instalarListas } from "../lib/listasSuspensas";
import { ModalDoPainel } from "./ModalDoPainel";
import { ContaDaDespesa } from "./ContaDaDespesa";
import { CampoData } from "./CampoData";
import { OpcoesSeletorLoja, PainelSeletorLoja } from "./SeletorLoja";

beforeEach(() => instalarListas());

function pertoDaBorda(campo: HTMLElement) {
  vi.spyOn(campo, "getBoundingClientRect")
    .mockReturnValue(new DOMRect(window.innerWidth - 108, window.innerHeight - 56, 100, 40));
}

it("abre acima do campo junto à borda, sem deslocar o diálogo ou mudar o padding", () => {
  render(<dialog open style={{ overflowY: "auto", paddingBottom: 20 }}>
    <select aria-label="Grupo"><option>Um</option><option>Dois</option></select>
  </dialog>);
  const dialogo = screen.getByRole("dialog");
  const campo = screen.getByRole("combobox");
  pertoDaBorda(campo);
  fireEvent.click(campo);
  expect(within(dialogo).getByRole("listbox")).toHaveStyle({
    top: "auto", bottom: "62px", width: "160px", left: window.innerWidth - 168 + "px",
  });
  expect(dialogo.scrollTop).toBe(0);
  expect(dialogo).toHaveStyle({ paddingBottom: "20px" });
});

it("mantém a lista de meses dentro do calendário e fecha só a lista no primeiro Escape", () => {
  render(<CampoData rotulo="Prazo" valor="2026-05-03" onChange={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Calendário de Prazo" }));
  const calendario = screen.getByRole("dialog");
  const meses = within(calendario).getByRole("combobox", { name: "Mês" });
  pertoDaBorda(meses);
  fireEvent.click(meses);
  const lista = within(calendario).getByRole("listbox");
  expect(lista).toHaveStyle({ bottom: "62px" });
  fireEvent.keyDown(meses, { key: "Escape" });
  expect(lista).not.toBeInTheDocument();
  expect(calendario).toBeVisible();
  fireEvent.click(meses);
  const abril = within(screen.getByRole("listbox")).getByRole("option", { name: "Abril" });
  fireEvent.pointerDown(abril);
  fireEvent.click(abril);
  expect(meses).toHaveDisplayValue("Abril");
  expect(calendario).toBeVisible();
});

it("respeita bloqueios novos de opções e de grupos antes de uma seleção", async () => {
  const mudar = vi.fn();
  render(<select onChange={mudar}>
    <option>A</option><option>B</option>
    <optgroup label="Equipe"><option>C</option></optgroup>
    <option>D</option>
  </select>);
  const campo = screen.getByRole<HTMLSelectElement>("combobox");
  fireEvent.click(campo);
  const lista = within(screen.getByRole("listbox"));
  const b = lista.getByRole("option", { name: "B" });
  const c = lista.getByRole("option", { name: "C" });
  campo.options[1]!.disabled = true;
  campo.querySelector("optgroup")!.disabled = true;
  fireEvent.click(b);
  fireEvent.click(c);
  expect(mudar).not.toHaveBeenCalled();
  await waitFor(() => expect(b).toHaveAttribute("aria-disabled", "true"));
  expect(c).toHaveAttribute("aria-disabled", "true");
  fireEvent.keyDown(campo, { key: "ArrowDown" });
  fireEvent.keyDown(campo, { key: "Enter" });
  expect(campo).toHaveValue("D");
  expect(mudar).toHaveBeenCalledOnce();
});

it("preserva a seleção nativa de vários itens", () => {
  render(<select multiple aria-label="Mercados"><option>Brasil</option><option>Chile</option></select>);
  const campo = screen.getByLabelText("Mercados");
  fireEvent.click(campo);
  expect(campo).not.toHaveAttribute("aria-expanded");
  expect(screen.getAllByRole("listbox")).toEqual([campo]);
});

it("abre a lista de loja acima, filtra e navega por teclado", () => {
  const escolher = vi.fn();
  render(<PainelSeletorLoja campo="Moeda" resumo="BRL" bloqueado={false}>
    {(coincide, _, fechar) => <OpcoesSeletorLoja valor="BRL" lista={[["BRL", "Real"], ["EUR", "Euro"], ["USD", "Dólar"]]}
      coincide={coincide} onChange={valor => { escolher(valor); fechar(); }} />}
  </PainelSeletorLoja>);
  const gatilho = screen.getByRole("button", { name: "Moeda: BRL" });
  pertoDaBorda(gatilho);
  fireEvent.keyDown(gatilho, { key: "ArrowDown" });
  expect(screen.getByRole("group", { name: "Opções de Moeda" })).toHaveStyle({ bottom: "62px" });
  const busca = screen.getByRole("searchbox", { name: "Pesquisar moeda" });
  expect(busca).toHaveFocus();
  fireEvent.change(busca, { target: { value: "dolar" } });
  expect(screen.queryByRole("button", { name: "Euro" })).toBeNull();
  fireEvent.keyDown(busca, { key: "Escape" });
  expect(busca).toHaveValue("");
  expect(busca).toHaveFocus();
  expect(gatilho).toHaveAttribute("aria-expanded", "true");
  fireEvent.keyDown(busca, { key: "ArrowDown" });
  const real = screen.getByRole("button", { name: "Real" });
  expect(real).toHaveFocus();
  fireEvent.keyDown(real, { key: "End" });
  const dolar = screen.getByRole("button", { name: "Dólar" });
  expect(dolar).toHaveFocus();
  fireEvent.click(dolar);
  expect(escolher).toHaveBeenCalledExactlyOnceWith("USD");
  expect(gatilho).toHaveFocus();
  expect(gatilho).toHaveAttribute("aria-expanded", "false");
});

it("descarta o filtro e não reabre sozinho quando um seletor volta a ficar disponível", () => {
  const seletor = (bloqueado: boolean) => <PainelSeletorLoja campo="Idioma" resumo="Português" bloqueado={bloqueado}>
    {() => <button type="button">Português</button>}
  </PainelSeletorLoja>;
  const { rerender } = render(seletor(false));
  const gatilho = screen.getByRole("button", { name: "Idioma: Português" });
  fireEvent.click(gatilho);
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "pt" } });
  rerender(seletor(true));
  expect(gatilho).toBeDisabled();
  expect(screen.queryByRole("searchbox")).toBeNull();
  rerender(seletor(false));
  expect(gatilho).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(gatilho);
  expect(screen.getByRole("searchbox")).toHaveValue("");
});

it("cancela a nova conta sem fechar o formulário da despesa nem perder o rascunho", () => {
  const fechar = vi.fn();
  render(<ModalDoPainel title="Adicionar despesa" onClose={fechar}>
    <input aria-label="Nome" defaultValue="Assinatura" />
    <ContaDaDespesa metodo="Pix" />
  </ModalDoPainel>);
  fireEvent.click(screen.getByRole("button", { name: /^Conta:/ }));
  fireEvent.click(screen.getByRole("button", { name: "Adicionar conta" }));
  const conta = screen.getByRole("dialog", { name: "Adicionar conta" });
  fireEvent(conta, new Event("cancel", { cancelable: true }));
  expect(conta).not.toBeInTheDocument();
  expect(fechar).not.toHaveBeenCalled();
  expect(screen.getByLabelText("Nome")).toHaveValue("Assinatura");
});
