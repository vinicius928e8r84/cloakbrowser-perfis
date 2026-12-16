import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { useRef, useState } from "react";
import { expect, it, vi } from "vitest";
import { CampoBusca } from "./CampoBusca";
import { SeletorDeGrupos } from "./SeletorDeGrupos";

function Filtro({ atalho = false }: { atalho?: boolean }) {
  const [texto, definir] = useState("");
  const ref = useRef<HTMLInputElement>(null);
  return <CampoBusca rotulo="Filtrar itens" dica="Buscar por nome" valor={texto} alterar={definir} ref={ref} atalho={atalho} />;
}

it("mantém o foco ao limpar, sem enviar o formulário nem criar um botão vazio", () => {
  const enviar = vi.fn();
  render(<form onSubmit={enviar}><Filtro /></form>);
  const campo = screen.getByRole("searchbox", { name: "Filtrar itens" });
  expect(campo).toHaveAttribute("placeholder", "Buscar por nome");
  expect(screen.queryByRole("button")).toBeNull();
  fireEvent.change(campo, { target: { value: "Catálogo" } });
  const limpar = screen.getByRole("button", { name: "Limpar busca" });
  expect(limpar).toHaveAttribute("aria-controls", campo.id);
  limpar.focus();
  fireEvent.click(limpar);
  expect(campo).toHaveValue("");
  expect(campo).toHaveFocus();
  expect(limpar).not.toBeInTheDocument();
  expect(enviar).not.toHaveBeenCalled();
});

it("deixa o Escape da composição de texto passar sem apagar o filtro", () => {
  render(<Filtro />);
  const campo = screen.getByRole("searchbox");
  fireEvent.change(campo, { target: { value: "Cotação" } });
  fireEvent.keyDown(campo, { key: "Escape", isComposing: true });
  expect(campo).toHaveValue("Cotação");
});

it("limpa o filtro antes de fechar o seletor de grupos com Escape", () => {
  const selecionar = vi.fn();
  render(<SeletorDeGrupos group="" subdivision={null} groups={["Loja", "Fotos", "Vídeos", "Vendas", "Pedidos", "Estoque", "Arquivo"]}
    subdivisions={{}} membership={{}} subdivisionMembership={{}} onSelect={selecionar} />);
  const abrir = screen.getByRole("button", { name: "Todos os grupos" });
  fireEvent.click(abrir);
  const campo = screen.getByRole("searchbox", { name: "Pesquisar grupos e subdivisões" });
  campo.focus();
  fireEvent.change(campo, { target: { value: "Loja" } });
  expect(screen.queryByRole("button", { name: "Fotos" })).toBeNull();
  fireEvent.keyDown(campo, { key: "Escape" });
  expect(campo).toHaveValue("");
  expect(campo).toHaveFocus();
  expect(screen.getByRole("button", { name: "Fotos" })).toBeVisible();
  fireEvent.keyDown(campo, { key: "Escape" });
  expect(campo).not.toBeInTheDocument();
  expect(abrir).toHaveFocus();
  expect(selecionar).not.toHaveBeenCalled();
});

it.each(["ctrlKey", "metaKey"])("foca e seleciona o filtro com %s e F somente quando ele está disponível", tecla => {
  const tela = render(<Filtro atalho />);
  const campo = screen.getByRole<HTMLInputElement>("searchbox");
  const buscar = () => fireEvent.keyDown(document, { key: "f", [tecla]: true });
  expect(buscar()).toBe(true);
  Object.defineProperty(campo, "offsetWidth", { value: 240 });
  fireEvent.change(campo, { target: { value: "Lojas" } });
  expect(buscar()).toBe(false);
  expect(campo).toHaveFocus();
  expect(campo.selectionStart).toBe(0);
  expect(campo.selectionEnd).toBe(campo.value.length);
  campo.blur();
  const modal = render(<dialog open />);
  expect(buscar()).toBe(true);
  expect(campo).not.toHaveFocus();
  modal.unmount();
  tela.unmount();
  expect(buscar()).toBe(true);
});
