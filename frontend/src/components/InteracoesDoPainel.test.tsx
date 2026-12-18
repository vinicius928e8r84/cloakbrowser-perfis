import { simularGrupos } from "../lib/gruposDeTeste";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { crmApi } from "../lib/crmApi";
import { readGroups } from "../lib/localGroups";
import { instalarListas } from "../lib/listasSuspensas";
import { TagsDoFormulario } from "./TagsDoFormulario";
import { PaginaDoPerfil } from "./PaginaDoPerfil";

import { botao, clicar, grupo, painel, perfil, perfis } from "./apoioInteracoesDoPainel";

beforeEach(async () => {
  localStorage.clear();
  await simularGrupos(grupo);
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: null });
});
afterEach(() => {
  localStorage.clear();
  vi.restoreAllMocks();
});

it("o nome expande o grupo e a pasta filtra os perfis", () => {
  painel([...perfis.map(p => ({ ...p, archived_at: "2026-12-01" })), perfil("d", "Ativo", "pt-BR", "Loja")]);
  expect(botao("Todos os grupos")).toBeVisible();
  clicar("Lixeira");
  expect(screen.queryByText("Ativo")).toBeNull();
  expect(within(screen.getByRole("complementary")).queryByText("Grupos")).toBeNull();
  clicar("Todos os grupos");
  const modal = within(screen.getByRole("region", { name: "Grupos e pastas" }));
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
  fireEvent.click(within(screen.getByRole("region", {name: "Grupos e pastas"})).getByRole("button", { name: "Todos os grupos" }));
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
  expect(botao("Tags")).toHaveAttribute("aria-expanded", "true");
  expect(botao("Loja")).toHaveAttribute("aria-pressed", "true");
  expect(botao("Social")).toHaveAttribute("aria-pressed", "false");
  expect(botao("Alpha")).toBeVisible();
  expect(botao("Beta")).toBeVisible();
  expect(screen.queryByText("Gama")).toBeNull();
  expect(screen.queryByLabelText("Limpar seleção")).toBeNull();
  expect(screen.getByLabelText("Selecionar Beta")).not.toBeChecked();
  const busca = screen.getByLabelText("Pesquisar perfis");
  fireEvent.change(busca, { target: { value: "Brasil" } });
  expect(screen.queryByText("Beta")).toBeNull();
  expect(screen.queryByText("Gama")).toBeNull();
  clicar("Loja");
  expect(botao("Gama")).toBeVisible();
  expect(screen.queryByText("Beta")).toBeNull();
});

it("permite combinar e desmarcar tags na lista, inclusive a partir da segunda página", () => {
  painel([...perfis, ...Array.from({ length: 6 }, (_, i) => perfil(String(i), "Loja " + i, "pt-BR", "Social"))]);
  clicar("Próxima página");
  clicar("Social");
  expect(botao("Gama")).toBeVisible();
  expect(screen.queryByText("Alpha")).toBeNull();
  expect(botao("Social")).toHaveAttribute("aria-pressed", "true");
  clicar("Loja");
  expect(botao("Alpha")).toBeVisible();
  expect(botao("Gama")).toBeVisible();
  clicar("Loja");
  expect(botao("Gama")).toBeVisible();
  expect(screen.queryByText("Alpha")).toBeNull();
});

it("reúne perfis com qualquer tag marcada e mantém todas as tags na faixa", () => {
  const ambas = { ...perfis[0], id: "d", name: "Delta", tags: [...perfis[0].tags, ...perfis[2].tags] };
  painel([...perfis, ambas, perfil("0", "Épsilon", "pt-BR", "Equipe Azul")]);
  const faixa = within(screen.getByRole("group", { name: "Filtrar perfis por tag" }));
  clicar("Loja");
  clicar("Social");
  expect(faixa.getByRole("button", { name: "Loja", pressed: true })).toBeVisible();
  expect(faixa.getByRole("button", { name: "Social", pressed: true })).toBeVisible();
  expect(faixa.getByRole("button", { name: "Equipe Azul", pressed: false })).toBeVisible();
  expect(botao("Alpha")).toBeVisible();
  expect(botao("Gama")).toBeVisible();
  expect(botao("Delta")).toBeVisible();
  expect(screen.queryByText("Épsilon")).toBeNull();
  clicar("Equipe Azul");
  expect(botao("Épsilon")).toBeVisible();
  clicar("Tags");
  clicar("Tags");
  expect(faixa.getAllByRole("button", { pressed: true })).toHaveLength(3);
  clicar("Social");
  expect(screen.queryByText("Gama")).toBeNull();
  expect(botao("Delta")).toBeVisible();
  clicar("Loja");
  expect(screen.queryByText("Delta")).toBeNull();
  clicar("Equipe Azul");
  expect(faixa.queryAllByRole("button", { pressed: true })).toHaveLength(0);
  expect(botao("Gama")).toBeVisible();
});

it("guarda a nova tag somente na pasta em que foi criada", async () => {
  painel();
  clicar("Todos os grupos");
  clicar("Equipe");
  clicar("Equipe / Norte");
  expect(screen.queryByText("Alpha")).toBeNull();
  clicar("Nova tag");
  fireEvent.change(screen.getByLabelText("Nova tag"), { target: { value: "Urgente" } });
  clicar("Adicionar tag");
  expect(await screen.findByRole("button", { name: "Urgente" })).toBeVisible();
  expect(readGroups().tagsPastas?.Equipe.Norte.map(t => t.tag)).toContain("Urgente");
  clicar("Urgente");
  expect(screen.getByText("Nenhum perfil corresponde aos filtros.")).toBeVisible();
  clicar("Urgente");
  expect(botao("Gama")).toBeVisible();
  clicar("Equipe / Norte");
  clicar("Equipe / Sul");
  expect(screen.queryByRole("button", { name: "Urgente" })).toBeNull();
  clicar("Equipe / Sul");
  fireEvent.click(within(screen.getByRole("region", { name: "Grupos e pastas" })).getByRole("button", { name: "Todos os grupos" }));
  expect(screen.queryByRole("button", { name: "Urgente" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Nova tag" })).toBeNull();
  fireEvent.click(within(screen.getByRole("complementary")).getByRole("button", { name: "Perfis" }));
  expect(screen.queryByRole("button", { name: "Urgente" })).toBeNull();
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
  const todos = screen.getByRole("checkbox", { name: "Selecionar todos os perfis visíveis" });
  expect(todos).not.toBePartiallyChecked();
  fireEvent.click(screen.getByRole("checkbox", { name: "Selecionar Loja 0" }));
  expect(todos).toBePartiallyChecked();
  fireEvent.click(todos);
  expect(todos).toBeChecked();
  expect(todos).not.toBePartiallyChecked();
  expect(screen.getByText("7 selecionados")).toBeVisible();
  clicar("Próxima página");
  expect(screen.queryByText("Limpar seleção")).toBeNull();
  fireEvent.click(screen.getByLabelText("Selecionar Loja 7"));
  fireEvent.click(screen.getByRole("tab", { name: "Abertos" }));
  expect(screen.queryByText("Limpar seleção")).toBeNull();
  expect(screen.queryByRole("button", { name: /Visualização em/ })).toBeNull();
});

it("alterna as colunas sem fechar o menu e mantém as ações", () => {
  painel();
  clicar("Personalizar colunas");
  const alternar = (name: string) => fireEvent.click(screen.getByRole("checkbox", { name }));
  alternar("Perfil");
  expect(screen.queryByText("Alpha")).toBeNull();
  expect(botao("Abrir Alpha")).toBeVisible();
  expect(screen.getByLabelText("Selecionar Alpha")).toBeVisible();
  alternar("Conexão");
  alternar("Tag");
  alternar("Descrição");
  alternar("Processo");
  alternar("Fixar");
  expect(screen.getAllByRole("columnheader")).toHaveLength(3);
  expect(botao("Opções de Alpha")).toBeVisible();
  alternar("Perfil");
  expect(botao("Alpha")).toBeVisible();
  fireEvent.keyDown(botao("Mover Perfil"), { key: "Escape" });
  expect(botao("Personalizar colunas")).toHaveAttribute("aria-expanded", "false");
});

it("agrupa as seis ações sem excluir antes da confirmação", () => {
  painel();
  for (const nome of ["Alpha", "Beta"]) fireEvent.click(screen.getByLabelText(`Selecionar ${nome}`));
  const menu = "Ações dos perfis selecionados";
  expect(screen.queryByRole("button", { name: "Mover" })).toBeNull();
  clicar(menu);
  const grupo = within(screen.getByRole("group", { name: menu }));
  expect(grupo.getAllByRole("button").map(b => b.textContent)).toEqual(["Aquecer", "Gerar loja", "Publicar loja", "Mover", "Aplicar tags", "Excluir"]);
  clicar("Aplicar tags");
  expect(screen.getByRole("dialog")).toHaveTextContent("Alpha, Beta");
  clicar("Cancelar");
  clicar(menu);
  clicar("Excluir");
  expect(screen.getByRole("dialog")).toHaveTextContent("restaurar os perfis na lixeira");
  clicar("Cancelar");
  expect(screen.getByText("2 selecionados")).toBeVisible();
});

it("move só os perfis marcados para a pasta escolhida", async () => {
  painel();
  fireEvent.click(screen.getByLabelText("Selecionar Alpha"));
  clicar("Ações dos perfis selecionados");
  clicar("Mover");
  const modal = within(screen.getByRole("dialog"));
  fireEvent.change(modal.getByLabelText("Grupo"), { target: { value: "Equipe" } });
  fireEvent.change(modal.getByLabelText("Pasta"), { target: { value: "Sul" } });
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
  expect(conta).toHaveTextContent("Pessoa de teste");
  expect(conta).toHaveTextContent("Membro");
  fireEvent.click(conta);
  expect(screen.queryByRole("button", { name: "Minha conta" })).not.toBeInTheDocument();
  clicar("Opções da conta");
  const menu = within(screen.getByRole("dialog", { name: "Opções da conta" }));
  expect(menu.getByText("Membros")).toBeVisible();
  fireEvent.click(menu.getByRole("button", { name: /Minha equipe/ }));
  expect(await screen.findByRole("heading", { name: "Membros 0" })).toBeVisible();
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
  fireEvent.click(await screen.findByRole("button", { name: "Opções da conta" }));
  clicar(/Índice de telas/);
  expect(screen.getByText("Tipografia · Inter")).toBeVisible();
  expect(screen.getByRole("heading", { name: "Espaçamentos e alturas" })).toBeVisible();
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

it("conta perfis abertos e totais somente nas pastas", () => {
  painel(perfis.map(p => p.id === "b" ? { ...p, status: "running" } : p));
  clicar("Todos os grupos");
  const modal = within(screen.getByRole("region", {name: "Grupos e pastas"}));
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
  const lista = screen.getByRole("region", {name: "Grupos e pastas"});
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
  fireEvent.click(within(screen.getByRole("region", {name: "Grupos e pastas"})).getByRole("button", {name: "Todos os grupos"}));
  expect(screen.getByRole("heading", {name: "Todos os grupos"})).toBeVisible();
});

it("lembra a pasta ao navegar e ao alternar com os perfis pessoais", async () => {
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
  const lista = within(screen.getByRole("region", {name: "Grupos e pastas"}));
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

it("abre avisos abaixo do sino e devolve o foco com Escape", async () => {
  vi.spyOn(crmApi, "notificacoes").mockResolvedValue({ proximo: null, itens: [] });
  painel(perfis);
  const sino = botao("Notificações");
  vi.spyOn(sino, "getBoundingClientRect").mockReturnValue(new DOMRect(560, 12, 32, 32));
  fireEvent.click(sino);
  const caixa = screen.getByRole("dialog", { name: "Notificações" });
  await within(caixa).findByText("Nenhuma notificação disponível.");
  expect(caixa).toHaveStyle({ top: "50px", maxHeight: innerHeight - 58 + "px" });
  const fechar = within(caixa).getByRole("button", { name: "Fechar" });
  fireEvent.keyDown(fechar, { key: "Escape" });
  expect(caixa).not.toBeInTheDocument();
  expect(sino).toHaveFocus();
  expect(sino).toHaveAttribute("aria-expanded", "false");
});
