import { readGroups } from "../lib/localGroups";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PaginaDeMetas } from "./PaginaDeMetas";
import { PaginaDePessoas } from "./PaginaDePessoas";
import { PaginaDoPerfil } from "./PaginaDoPerfil";
import { crmApi, type MetaDoCrm, type PessoaDoCrm } from "../lib/crmApi";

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
    fireEvent.click(await screen.findByRole("button", { name: "Editar meta " + meta.titulo }));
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
    fireEvent.click(screen.getAllByRole("button", { name: /Nova meta/ })[0]!);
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
  it("lista as pessoas com papel e equipe", async () => {
    vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [pessoa] });
    render(<PaginaDePessoas />);
    expect(await screen.findByText("Marina Alves")).toBeInTheDocument();
    expect(screen.getByText("Administrador")).toBeInTheDocument();
    expect(screen.getByText("Operações")).toBeInTheDocument();
  });

  it("filtra pela busca e mostra o vazio", async () => {
    vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [pessoa] });
    render(<PaginaDePessoas />);
    await screen.findByText("Marina Alves");
    fireEvent.change(screen.getByLabelText("Pesquisar pessoas"), { target: { value: "ninguém" } });
    expect(screen.getByText("Nenhuma pessoa encontrada")).toBeInTheDocument();
    expect(screen.queryByText("Marina Alves")).toBeNull();
  });

  it("cadastra uma pessoa pelo formulário", async () => {
    const listar = vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [] });
    const criar = vi.spyOn(crmApi, "criarPessoa").mockResolvedValue({ ...pessoa, id: "p2", nome: "Pedro Lima", email: "pedro@exemplo.test", papel: "operador" });
    render(<PaginaDePessoas />);
    fireEvent.click(await screen.findByRole("button", { name: /Cadastrar pessoa/ }));
    const form = within(screen.getByRole("dialog", { name: "Cadastrar pessoa" }));
    fireEvent.change(form.getByLabelText("Nome"), { target: { value: "Pedro Lima" } });
    fireEvent.change(form.getByLabelText("E-mail"), { target: { value: "pedro@exemplo.test" } });
    fireEvent.click(form.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(criar).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
      nome: "Pedro Lima", email: "pedro@exemplo.test", papel: "operador",
    })));
    await waitFor(() => expect(listar).toHaveBeenCalledTimes(2));
  });
});

describe("página do perfil", () => {
  it("exige nome antes de criar", async () => {
    const destino = vi.fn();
    const criar = vi.fn().mockResolvedValue(true);
    render(<PaginaDoPerfil profile={null} aba="Perfil" systemStatus={null}
      local={{ ...readGroups(), groups: ["Geral"] }} destino={{ grupo: "Geral", subdivisao: null }} erro={null} salvando={false}
      onCriar={criar} onSalvar={vi.fn()} onFechar={vi.fn()} onDestino={destino} />);
    fireEvent.click(screen.getByRole("button", { name: /Criar perfil/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Dê um nome ao perfil.");
    expect(criar).not.toHaveBeenCalled();
  });

  it("cria o perfil com nome, grupo e conexão", async () => {
    const destino = vi.fn();
    const criar = vi.fn().mockResolvedValue(true);
    render(<PaginaDoPerfil profile={null} aba="Perfil" systemStatus={null}
      local={{ ...readGroups(), groups: ["Geral", "Operações"] }} destino={{ grupo: "Geral", subdivisao: null }} erro={null} salvando={false}
      onCriar={criar} onSalvar={vi.fn()} onFechar={vi.fn()} onDestino={destino} />);
    fireEvent.change(screen.getByLabelText("Nome do perfil"), { target: { value: "Aurora Studio" } });
    fireEvent.change(screen.getByLabelText("Grupo"), { target: { value: "Operações" } });
    fireEvent.change(screen.getByLabelText("Proxy"), { target: { value: "192.0.2.21:8000" } });
    await waitFor(() => expect(screen.getByRole("button", { name: "Criar perfil" })).toBeEnabled(), { timeout: 2500 });
    fireEvent.click(screen.getByRole("button", { name: /Criar perfil/ }));
    await waitFor(() => expect(criar).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ name: "Aurora Studio", proxy: "192.0.2.21:8000" }),
      expect.any(Function), false,
    ));
    expect(destino).toHaveBeenCalledWith({ grupo: "Operações", subdivisao: null });
  });
});
