import * as grupos from "../lib/localGroups";
import { simularGrupos } from "../lib/gruposDeTeste";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PaginaDeMetas } from "./PaginaDeMetas";
import { PaginaDePessoas } from "./PaginaDePessoas";
import { PaginaDoPerfil } from "./PaginaDoPerfil";
import { amizadesAlteradas, crmApi, type MetaDoCrm, type PessoaDoCrm } from "../lib/crmApi";

const meta: MetaDoCrm = {
  id: "m1",
  titulo: "Lojas prontas para revisão",
  metrica: "perfis_ativos",
  alvo: 8,
  valor_atual: 6,
  periodo: "mes",
  inicio: "2026-12-01",
  fim: "2026-12-31",
  percentual: 75,
  responsavel: null,
  equipe: null,
};

const pessoa: PessoaDoCrm = {
  id: "p1",
  nome: "Marina Alves",
  email: "marina@exemplo.test",
  papel: "admin",
  ativo: true,
  equipes: [{ id: "e1", nome: "Operações" }],
  ultimo_login_em: null,
};

beforeEach(() => {
  vi.restoreAllMocks();
});

describe("página de metas", () => {
  it("filtra as metas e as atualizações pelo grupo selecionado", async () => {
    const vinculada = { ...meta, id: "m2", titulo: "Meta da equipe", equipe: pessoa.equipes[0]!, criado_em: "2026-12-01" };
    vi.spyOn(crmApi, "listarMetas").mockResolvedValue({ itens: [vinculada, { ...meta, criado_em: vinculada.criado_em }] });
    const pagina = render(<PaginaDeMetas grupo="Operações" />);
    expect(await screen.findAllByText(vinculada.titulo)).toHaveLength(2);
    expect(screen.queryByText(meta.titulo)).toBeNull();
    pagina.rerender(<PaginaDeMetas />);
    expect(screen.getAllByText(meta.titulo)).toHaveLength(2);
  });

  it("mostra o progresso de cada meta", async () => {
    vi.spyOn(crmApi, "listarMetas").mockResolvedValue({ itens: [meta] });
    render(<PaginaDeMetas />);
    expect(await screen.findByText("Lojas prontas para revisão")).toBeInTheDocument();
    expect(screen.getByText("de 8")).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Progresso de Lojas prontas para revisão" })).toHaveAttribute("aria-valuenow", "75");
  });

  it("valida o valor atual antes de enviar qualquer alteração na meta", async () => {
    vi.spyOn(crmApi, "listarMetas").mockResolvedValue({ itens: [meta] });
    const editar = vi.spyOn(crmApi, "atualizarMeta").mockResolvedValue(meta);
    const progresso = vi.spyOn(crmApi, "lancarProgresso").mockResolvedValue(meta);
    render(<PaginaDeMetas />);
    fireEvent.click(await screen.findByRole("button", { name: "Opções de " + meta.titulo }));
    fireEvent.click(screen.getByRole("button", { name: "Editar meta" }));
    const modal = within(screen.getByRole("dialog", { name: "Editar meta" }));
    fireEvent.change(modal.getByLabelText("Atual"), { target: { value: "invalido" } });
    fireEvent.click(modal.getByRole("button", { name: "Salvar" }));
    expect(await modal.findByRole("alert")).toHaveTextContent("campo Atual");
    expect(editar).not.toHaveBeenCalled();
    expect(progresso).not.toHaveBeenCalled();
    fireEvent.change(modal.getByLabelText("Atual"), { target: { value: "7,5" } });
    fireEvent.click(modal.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(progresso).toHaveBeenCalledExactlyOnceWith(meta.id, 7.5));
  });

  it("cria uma meta pelo formulário", async () => {
    const listar = vi.spyOn(crmApi, "listarMetas").mockResolvedValue({ itens: [] });
    const criar = vi.spyOn(crmApi, "criarMeta").mockResolvedValue({ ...meta, id: "m2", titulo: "Produtos cadastrados" });
    render(<PaginaDeMetas />);
    expect(await screen.findByText("Nenhuma meta cadastrada")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Nova meta" }));
    const form = within(screen.getByRole("dialog", { name: "Nova meta" }));
    fireEvent.change(form.getByLabelText("Objetivo"), { target: { value: "Produtos cadastrados" } });
    fireEvent.change(form.getByLabelText("Meta"), { target: { value: "40" } });
    fireEvent.change(form.getByLabelText("Prazo"), { target: { value: "2026-12-31" } });
    fireEvent.click(form.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(criar).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
      titulo: "Produtos cadastrados", alvo: 40, fim: "2026-12-31", periodo: "mes",
    })));
    await waitFor(() => expect(listar).toHaveBeenCalledTimes(2));
  });
});

describe("página de pessoas", () => {
  it("ignora cadastros sem vínculo e mostra o contador zerado", async () => {
    vi.spyOn(crmApi, "listarPessoas").mockImplementation(async escopo => ({
      itens: escopo ? [] : [pessoa],
    }));
    render(<PaginaDePessoas />);
    expect(await screen.findByText("Adicione amigos em Configurações → Amigos.")).toBeVisible();
    expect(screen.getByRole("heading", { name: "Membros 0" })).toBeVisible();
    expect(screen.queryByText(pessoa.nome)).toBeNull();
  });

  it("atualiza o contador quando uma amizade é aceita em Configurações", async () => {
    const listar = vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [] });
    render(<PaginaDePessoas />);
    await screen.findByText("Adicione amigos em Configurações → Amigos.");
    listar.mockImplementation(async escopo => ({ itens: escopo === "amigos" ? [pessoa] : [] }));
    fireEvent(window, new Event(amizadesAlteradas));
    expect(await screen.findByRole("heading", { name: "Membros 1" })).toBeVisible();
    expect(screen.getByText(pessoa.nome)).toBeVisible();
  });

  it("mostra pessoas sem grupo e remove a seção Equipe", async () => {
    vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [pessoa] });
    render(<PaginaDePessoas />);
    expect(await screen.findByText("Marina Alves")).toBeInTheDocument();
    expect(screen.getByRole("heading", {name: "Sem grupo"})).toBeInTheDocument();
    expect(screen.queryByRole("heading", {name: "Equipe"})).toBeNull();
  });

  it("filtra pela busca e mostra o vazio", async () => {
    vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [pessoa] });
    render(<PaginaDePessoas />);
    await screen.findByText("Marina Alves");
    fireEvent.change(screen.getByLabelText("Pesquisar membros ou grupos"), { target: { value: "ninguém" } });
    expect(screen.getByText("Nenhum grupo ou membro encontrado")).toBeInTheDocument();
    expect(screen.queryByText("Marina Alves")).toBeNull();
  });

  it("abre e fecha o menu e edita um membro sem grupo", async () => {
    vi.spyOn(crmApi, "sessao").mockResolvedValue({modo: "sessao", pessoa: {id: "dono", papel: "fundador", nome: "Dono"}});
    vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({itens: [pessoa]});
    render(<PaginaDePessoas />);
    const nome = await screen.findByRole("button", {name: "Opções de " + pessoa.nome});
    expect(screen.queryByRole("button", {name: "Cadastrar membro"})).toBeNull();
    expect(screen.queryByRole("button", {name: /Membros por grupo/})).toBeNull();
    fireEvent.click(nome);
    expect(nome).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(nome);
    expect(nome).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(nome);
    fireEvent.click(screen.getByRole("button", {name: "Editar membro"}));
    expect(screen.getByRole("dialog")).toHaveTextContent("Editar membro");
  });
});

describe("página do perfil", () => {
  it("exige nome antes de criar", async () => {
    const destino = vi.fn();
    const criar = vi.fn().mockResolvedValue(true);
    render(<PaginaDoPerfil profile={null} aba="Perfil" systemStatus={null}
      local={{ ...grupos.readGroups(), groups: ["Geral"] }} destino={{ grupo: "Geral", subdivisao: null }} erro={null} salvando={false}
      onCriar={criar} onSalvar={vi.fn()} onFechar={vi.fn()} onDestino={destino} />);
    fireEvent.click(screen.getByRole("button", { name: /Criar perfil/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Dê um nome ao perfil.");
    expect(criar).not.toHaveBeenCalled();
  });

  it.each([["", null], ["Operações", null], ["Operações", "Sul"]] as const)("cria o perfil no local aberto (%s / %s)", async (grupo, subdivisao) => {
    const destino = vi.fn();
    const criar = vi.fn().mockResolvedValue(true);
    render(<PaginaDoPerfil profile={null} aba="Perfil" systemStatus={null}
      local={{ ...grupos.readGroups(), groups: ["Geral", "Operações"], subdivisions: {"Operações": ["Sul"]} }} destino={{ grupo, subdivisao }} erro={null} salvando={false}
      onCriar={criar} onSalvar={vi.fn()} onFechar={vi.fn()} onDestino={destino} />);
    fireEvent.change(screen.getByLabelText("Nome do perfil"), { target: { value: "Aurora Studio" } });
    expect(screen.queryByLabelText("Grupo")).toBeNull();
    expect(screen.queryByLabelText("Subdivisão")).toBeNull();
    fireEvent.change(screen.getByLabelText("Proxy"), { target: { value: "192.0.2.21:8000" } });
    await waitFor(() => expect(screen.getByRole("button", { name: "Criar perfil" })).toBeEnabled(), { timeout: 2500 });
    fireEvent.click(screen.getByRole("button", { name: /Criar perfil/ }));
    await waitFor(() => expect(criar).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ grupo, subdivisao: subdivisao ?? undefined, name: "Aurora Studio", proxy: "192.0.2.21:8000" }),
      expect.any(Function), false,
    ));

  });
});

it("confirma a exclusão de um membro em um subgrupo", async () => {
  vi.spyOn(crmApi, "sessao").mockResolvedValue({modo: "sessao", pessoa: {id: "dono", papel: "fundador", nome: "Dono"}});
  vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({itens: [pessoa]});
  const excluir = vi.spyOn(crmApi, "excluirMembro").mockResolvedValue({});
  await simularGrupos({groups: ["Geral"], subdivisions: {Geral: ["Sul"]}, members: {
    Geral: [{email: pessoa.email, role: "Membro", addedAt: "", raiz: false, subgrupos: ["Sul"]}],
  }});
  render(<PaginaDePessoas />);
  const opcoes = await screen.findByRole("button", {name: "Opções de " + pessoa.nome});
  const abrir = () => {
    fireEvent.click(opcoes);
    fireEvent.click(screen.getByRole("button", {name: "Excluir membro"}));
  };
  abrir();
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Cancelar"}));
  expect(excluir).not.toHaveBeenCalled();
  abrir();
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Excluir membro"}));
  await waitFor(() => expect(excluir).toHaveBeenCalledExactlyOnceWith(pessoa.email));
});

it("permite ao gestor Plus remover apenas o vínculo com seu grupo", async () => {
  vi.spyOn(crmApi, "sessao").mockResolvedValue({modo: "sessao", pessoa: {id: "gestor", papel: "plus", nome: "Gestor"}});
  vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({itens: [{...pessoa, papel: "essencial"}]});
  const retirar = vi.spyOn(grupos, "retirarPessoaDoGrupo").mockResolvedValue();
  await simularGrupos({groups: ["Geral"], gruposGerenciados: ["Geral"], members: {
    Geral: [{email: pessoa.email, role: "Membro", addedAt: ""}],
  }});
  render(<PaginaDePessoas />);
  const opcoes = await screen.findByRole("button", {name: "Opções de " + pessoa.nome});
  fireEvent.click(opcoes);
  expect(screen.getByRole("button", {name: "Editar membro"})).toBeDisabled();
  expect(screen.getByRole("button", {name: "Excluir membro"})).toBeDisabled();
  fireEvent.click(screen.getByRole("button", {name: "Remover do grupo"}));
  expect(retirar).not.toHaveBeenCalled();
  const modal = within(screen.getByRole("dialog", {name: "Remover do grupo?"}));
  fireEvent.click(modal.getByRole("button", {name: "Remover"}));
  await waitFor(() => expect(retirar).toHaveBeenCalledExactlyOnceWith(pessoa.id, "Geral"));
});

it("mostra os mesmos grupos com outros membros na página e no seletor", async () => {
  const titular = { ...pessoa, id: "p2", nome: "Titular", email: "titular@exemplo.test" };
  const outroDono = { ...pessoa, id: "p3", nome: "Outro dono", email: "dono@exemplo.test" };
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "sessao", pessoa: titular });
  vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [pessoa, titular, outroDono] });
  const dono = { email: titular.email.toUpperCase(), role: "Dono", addedAt: "" };
  const outroMembro = { email: pessoa.email, role: "Membro", addedAt: "" };
  await simularGrupos({
    groups: ["Vazio", "Pessoal", "Operações", "Estúdio", "Só outro dono"],
    subdivisions: { Vazio: ["Principal"], "Operações": ["Norte", "Sul"] },
    members: {
      Pessoal: [dono],
      "Operações": [dono, { ...outroMembro, raiz: false, subgrupos: ["Sul"] }],
      "Estúdio": [{ ...dono, email: outroDono.email }, outroMembro],
      "Só outro dono": [{ ...dono, email: outroDono.email }],
    },
  });
  const barra = document.body.appendChild(document.createElement("header"));
  const pagina = render(<PaginaDePessoas barra={barra} />);
  const topo = within(barra);
  expect(topo.getByRole("button", { name: "Todos os grupos" })).toBeVisible();
  expect(within(pagina.container).queryByRole("button", { name: "Todos os grupos" })).toBeNull();
  expect(await screen.findByRole("heading", { name: "Operações" })).toBeVisible();
  const titulos = () => screen.getAllByRole("heading", { level: 3 }).map(h => h.textContent);
  expect(titulos()).toEqual(["Operações", "Estúdio"]);
  expect(screen.queryByText(titular.nome)).toBeNull();
  expect(screen.queryByText(outroDono.nome)).toBeNull();
  const cartao = (nome: string) => screen.getByRole("heading", { name: nome }).closest(".ui-lista");
  expect(cartao("Operações")).toBeInTheDocument();
  expect(cartao("Estúdio")).toBeInTheDocument();
  expect(cartao("Operações")).not.toBe(cartao("Estúdio"));

  fireEvent.click(topo.getByRole("button", { name: "Todos os grupos" }));
  const menu = topo.getByRole("region", { name: "Grupos" });
  expect(within(menu).getAllByRole("button").map(b => b.textContent)).toEqual(["Todos os grupos", "Operações", "Estúdio"]);
  fireEvent.click(within(menu).getByRole("button", { name: "Operações" }));
  expect(topo.queryByRole("region", { name: "Grupos" })).toBeNull();
  expect(titulos()).toEqual(["Operações"]);
  expect(screen.getByRole("heading", { name: "Membros 1" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "Sul" })).toBeVisible();
  expect(screen.getByText(pessoa.nome)).toBeVisible();

  fireEvent.click(topo.getByRole("button", { name: "Operações" }));
  fireEvent.click(within(topo.getByRole("region", { name: "Grupos" })).getByRole("button", { name: "Todos os grupos" }));
  expect(titulos()).toEqual(["Operações", "Estúdio"]);
  expect(screen.getByRole("heading", { name: "Operações" }).closest("details")).toHaveAttribute("open");
  pagina.unmount();
  barra.remove();
});

it("busca grupos e convidados em todos os grupos e só convidados no grupo escolhido", async () => {
  const joao = { ...pessoa, id: "p2", nome: "João Lima", email: "joao@exemplo.test" };
  const outra = { ...pessoa, id: "p3", nome: "Iara", email: "iara@exemplo.test" };
  const vinculo = { role: "Membro", addedAt: "" };
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "sessao", pessoa: { id: "dono", nome: "Dono", papel: "fundador" } });
  vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [pessoa, joao, outra] });
  await simularGrupos({ groups: ["Operações", "Estúdio"], subdivisions: { "Operações": ["Sul"] }, members: {
    "Operações": [{ ...vinculo, email: pessoa.email }, { ...vinculo, email: joao.email, raiz: false, subgrupos: ["Sul"] }],
    "Estúdio": [{ ...vinculo, email: outra.email }],
  } });
  const barra = document.body.appendChild(document.createElement("header"));
  const pagina = render(<PaginaDePessoas barra={barra} />);
  await screen.findByText(pessoa.nome);
  const buscar = (value: string) => fireEvent.change(screen.getByRole("searchbox"), { target: { value } });
  buscar("operacoes");
  expect(screen.getByText(pessoa.nome)).toBeVisible();
  expect(screen.getByText(joao.nome)).toBeVisible();
  expect(screen.queryByRole("heading", { name: "Estúdio" })).toBeNull();

  buscar("JOAO");
  expect(screen.getByText(joao.nome)).toBeVisible();
  expect(screen.queryByText(pessoa.nome)).toBeNull();
  buscar("MARINA@EXEMPLO");
  expect(screen.getByText(pessoa.nome)).toBeVisible();
  expect(screen.queryByRole("heading", { name: "Sul" })).toBeNull();

  fireEvent.click(within(barra).getByRole("button", { name: "Todos os grupos" }));
  fireEvent.click(within(barra).getByRole("button", { name: "Operações" }));
  expect(screen.getByRole("searchbox", { name: "Pesquisar membros" })).toBeVisible();
  buscar("Operações");
  expect(screen.getByText("Nenhum membro encontrado")).toBeVisible();
  buscar("joao@");
  expect(screen.getByText(joao.nome)).toBeVisible();
  buscar("marina");
  expect(screen.getByText(pessoa.nome)).toBeVisible();
  buscar(outra.email);
  expect(screen.getByText("Nenhum membro encontrado")).toBeVisible();

  buscar("");
  for (const destino of ["Operações", "Operações / Sul"]) {
    const botao = screen.getByRole("button", { name: "Adicionar membro em " + destino });
    expect(botao).toHaveClass("ui-icone");
    expect(botao.textContent).toBe("");
    fireEvent.click(botao);
    const modal = screen.getByRole("dialog", { name: "Adicionar membro" });
    expect(within(modal).getByText(destino)).toBeVisible();
    fireEvent.click(within(modal).getByRole("button", { name: "Cancelar" }));
  }
  pagina.unmount();
  barra.remove();
});
