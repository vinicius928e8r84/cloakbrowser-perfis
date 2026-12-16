import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { tema } from "../lib/temaClocap";
import { ListaDeGrupos } from "./SeletorDeGrupos";
import { MembrosDoGrupo } from "./MembrosDoGrupo";
import { GestaoDeGrupos } from "./GestaoDeGrupos";

const grupos = {
  groups: ["Estúdio", "Loja", "Conteúdo", "Agenda", "Design", "Catálogo", "Arquivo"],
  subdivisions: { Estúdio: ["Revisão", "Entrega"] },
  membership: {},
  subdivisionMembership: {},
  group: "",
  subdivision: null,
};

it("mostra o grupo da pasta encontrada e permite recolher e reabrir sem perder o filtro", () => {
  const escolher = vi.fn();
  render(<ListaDeGrupos {...grupos} onSelect={escolher} />);
  const busca = screen.getByRole("searchbox");
  fireEvent.change(busca, { target: { value: "revisão" } });
  const grupo = screen.getByRole("button", { name: "Estúdio" });
  expect(grupo).toHaveAttribute("aria-expanded", "true");
  expect(screen.queryByRole("button", { name: /Abrir grupo/ })).toBeNull();
  expect(screen.queryByRole("button", { name: "Estúdio / Entrega" })).toBeNull();
  fireEvent.click(grupo);
  expect(grupo).toHaveAttribute("aria-expanded", "false");
  expect(screen.queryByRole("button", { name: "Estúdio / Revisão" })).toBeNull();
  expect(escolher).not.toHaveBeenCalled();
  fireEvent.click(grupo);
  fireEvent.click(screen.getByRole("button", { name: "Estúdio / Revisão" }));
  expect(escolher).toHaveBeenCalledWith("Estúdio", "Revisão");
});

it("mostra um grupo sem subdivisões como organizador sem ação", () => {
  const escolher = vi.fn();
  render(<ListaDeGrupos {...grupos} onSelect={escolher} />);
  const grupo = screen.getByText("Loja", { exact: true });
  expect(grupo).toBeVisible();
  expect(screen.queryByRole("button", { name: "Loja" })).toBeNull();
  fireEvent.click(grupo);
  expect(escolher).not.toHaveBeenCalled();
});

it("mantém a criação em destaque e separa a exclusão no menu da pasta", () => {
  const criar = vi.fn();
  render(<ListaDeGrupos {...grupos} ajustes administrar onCreate={criar} onSelect={vi.fn()} />);
  const novo = screen.getByRole("button", { name: "Novo grupo" });
  expect(novo).toHaveClass(tema.botaoPrimario);
  fireEvent.click(novo);
  expect(criar).toHaveBeenCalledWith("group");
  const acoes = screen.getByRole("button", { name: "Ações de Estúdio" });
  fireEvent.click(acoes);
  const menu = screen.getByRole("group", { name: "Ações de Estúdio" });
  const excluir = within(menu).getByRole("button", { name: "Excluir" });
  expect(excluir).toHaveAttribute("data-perigo", "true");
  expect(excluir).toHaveAttribute("data-separador", "true");
  fireEvent.keyDown(menu, { key: "Escape" });
  expect(acoes).toHaveFocus();
  expect(screen.getByRole("button", { name: "Estúdio" })).toHaveAttribute("aria-expanded", "false");
});

it("usa a mesma ação primária nas duas etapas de criar um grupo", () => {
  render(<GestaoDeGrupos pessoas={[]} />);
  const novo = screen.getByRole("button", { name: "Novo grupo" });
  expect(novo).toHaveClass(tema.botaoPrimario);
  fireEvent.click(novo);
  expect(screen.getByRole("button", { name: "Criar grupo" })).toHaveClass(tema.botaoPrimario);
  expect(screen.getByRole("button", { name: "Cancelar" })).toHaveClass(tema.botaoSecundario);
});

it("recolhe o convite sem cadastrar nem manter as permissões alteradas", () => {
  const adicionar = vi.fn();
  render(<MembrosDoGrupo group="Estúdio" members={[]} subdivisions={["Revisão"]} onAdd={adicionar} onClose={vi.fn()} />);
  const abrir = () => fireEvent.click(screen.getByRole("button", { name: "Adicionar membro" }));
  abrir();
  const todas = () => screen.getByRole("switch", { name: "Todas as subdivisões" });
  fireEvent.click(todas());
  expect(screen.getByRole("checkbox", { name: "Revisão" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
  abrir();
  expect(todas()).toBeChecked();
  expect(adicionar).not.toHaveBeenCalled();
});
