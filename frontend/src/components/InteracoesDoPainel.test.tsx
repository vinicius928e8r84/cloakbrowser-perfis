import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Profile } from "../lib/api";
import { crmApi } from "../lib/crmApi";
import { readGroups, saveGroups } from "../lib/localGroups";
import { instalarListas } from "../lib/listasSuspensas";
import { HomePerfis } from "./HomePerfis";
import { PaginaDoPerfil } from "./PaginaDoPerfil";

const grupo = {
  groups: ["Geral", "Equipe"],
  subdivisions: { Equipe: ["Sul", "Norte"] },
  membership: { b: "Equipe", c: "Equipe" },
  subdivisionMembership: { b: "Sul", c: "Norte" },
};
function perfil(id: string, name: string, locale: string, tag: string): Profile {
  return { id, name, locale, tags: [{ tag, color: null }], status: "stopped", creator_ip: "local" } as Profile;
}
const perfis = [
  perfil("a", "Alpha", "pt-BR", "Loja"),
  perfil("b", "Beta", "pt-PT", "Loja"),
  perfil("c", "Gama", "pt-BR", "Social"),
];

function painel(profiles = perfis) {
  const update = vi.fn().mockResolvedValue(profiles[0]);
  render(<HomePerfis profiles={profiles} lote={{ itens: {}, ativo: false, iniciar: vi.fn() }}
    notification={null} tools={null} onNew={vi.fn()} onSettings={vi.fn()} onEdit={vi.fn()} onView={vi.fn()}
    onToggleRun={vi.fn()} onWarmup={vi.fn()} onArchive={vi.fn()} onRestore={vi.fn()} onDuplicate={vi.fn()}
    onReset={vi.fn()} update={update} />);
  return update;
}
const botao = (name: string | RegExp) => screen.getByRole("button", { name });
const clicar = (name: string | RegExp) => fireEvent.click(botao(name));

beforeEach(() => {
  localStorage.clear();
  saveGroups({ ...readGroups(), ...grupo });
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: null });
});
afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

it("a seta só expande e o nome escolhe o grupo inteiro ou a subdivisão", () => {
  painel();
  expect(within(screen.getByRole("complementary")).queryByText("Grupos")).toBeNull();
  clicar("Todos os grupos");
  const modal = within(screen.getByRole("dialog", { name: "Grupos" }));
  expect(modal.queryByText(/membros/i)).toBeNull();
  expect(modal.queryByText("Sul")).toBeNull();
  clicar("Expandir subdivisões de Equipe");
  expect(modal.getByText("Sul")).toBeVisible();
  expect(botao("Alpha")).toBeInTheDocument();
  clicar("Equipe / Sul");
  expect(botao("Beta")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  clicar("Equipe / Sul");
  clicar("Equipe");
  expect(botao("Beta")).toBeVisible();
  expect(botao("Gama")).toBeVisible();
  expect(screen.queryByText("Alpha")).toBeNull();
});

it("combina filtros, remove cada um e limpa a seleção oculta", () => {
  painel();
  fireEvent.click(screen.getByLabelText("Selecionar Beta"));
  clicar("Filtros");
  fireEvent.change(screen.getByLabelText("Localização"), { target: { value: "Brasil" } });
  fireEvent.change(screen.getByLabelText("Tag"), { target: { value: "Loja" } });
  clicar("Aplicar filtros");
  expect(botao("Alpha")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  expect(screen.queryByText("Beta")).toBeNull();
  expect(screen.queryByText("Limpar seleção")).toBeNull();
  clicar("Remover localização Brasil");
  expect(screen.getByLabelText("Selecionar Beta")).not.toBeChecked();
  expect(screen.queryByText("Gama")).toBeNull();
  clicar("Remover filtro de tag Loja");
  expect(botao("Gama")).toBeVisible();
});

it("editar as tags de uma linha ignora os demais perfis selecionados", async () => {
  const update = painel();
  fireEvent.click(screen.getByLabelText("Selecionar Beta"));
  clicar("Editar tags de Alpha");
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Social" }));
  await waitFor(() => expect(update).toHaveBeenCalledExactlyOnceWith("a", {
    tags: [{ tag: "Loja", color: null }, { tag: "Social", color: null }],
  }));
});

it("restringe o lote à página visível e desmarca ao mudar a página ou a aba", () => {
  painel(Array.from({ length: 8 }, (_, i) => perfil(String(i), "Loja " + i, "pt-BR", "Loja")));
  fireEvent.click(screen.getByLabelText("Selecionar todos os perfis visíveis"));
  expect(screen.getByText("7 selecionados")).toBeVisible();
  clicar("Próxima página");
  expect(screen.queryByText("Limpar seleção")).toBeNull();
  fireEvent.click(screen.getByLabelText("Selecionar Loja 7"));
  fireEvent.click(screen.getByRole("tab", { name: "Abertos" }));
  expect(screen.queryByText("Limpar seleção")).toBeNull();
  clicar("Visualização em grade");
  expect(botao("Visualização em grade")).toHaveAttribute("aria-pressed", "true");
});

it("move só os perfis marcados para a subdivisão escolhida", () => {
  painel();
  fireEvent.click(screen.getByLabelText("Selecionar Alpha"));
  clicar("Mover");
  const modal = within(screen.getByRole("dialog"));
  fireEvent.change(modal.getByLabelText("Grupo"), { target: { value: "Equipe" } });
  fireEvent.change(modal.getByLabelText("Subdivisão"), { target: { value: "Sul" } });
  fireEvent.click(modal.getByRole("button", { name: "Mover" }));
  expect(readGroups().subdivisionMembership).toEqual({ a: "Sul", b: "Sul", c: "Norte" });
  expect(readGroups().membership.a).toBe("Equipe");
});

it("guarda os campos entre abas e descarta o rascunho inteiro ao cancelar", () => {
  const criar = vi.fn();
  const fechar = vi.fn();
  function editor() {
    return render(<PaginaDoPerfil profile={null} aba="Perfil" systemStatus={null}
      local={readGroups()} destino={{ grupo: "Geral", subdivisao: null }} erro={null} salvando={false}
      onCriar={criar} onSalvar={vi.fn()} onFechar={fechar} onDestino={vi.fn()} />);
  }
  const tela = editor();
  fireEvent.change(screen.getByLabelText("Nome do perfil"), { target: { value: "Perfil teste" } });
  fireEvent.change(screen.getByLabelText("Grupo"), { target: { value: "Equipe" } });
  fireEvent.change(screen.getByLabelText("Subdivisão"), { target: { value: "Norte" } });
  fireEvent.change(screen.getByLabelText("Descrição"), { target: { value: "Notas novas" } });
  clicar("Adicionar tag");
  fireEvent.change(screen.getByLabelText("Nova tag"), { target: { value: "Minha tag" } });
  clicar("Adicionar");
  for (const aba of ["Usuário", "Logins", "Loja", "Contestação", "Arquivos", "Perfil"]) clicar(aba);
  expect(screen.getByLabelText("Nome do perfil")).toHaveValue("Perfil teste");
  expect(screen.getByLabelText("Grupo")).toHaveValue("Equipe");
  expect(screen.getByLabelText("Subdivisão")).toHaveValue("Norte");
  expect(screen.getByLabelText("Descrição")).toHaveValue("Notas novas");
  expect(botao("Remover tag Minha tag")).toBeVisible();
  clicar("Cancelar");
  expect(fechar).toHaveBeenCalledOnce();
  tela.unmount();
  editor();
  expect(screen.getByLabelText("Nome do perfil")).toHaveValue("");
  expect(screen.queryByText("Minha tag")).toBeNull();
  expect(criar).not.toHaveBeenCalled();
});

it("abre a lista abaixo do campo, ignora opções desabilitadas e fecha com Escape", () => {
  const limpar = instalarListas();
  try {
    const mudar = vi.fn();
    render(<select aria-label="Grupo" defaultValue="A" onChange={mudar}>
      <option>A</option><option disabled>B</option><option>C</option>
    </select>);
    const campo = screen.getByLabelText("Grupo");
    vi.spyOn(campo, "getBoundingClientRect").mockReturnValue(new DOMRect(10, 600, 200, 40));
    fireEvent.click(campo);
    expect(screen.getByRole("listbox")).toHaveStyle({ top: "646px" });
    fireEvent.keyDown(campo, { key: "ArrowDown" });
    fireEvent.keyDown(campo, { key: "Enter" });
    expect(campo).toHaveValue("C");
    expect(mudar).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(campo, { key: "Enter" });
    fireEvent.keyDown(campo, { key: "Home" });
    fireEvent.keyDown(campo, { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(campo).toHaveValue("C");
  } finally {
    limpar();
  }
});
