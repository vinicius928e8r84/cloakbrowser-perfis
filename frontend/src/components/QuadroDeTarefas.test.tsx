import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";
import type { Tarefa, TarefaCompleta } from "../lib/crmApi";
import { simularGrupos } from "../lib/gruposDeTeste";
import { instalarListas } from "../lib/listasSuspensas";
import { QuadroDeTarefas } from "./QuadroDeTarefas";

const listarTarefas = vi.fn();
const listarPessoas = vi.fn();
const criarTarefa = vi.fn();
const atualizarTarefa = vi.fn();
const obterTarefa = vi.fn();
const comentar = vi.fn();

vi.mock("../lib/crmApi", async (original) => {
  const modulo = await original<typeof import("../lib/crmApi")>();
  return {
    ...modulo,
    crmApi: {
      listarTarefas: (...args: unknown[]) => listarTarefas(...args),
      listarPessoas: (...args: unknown[]) => listarPessoas(...args),
      criarTarefa: (...args: unknown[]) => criarTarefa(...args),
      atualizarTarefa: (...args: unknown[]) => atualizarTarefa(...args),
      obterTarefa: (...args: unknown[]) => obterTarefa(...args),
      comentar: (...args: unknown[]) => comentar(...args),
    },
  };
});

function tarefa(extra: Partial<Tarefa> = {}): Tarefa {
  return {
    id: "t1",
    pode_editar: true,
    titulo: "Revisar logins da loja",
    estado: "a_fazer",
    prioridade: "alta",
    responsavel: { id: "p1", nome: "Nora" },
    equipe: null,
    prazo: null,
    concluido_em: null,
    links: [],
    comentarios: 0,
    atualizado_em: "2026-01-02T10:00:00Z",
    ...extra,
  };
}

const aberta: TarefaCompleta = {
  ...tarefa({ id: "t2", titulo: "Aquecer perfil novo", estado: "fazendo" }),
  descricao: "Deixar aberto por duas horas.",
  eventos: [
    { id: "e1", tipo: "comentario", texto: "Comecei agora.", pessoa: { id: "p1", nome: "Nora" }, criado_em: "2026-01-02T11:00:00Z" },
  ],
};

beforeEach(() => {
  vi.clearAllMocks();
  listarPessoas.mockResolvedValue({ itens: [{ id: "p1", nome: "Nora", email: "nora@example.com", papel: "operador", ativo: true, equipes: [] }] });
  atualizarTarefa.mockImplementation(async (id: string, dados: Partial<Tarefa>) => ({ ...tarefa({ id }), ...dados }));
  obterTarefa.mockResolvedValue(aberta);
  comentar.mockResolvedValue({ id: "e2", tipo: "comentario", texto: "ok", pessoa: null, criado_em: "2026-01-02T12:00:00Z" });
});

describe("QuadroDeTarefas", () => {
  it("mostra as tarefas nas colunas e conta cada uma", async () => {
    listarTarefas.mockResolvedValue({ itens: [tarefa(), tarefa({ id: "t2", titulo: "Aquecer perfil novo", estado: "fazendo" })] });
    render(<QuadroDeTarefas usuarioId="p1" />);

    expect(await screen.findByRole("button", { name: "Abrir tarefa Revisar logins da loja" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Abrir tarefa Aquecer perfil novo" })).toBeInTheDocument();
    const colunaAFazer = screen.getByRole("region", { name: "Coluna A fazer" });
    expect(colunaAFazer).toHaveTextContent("1");
    expect(screen.getByRole("region", { name: "Coluna Em andamento" })).toHaveTextContent("1");
  });

  it("avisa quando não há tarefa e quando o filtro não acha nada", async () => {
    listarTarefas.mockResolvedValue({ itens: [] });
    render(<QuadroDeTarefas usuarioId="p1" />);
    expect(await screen.findByText(/Nenhuma tarefa ainda/)).toBeInTheDocument();
  });

  it("filtra pela busca e pela prioridade", async () => {
    listarTarefas.mockResolvedValue({
      itens: [tarefa(), tarefa({ id: "t2", titulo: "Aquecer perfil novo", prioridade: "baixa" })],
    });
    render(<QuadroDeTarefas usuarioId="p1" />);
    await screen.findByRole("button", { name: "Abrir tarefa Aquecer perfil novo" });

    fireEvent.click(screen.getByRole("button", { name: "Filtrar tarefas" }));
    fireEvent.change(screen.getByRole("searchbox", { name: "Pesquisar tarefas" }), { target: { value: "aquecer" } });
    expect(screen.queryByRole("button", { name: "Abrir tarefa Revisar logins da loja" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Abrir tarefa Aquecer perfil novo" })).toBeInTheDocument();

    fireEvent.change(screen.getByRole("searchbox", { name: "Pesquisar tarefas" }), { target: { value: "" } });
    fireEvent.change(screen.getByRole("combobox", { name: "Filtrar por prioridade" }), { target: { value: "alta" } });
    expect(screen.getByRole("button", { name: "Abrir tarefa Revisar logins da loja" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Abrir tarefa Aquecer perfil novo" })).not.toBeInTheDocument();
  });

  it("cria tarefa pelo formulário e coloca no quadro", async () => {
    listarTarefas.mockResolvedValue({ itens: [] });
    criarTarefa.mockResolvedValue(tarefa({ id: "t9", titulo: "Conferir proxy", estado: "a_fazer" }));
    render(<QuadroDeTarefas usuarioId="p1" />);
    await screen.findByText(/Nenhuma tarefa ainda/);

    fireEvent.click(screen.getByRole("button", { name: /Nova tarefa/ }));
    const controle = screen.getByRole("switch", { name: "Mostrar para todos os membros" });
    expect(controle).not.toBeChecked();
    expect(screen.getByLabelText("Prioridade")).toBeVisible();
    expect(screen.getByLabelText("Descrição")).toBeVisible();
    fireEvent.click(controle);
    expect(controle).toBeChecked();
    fireEvent.change(screen.getByLabelText("Título"), { target: { value: "Conferir proxy" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar tarefa" }));

    expect(await screen.findByRole("button", { name: "Abrir tarefa Conferir proxy" })).toBeInTheDocument();
    expect(criarTarefa).toHaveBeenCalledWith(expect.objectContaining({ titulo: "Conferir proxy", estado: "a_fazer", mostrar_equipe: true }));
  });

  it("exibe cada destino uma vez e salva a subdivisão selecionada", async () => {
    await simularGrupos({
      groups: ["Geral", "Lojas", "Equipe"],
      subdivisions: { Geral: ["Perfis existentes"], Lojas: ["Shopify"], Equipe: ["Sul"] },
      somenteSubgrupos: ["Equipe"],
    });
    listarTarefas.mockResolvedValue({ itens: [] });
    criarTarefa.mockResolvedValue(tarefa({ titulo: "Conferir catálogo" }));
    const removerListas = instalarListas();
    try {
      render(<QuadroDeTarefas usuarioId="p1" />);
      fireEvent.click(await screen.findByRole("button", { name: "Nova tarefa" }));
      const grupo = screen.getByRole("combobox", { name: "Grupo" });
      fireEvent.click(grupo);
      const lista = screen.getByRole("listbox", { name: "Grupo" });
      expect(Array.from(lista.children, item => item.textContent)).toEqual([
        "Todos os grupos", "Geral", "Geral / Perfis existentes", "Lojas", "Lojas / Shopify", "Equipe / Sul",
      ]);
      fireEvent.click(within(lista).getByRole("option", { name: "Lojas / Shopify" }));
      expect(grupo).toHaveDisplayValue("Lojas / Shopify");
      fireEvent.change(screen.getByLabelText("Título"), { target: { value: "Conferir catálogo" } });
      fireEvent.click(screen.getByRole("button", { name: "Salvar tarefa" }));
      await waitFor(() => expect(criarTarefa).toHaveBeenCalledWith(expect.objectContaining({
        destino: { grupo: "Lojas", subgrupo: "Shopify" },
      })));
    } finally {
      removerListas();
    }
  });

  it("abre o painel, mostra o histórico e envia comentário", async () => {
    listarTarefas.mockResolvedValue({ itens: [tarefa({ id: "t2", titulo: "Aquecer perfil novo", estado: "fazendo" })] });
    render(<QuadroDeTarefas usuarioId="p1" />);

    fireEvent.click(await screen.findByRole("button", { name: "Abrir tarefa Aquecer perfil novo" }));
    expect(await screen.findByText("Comecei agora.")).toBeInTheDocument();
    expect(obterTarefa).toHaveBeenCalledWith("t2");

    fireEvent.change(screen.getByRole("textbox", { name: "Novo comentário" }), { target: { value: "Feito pela metade." } });
    fireEvent.click(screen.getByRole("button", { name: "Comentar" }));
    await waitFor(() => expect(comentar).toHaveBeenCalledWith("t2", "Feito pela metade."));
  });

  it("muda o estado pelo painel e avisa o quadro", async () => {
    listarTarefas.mockResolvedValue({ itens: [tarefa({ id: "t2", titulo: "Aquecer perfil novo", estado: "fazendo" })] });
    render(<QuadroDeTarefas usuarioId="p1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Abrir tarefa Aquecer perfil novo" }));
    await screen.findByLabelText("Estado da tarefa");

    fireEvent.change(screen.getByLabelText("Estado da tarefa"), { target: { value: "feito" } });
    await waitFor(() => expect(atualizarTarefa).toHaveBeenCalledWith("t2", { estado: "feito" }));
  });

  it("mostra o motivo vindo da API quando a carga falha", async () => {
    listarTarefas.mockRejectedValue(new ApiError(403, "Seu acesso é só de leitura."));
    render(<QuadroDeTarefas usuarioId="p1" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Seu acesso é só de leitura.");
  });
});

it("separa as tarefas da sessão, preserva revisão e vincula o perfil escolhido", async () => {
  listarTarefas.mockResolvedValue({ itens: [tarefa(), tarefa({ id: "t3", titulo: "Aprovar texto", estado: "revisao", responsavel: null })] });
  criarTarefa.mockResolvedValue(tarefa({ id: "t9", titulo: "Conferir catálogo" }));
  render(<QuadroDeTarefas perfis={[{ id: "pf2", name: "Loja" }]} usuarioId="p1" />);
  await screen.findByRole("button", { name: "Abrir tarefa Revisar logins da loja" });
  expect(screen.getByRole("button", { name: "Minhas tarefas" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.queryByText("Aprovar texto")).toBeNull();
  expect(screen.getByText("Revisar logins da loja")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Todas as tarefas" }));
  expect(screen.getByRole("region", { name: "Coluna Revisão" })).toHaveTextContent("Aprovar texto");
  fireEvent.click(screen.getByRole("button", { name: "Adicionar tarefa em Em andamento" }));
  fireEvent.change(screen.getByLabelText("Título"), { target: { value: "Conferir catálogo" } });
  fireEvent.change(screen.getByRole("combobox", { name: "Perfil" }), { target: { value: "pf2" } });
  fireEvent.change(screen.getByRole("combobox", { name: "Responsável" }), { target: { value: "p1" } });
  fireEvent.click(screen.getByRole("button", { name: "Salvar tarefa" }));
  await waitFor(() => expect(criarTarefa).toHaveBeenCalledWith(expect.objectContaining({
    titulo: "Conferir catálogo", estado: "fazendo", responsavel_id: "p1", links: [{ kind: "perfil", ref_id: "pf2" }],
  })));
});

it("abre tarefa compartilhada em modo de consulta", async () => {
  const compartilhada = { ...aberta, pode_editar: false, responsavel: null };
  listarTarefas.mockResolvedValue({ itens: [compartilhada] });
  obterTarefa.mockResolvedValue(compartilhada);
  render(<QuadroDeTarefas usuarioId="p1" />);
  fireEvent.click(screen.getByRole("button", { name: "Todas as tarefas" }));
  fireEvent.click(await screen.findByRole("button", { name: "Abrir tarefa Aquecer perfil novo" }));
  expect(await screen.findByText("Somente leitura")).toBeVisible();
  expect(screen.getByLabelText("Estado da tarefa")).toBeDisabled();
  expect(screen.getByText("Comecei agora.")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Editar tarefa" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Comentar" })).toBeNull();
});

it("combina grupo com a aba atual e volta a mostrar tarefas sem grupo", async () => {
  listarTarefas.mockResolvedValue({ itens: [
    tarefa({ titulo: "Da subdivisão", links: [{ id: "g", kind: "grupo", ref_id: '["Loja","Norte"]', rotulo: "Loja / Norte" }] }),
    tarefa({ id: "t2", titulo: "Do perfil", responsavel: null, links: [{ id: "p", kind: "perfil", ref_id: "perfil1", rotulo: "Perfil" }] }),
    tarefa({ id: "t3", titulo: "Sem grupo" }),
  ] });
  const props = { usuarioId: "p1", gruposDosPerfis: { perfil1: "Loja" } };
  const tela = render(<QuadroDeTarefas {...props} grupo="Loja" />);
  expect(await screen.findByText("Da subdivisão")).toBeVisible();
  expect(screen.queryByText("Do perfil")).toBeNull();
  expect(screen.queryByText("Sem grupo")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Todas as tarefas" }));
  expect(screen.getByText("Do perfil")).toBeVisible();
  expect(screen.queryByText("Sem grupo")).toBeNull();
  tela.rerender(<QuadroDeTarefas {...props} grupo="" />);
  expect(screen.getByText("Sem grupo")).toBeVisible();
});
