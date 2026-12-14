import { useState } from "react";
import { simularGrupos } from "../lib/gruposDeTeste";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Profile } from "../lib/api";
import { crmApi } from "../lib/crmApi";
import { readGroups } from "../lib/localGroups";
import { instalarListas } from "../lib/listasSuspensas";
import { HomePerfis } from "./HomePerfis";
import { TagsDoFormulario } from "./TagsDoFormulario";
import { PaginaDoPerfil } from "./PaginaDoPerfil";

const grupo = {
  ownedPersonalProfiles: ["a", "b", "c", "d", ...Array.from({ length: 8 }, (_, i) => String(i))],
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

function painel(profiles = perfis, onSettings = vi.fn()) {
  const update = vi.fn().mockResolvedValue(profiles[0]);
  function Painel() {
    const [ajustes, abrir] = useState(false);
    return <HomePerfis ajustes={ajustes ? { onClose: () => abrir(false), onSaved: vi.fn() } : undefined} profiles={profiles} lote={{ itens: {}, ativo: false, iniciar: vi.fn() }}
    notification={null} tools={null} onNew={vi.fn()} onSettings={() => { onSettings(); abrir(true); }} onEdit={vi.fn()} onView={vi.fn()}
    onToggleRun={vi.fn()} onWarmup={vi.fn()} onArchive={vi.fn()} onRestore={vi.fn()} onDuplicate={vi.fn()}
    onReset={vi.fn()} update={update} />;
  }
  render(<Painel />);
  return update;
}
const botao = (name: string | RegExp) => screen.getByRole("button", { name });
const clicar = (name: string | RegExp) => fireEvent.click(botao(name));

beforeEach(async () => {
  localStorage.clear();
  await simularGrupos(grupo);
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: null });
});
afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

it("o nome expande o grupo e a subdivisão filtra os perfis", () => {
  painel([...perfis.map(p => ({ ...p, archived_at: "2026-12-01" })), perfil("d", "Ativo", "pt-BR", "Loja")]);
  expect(botao("Todos os grupos")).toBeVisible();
  clicar("Lixeira");
  expect(screen.queryByText("Ativo")).toBeNull();
  expect(within(screen.getByRole("complementary")).queryByText("Grupos")).toBeNull();
  clicar("Todos os grupos");
  const modal = within(screen.getByRole("region", { name: "Grupos e subdivisões" }));
  expect(modal.queryByText(/membros/i)).toBeNull();
  expect(modal.queryByText("Sul")).toBeNull();
  clicar("Equipe");
  expect(modal.getByText("Sul")).toBeVisible();
  expect(botao("Alpha")).toBeInTheDocument();
  clicar("Equipe / Sul");
  expect(botao("Beta")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  clicar("Equipe / Sul");
  clicar("Equipe");
  expect(botao("Beta")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  expect(screen.queryByText("Alpha")).toBeNull();
  fireEvent.click(within(screen.getByRole("region", {name: "Grupos e subdivisões"})).getByRole("button", { name: "Todos os grupos" }));
  expect(botao("Alpha")).toBeVisible();
  clicar("Ver perfis");
  expect(botao("Ativo")).toBeVisible();
  expect(botao("Todos os grupos")).toBeVisible();
});

it("abre e recolhe a faixa inteira, inclusive Nova tag, sem o pop-up de filtros", () => {
  painel();
  expect(screen.queryByRole("button", { name: "Filtros" })).toBeNull();
  expect(botao("Tags")).toHaveAttribute("aria-expanded", "true");
  expect(botao("Nova tag")).toBeVisible();
  expect(botao("Loja")).toBeVisible();
  expect(botao("Social")).toBeVisible();
  clicar("Tags");
  expect(screen.queryByRole("group", { name: "Filtrar perfis por tag" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Nova tag" })).toBeNull();
});

it("filtra por tag, combina com a busca e não marca perfis para o lote", () => {
  painel();
  fireEvent.click(screen.getByLabelText("Selecionar Gama"));
  clicar("Loja");
  expect(botao("Tags")).toHaveAttribute("aria-expanded", "false");
  expect(botao("Tags")).toHaveFocus();
  expect(botao("Alpha")).toBeVisible();
  expect(botao("Beta")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  expect(screen.queryByLabelText("Limpar seleção")).toBeNull();
  expect(screen.getByLabelText("Selecionar Beta")).not.toBeChecked();
  const busca = screen.getByLabelText("Pesquisar perfis");
  fireEvent.change(busca, { target: { value: "Brasil" } });
  expect(screen.queryByText("Beta")).toBeNull();
  expect(screen.queryByText("Gama")).toBeNull();
  clicar("Remover filtro de tag Loja");
  expect(botao("Gama")).toBeVisible();
  expect(screen.queryByText("Beta")).toBeNull();
});

it("permite trocar e desmarcar a tag em grade, inclusive a partir da segunda página", () => {
  painel([...perfis, ...Array.from({ length: 6 }, (_, i) => perfil(String(i), "Loja " + i, "pt-BR", "Social"))]);
  clicar("Visualização em grade");
  clicar("Próxima página");
  clicar("Social");
  expect(botao("Gama")).toBeVisible();
  expect(screen.queryByText("Alpha")).toBeNull();
  clicar("Tags");
  expect(botao("Social")).toHaveAttribute("aria-pressed", "true");
  clicar("Loja");
  expect(botao("Alpha")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  clicar("Tags");
  clicar("Loja");
  expect(botao("Gama")).toBeVisible();
});

it("cria uma tag na faixa do grupo mesmo sem perfis associados", async () => {
  painel();
  clicar("Todos os grupos");
  clicar("Equipe");
  clicar("Equipe / Norte");
  expect(screen.queryByText("Alpha")).toBeNull();
  clicar("Nova tag");
  fireEvent.change(screen.getByLabelText("Nova tag"), { target: { value: "Urgente" } });
  clicar("Adicionar tag");
  expect(await screen.findByRole("button", { name: "Urgente" })).toBeVisible();
  expect(readGroups().tags.Equipe?.map(t => t.tag)).toContain("Urgente");
  clicar("Urgente");
  expect(screen.getByText("Nenhum perfil corresponde aos filtros.")).toBeVisible();
  clicar("Remover filtro de tag Urgente");
  expect(botao("Gama")).toBeVisible();
});

it("editar as tags de uma linha ignora os demais perfis selecionados", async () => {
  const update = painel();
  fireEvent.click(screen.getByLabelText("Selecionar Beta"));
  clicar("Editar tags de Alpha");
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Social" }));
  expect(update).not.toHaveBeenCalled();
  clicar("Salvar");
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

it("move só os perfis marcados para a subdivisão escolhida", async () => {
  painel();
  fireEvent.click(screen.getByLabelText("Selecionar Alpha"));
  clicar("Mover");
  const modal = within(screen.getByRole("dialog"));
  fireEvent.change(modal.getByLabelText("Grupo"), { target: { value: "Equipe" } });
  fireEvent.change(modal.getByLabelText("Subdivisão"), { target: { value: "Sul" } });
  fireEvent.click(modal.getByRole("button", { name: "Mover" }));
  await waitFor(() => expect(readGroups().subdivisionMembership).toEqual({ a: "Sul", b: "Sul", c: "Norte" }));
  expect(readGroups().membership.a).toBe("Equipe");
});

it("guarda os campos entre abas e descarta o rascunho inteiro ao cancelar", () => {
  const criar = vi.fn();
  const fechar = vi.fn();
  function editor() {
    return render(<PaginaDoPerfil profile={null} aba="Perfil" systemStatus={null}
      local={readGroups()} destino={{ grupo: "Equipe", subdivisao: "Norte" }} erro={null} salvando={false}
      onCriar={criar} onSalvar={vi.fn()} onFechar={fechar} onDestino={vi.fn()} />);
  }
  const tela = editor();
  fireEvent.change(screen.getByLabelText("Nome do perfil"), { target: { value: "Perfil teste" } });
  fireEvent.change(screen.getByLabelText("Descrição"), { target: { value: "Notas novas" } });
  clicar("Adicionar tag");
  fireEvent.change(screen.getByLabelText("Nova tag"), { target: { value: "Minha tag" } });
  fireEvent.click(within(screen.getByRole("dialog", { name: "Tags do novo perfil" })).getByRole("button", { name: "Salvar" }));
  for (const aba of ["Usuário", "Logins", "Loja", "Contestação", "Arquivos", "Perfil"]) clicar(aba);
  expect(screen.getByLabelText("Nome do perfil")).toHaveValue("Perfil teste");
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

it("mostra a conta da sessão no rodapé e permite abrir a equipe", async () => {
  vi.mocked(crmApi.sessao).mockResolvedValue({ modo: "sessao", pessoa: { id: "u1", nome: "Pessoa de teste", papel: "operador" } });
  vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [] });
  vi.spyOn(crmApi, "listarTarefas").mockResolvedValue({ itens: [] });
  painel();
  const conta = await screen.findByRole("button", { name: "Configurações, Pessoa de teste" });
  expect(conta).toHaveTextContent("Usuário");
  fireEvent.click(conta);
  clicar("Minha conta");
  const menu = within(screen.getByRole("dialog", { name: "Minha conta" }));
  await menu.findByText("0 membros");
  fireEvent.click(menu.getByRole("button", { name: /Minha equipe/ }));
  expect(await screen.findByRole("heading", { name: "Equipe" })).toBeVisible();
});

it("cancelar o rascunho das tags não altera o perfil e salvar evita duplicatas", () => {
  const atualizar = vi.fn();
  const tag = { tag: "Loja", color: null };
  render(<TagsDoFormulario tags={[]} disponiveis={[tag]} atualizar={atualizar} />);
  clicar("Adicionar tag");
  clicar("Loja");
  clicar("Cancelar");
  expect(atualizar).not.toHaveBeenCalled();
  clicar("Adicionar tag");
  expect(botao("Loja")).toHaveAttribute("aria-pressed", "false");
  clicar("Loja");
  fireEvent.change(screen.getByLabelText("Nova tag"), { target: { value: "loja" } });
  clicar("Salvar");
  expect(atualizar).toHaveBeenCalledWith([tag]);
});

it("o guia visual oferece controles de exemplo que não alteram os perfis", async () => {
  vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [] });
  vi.spyOn(crmApi, "listarTarefas").mockResolvedValue({ itens: [] });
  const update = painel();
  fireEvent.click(await screen.findByRole("button", { name: /^Configurações,/ }));
  clicar("Minha conta");
  clicar(/Índice de telas/);
  expect(screen.getByText("Tipografia · Inter")).toBeVisible();
  clicar("Componentes");
  clicar("Arquivar");
  expect(screen.getByText(/Arquivado/)).toBeVisible();
  expect(update).not.toHaveBeenCalled();
  clicar("Índice");
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Perfis" }));
  expect(botao("Alpha")).toBeVisible();
});


it("abre a lixeira à direita das notificações e abre as configurações pelo rodapé", () => {
  const settings = vi.fn();
  painel(perfis, settings);
  const lateral = within(screen.getByRole("complementary", { name: "Navegação lateral" }));
  expect(lateral.queryByRole("button", { name: "Lixeira" })).toBeNull();
  expect(lateral.queryByRole("button", { name: "Configurações" })).toBeNull();
  const sino = botao("Notificações");
  const lixeira = botao("Lixeira");
  expect(sino.nextElementSibling).toBe(lixeira);
  fireEvent.click(lixeira);
  expect(screen.getByRole("heading", { name: "Lixeira" })).toBeVisible();
  expect(lixeira).toHaveAttribute("aria-pressed", "true");
  clicar("Ver perfis");
  expect(screen.getByRole("heading", { name: "Perfis" })).toBeVisible();
  expect(lixeira).toHaveAttribute("aria-pressed", "false");
  clicar(/^Configurações,/);
  expect(screen.getByRole("heading", { name: "Configurações" })).toBeVisible();
  expect(settings).toHaveBeenCalledOnce();
});

it("conta perfis abertos e totais somente nas subdivisões", () => {
  painel(perfis.map(p => p.id === "b" ? { ...p, status: "running" } : p));
  clicar("Todos os grupos");
  const modal = within(screen.getByRole("region", {name: "Grupos e subdivisões"}));
  expect(modal.getByRole("button", {name: "Todos os grupos"})).not.toHaveTextContent("1 / 3");
  expect(modal.getByRole("button", {name: "Equipe"})).not.toHaveTextContent("1 / 2");
  clicar("Equipe");
  expect(botao("Equipe / Sul")).toHaveTextContent("1 / 1");
  expect(botao("Equipe / Norte")).toHaveTextContent("0 / 1");
  clicar("Equipe");
  expect(modal.queryByRole("button", {name: "Equipe / Sul"})).toBeNull();
});

it("abre e recolhe a lista mantendo a página até escolher um grupo", () => {
  painel();
  const topo = within(screen.getByRole("banner"));
  const seletor = topo.getByRole("button", {name: "Todos os grupos"});
  const perfis = topo.getByRole("button", {name: "Perfis"});
  fireEvent.click(seletor);
  const lista = screen.getByRole("region", {name: "Grupos e subdivisões"});
  expect(seletor.closest("header")).toContainElement(lista);
  expect(lista.closest("dialog")).toBeNull();
  expect(perfis).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("heading", {name: "Perfis"})).toBeVisible();
  clicar("Equipe");
  expect(screen.getByRole("heading", {name: "Perfis"})).toBeVisible();
  fireEvent.click(seletor);
  expect(lista).not.toBeInTheDocument();
  expect(seletor).toHaveAttribute("aria-expanded", "false");
  expect(perfis).toHaveAttribute("aria-current", "page");
  fireEvent.click(seletor);
  fireEvent.click(within(screen.getByRole("region", {name: "Grupos e subdivisões"})).getByRole("button", {name: "Todos os grupos"}));
  expect(screen.getByRole("heading", {name: "Todos os grupos"})).toBeVisible();
});

it("lembra a subdivisão ao navegar e ao alternar com os perfis pessoais", async () => {
  await simularGrupos({ ...grupo, ownedPersonalProfiles: ["a"] });
  painel();
  clicar("Todos os grupos");
  clicar("Equipe");
  clicar("Equipe / Sul");
  clicar("Tarefas");
  clicar("Perfis");
  expect(botao("Beta")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  fireEvent.click(within(screen.getByRole("banner")).getByRole("button", {name: "Perfis"}));
  expect(screen.queryByText("Beta")).toBeNull();
  const seletor = within(screen.getByRole("banner")).getByRole("button", {name: "Equipe / Sul"});
  fireEvent.click(seletor);
  expect(screen.queryByText("Beta")).toBeNull();
  const lista = within(screen.getByRole("region", {name: "Grupos e subdivisões"}));
  fireEvent.click(lista.getByRole("button", {name: "Equipe / Sul"}));
  expect(botao("Beta")).toBeVisible();
  fireEvent.click(seletor);
  expect(seletor).toHaveAttribute("aria-expanded", "true");
  expect(botao("Beta")).toBeVisible();
  fireEvent.click(seletor);
  expect(seletor).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(seletor);
  clicar("Equipe / Norte");
  clicar("Lixeira");
  clicar("Todos os grupos");
  clicar("Equipe");
  clicar("Equipe / Sul");
  clicar("Ver perfis");
  expect(botao("Equipe / Norte")).toBeVisible();
  expect(botao("Gama")).toBeVisible();
  expect(screen.queryByText("Beta")).toBeNull();
});

it("mantém grupos independentes em Perfis, Tarefas, Membros e Metas", () => {
  painel();
  const menu = within(screen.getByRole("navigation", {name: "Seções do painel"}));
  const ir = (nome: string) => fireEvent.click(menu.getByRole("button", {name: nome}));
  const topo = within(screen.getAllByRole("banner")[0]);
  const escolher = (atual: string, proximo: string) => {
    fireEvent.click(topo.getByRole("button", {name: atual}));
    fireEvent.click(within(screen.getByRole("region", {name: "Grupos"})).getByRole("button", {name: proximo}));
  };
  clicar("Todos os grupos");
  clicar("Equipe");
  clicar("Equipe / Norte");
  ir("Tarefas");
  escolher("Todos os grupos", "Geral");
  ir("Membros");
  escolher("Todos os grupos", "Equipe");
  ir("Metas");
  escolher("Todos os grupos", "Geral");
  ir("Tarefas");
  escolher("Geral", "Equipe");
  ir("Metas");
  expect(topo.getByRole("button", {name: "Geral"})).toBeVisible();
  ir("Membros");
  escolher("Equipe", "Todos os grupos");
  ir("Perfis");
  expect(botao("Equipe / Norte")).toBeVisible();
  expect(botao("Gama")).toBeVisible();
  ir("Tarefas");
  expect(topo.getByRole("button", {name: "Equipe"})).toBeVisible();
  ir("Membros");
  expect(topo.getByRole("button", {name: "Todos os grupos"})).toBeVisible();
});

it("compartilha a operação entre Operações, Financeiro, Sync e Marketing", () => {
  painel();
  const menu = within(screen.getByRole("navigation", { name: "Seções do painel" }));
  const ir = (nome: string) => fireEvent.click(menu.getByRole("button", { name: nome }));
  ir("Operações");
  fireEvent.click(within(screen.getByRole("listitem", { name: "Demonstração 2" })).getByRole("button", { name: "Ativar" }));
  ir("Financeiro");
  clicar("Demonstração 2");
  clicar("Demonstração local");
  fireEvent.click(menu.getByText("Sync"));
  fireEvent.click(menu.getByText("Marketing"));
  for (const secao of ["Produtos", "Sincronização", "Mapeamento", "Comparação", "Checkout Pool", "Script", "Clientes", "Pop-up", "Fluxos", "E-mail", "SMS"]) {
    ir(secao);
    expect(botao("Demonstração local")).toBeVisible();
  }
  clicar("Demonstração local");
  clicar("Todas as operações");
  ir("Operações");
  expect(botao("Todas as operações")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Ativa" })).toBeNull();
});

it("só apaga o perfil da lixeira depois de confirmar pelo nome", async () => {
  const { api } = await import("../lib/api");
  const apagar = vi.spyOn(api, "purgeProfile").mockResolvedValue({ ok: true });
  painel([{ ...perfis[0], archived_at: "2026-12-01" }]);
  clicar("Lixeira");
  clicar("Apagar Alpha permanentemente");
  clicar("Cancelar");
  expect(apagar).not.toHaveBeenCalled();
  clicar("Apagar Alpha permanentemente");
  clicar("Apagar permanentemente");
  await waitFor(() => expect(apagar).toHaveBeenCalledWith("a"));
});

it("confirma uma vez e apaga apenas os perfis marcados na lixeira", async () => {
  const { api } = await import("../lib/api");
  const apagar = vi.spyOn(api, "purgeProfile").mockResolvedValue({ ok: true });
  painel(perfis.map(p => ({ ...p, archived_at: "2026-12-01" })));
  clicar("Lixeira");
  for (const nome of ["Alpha", "Beta"]) fireEvent.click(screen.getByLabelText("Selecionar " + nome));
  clicar("Apagar permanentemente");
  const dialogo = () => screen.getByRole("dialog", { name: "Apagar 2 perfis permanentemente?" });
  expect(dialogo()).toHaveTextContent("Alpha");
  expect(dialogo()).toHaveTextContent("Beta");
  expect(dialogo()).not.toHaveTextContent("Gama");
  clicar("Cancelar");
  expect(apagar).not.toHaveBeenCalled();
  clicar("Apagar permanentemente");
  fireEvent.click(within(dialogo()).getByRole("button", { name: "Apagar permanentemente" }));
  await waitFor(() => expect(screen.getByText("2 perfis apagados permanentemente.")).toBeVisible());
  expect(apagar.mock.calls).toEqual([["a"], ["b"]]);
});
