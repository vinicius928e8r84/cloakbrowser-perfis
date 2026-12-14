import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { crmApi } from "../lib/crmApi";
import { DadosDaConta } from "./DadosDaConta";
import { ConvitesDeUsuarios } from "./ConvitesDeUsuarios";

afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

function abrirConta() {
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "sessao", pessoa: {
    id: "conta-1", nome: "Pessoa de teste", email: "pessoa@example.com", papel: "admin", virtual: false,
  } });
  const trocar = vi.spyOn(crmApi, "redefinirSenha").mockResolvedValue({});
  const salvar = vi.spyOn(crmApi, "atualizarPessoa").mockResolvedValue({} as never);
  render(<DadosDaConta />);
  return { trocar, salvar };
}

describe("Dados da conta", () => {
  it("mostra os dados reais da sessão e recusa senhas diferentes", async () => {
    const { trocar, salvar } = abrirConta();
    expect(await screen.findByDisplayValue("Pessoa de teste")).toBeVisible();
    expect(screen.getByDisplayValue("pessoa@example.com")).toBeVisible();
    expect(screen.queryByLabelText("Nova senha")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Redefinir senha" }));
    fireEvent.change(screen.getByLabelText("Nova senha"), { target: { value: "senha-nova-ficticia" } });
    fireEvent.change(screen.getByLabelText("Repetir senha"), { target: { value: "senha-diferente-ficticia" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar senha" }));
    expect(screen.getByRole("alert")).toHaveTextContent("As senhas não coincidem.");
    expect(trocar).not.toHaveBeenCalled();
    expect(salvar).not.toHaveBeenCalled();
  });

  it("altera a senha pela API e limpa os campos depois de salvar", async () => {
    const { trocar, salvar } = abrirConta();
    await screen.findByDisplayValue("Pessoa de teste");
    fireEvent.change(screen.getByLabelText("Nome do usuário"), { target: { value: "Nome atualizado" } });
    expect(screen.queryByLabelText("Nova senha")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Redefinir senha" }));
    for (const rotulo of ["Nova senha", "Repetir senha"]) {
      fireEvent.change(screen.getByLabelText(rotulo), { target: { value: "senha-nova-ficticia" } });
    }
    fireEvent.click(screen.getByRole("button", { name: "Salvar senha" }));
    await screen.findByText("Senha salva.");
    expect(trocar).toHaveBeenCalledWith("senha-nova-ficticia");
    expect(salvar).not.toHaveBeenCalled();
    expect(screen.queryByLabelText("Nova senha")).toBeNull();
    expect(screen.queryByLabelText("Repetir senha")).toBeNull();
  });

  it("oferece cadastro de administrador quando ainda não há contas", async () => {
    vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "aberto", pessoa: {
      nome: "Acesso local", papel: "admin", virtual: true,
    } });
    vi.spyOn(crmApi, "listarPessoas").mockResolvedValue({ itens: [] });
    render(<DadosDaConta />);
    await waitFor(() => expect(screen.getByRole("button", { name: "Criar minha conta" })).toBeEnabled());
    expect(screen.getByLabelText("E-mail do usuário")).not.toHaveAttribute("readonly");
    expect(screen.queryByLabelText("Senha atual")).toBeNull();
  });
});

function expandir(categoria: string) {
  fireEvent.click(screen.getByRole("button", { name: new RegExp("^" + categoria + " ") }));
}

function registrarPermissoes(recurso = "Perfis", categoria?: string) {
  fireEvent.change(screen.getByLabelText("Nome do convidado"), { target: { value: "Pessoa de teste" } });
  fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "Selecionar tudo" }));
  if (categoria) expandir(categoria);
  fireEvent.click(screen.getByRole("checkbox", { name: recurso }));
  fireEvent.click(screen.getByRole("button", { name: "Registrar permissões" }));
}

describe("Convites pendentes", () => {
  it("separa Geral de Equipes e conserva a seleção ao reabrir", () => {
    render(<ConvitesDeUsuarios />);
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
    const geral = screen.getByRole("group", { name: "Geral" });
    const equipes = screen.getByRole("group", { name: "Equipes" });
    for (const nome of ["Perfis", "Grupos", "Tags"]) expect(geral).toContainElement(screen.getByRole("group", { name: nome }));
    for (const nome of ["Tarefas", "Metas", "Pessoas"]) expect(equipes).toContainElement(screen.getByRole("checkbox", { name: nome }));
    const todos = screen.getByRole("checkbox", { name: "Selecionar tudo" });
    expect(todos).toBeChecked();
    for (const nome of ["Perfis", "Tarefas", "Metas", "Pessoas"]) {
      expect(screen.getByRole("checkbox", { name: nome })).toBeChecked();
    }
    expect(screen.queryByRole("checkbox", { name: "Abrir perfil" })).toBeNull();
    expandir("Perfis");
    for (const nome of ["Abrir perfil", "Criar perfil", "Editar perfil", "Excluir perfil", "Usuário", "Criar loja", "Contestação", "Arquivos"]) {
      expect(screen.getByRole("checkbox", { name: nome })).toBeChecked();
    }
    fireEvent.click(screen.getByRole("checkbox", { name: "Excluir perfil" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Metas" }));
    expect(todos).not.toBeChecked();
    expect(todos).not.toBePartiallyChecked();
    fireEvent.click(screen.getByRole("button", { name: "Registrar permissões" }));
    fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
    expect(screen.getByRole("checkbox", { name: "Perfis" })).not.toBeChecked();
    expect(screen.getByRole("button", { name: "Perfis 8 de 9" })).toHaveAttribute("aria-expanded", "false");
    expandir("Perfis");
    expect(screen.getByRole("checkbox", { name: "Excluir perfil" })).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Metas" })).not.toBeChecked();
    fireEvent.click(screen.getByRole("checkbox", { name: "Selecionar tudo" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Selecionar tudo" }));
    expect(screen.getByRole("button", { name: "Registrar permissões" })).toBeDisabled();
  });

  it.each(["Criar grupo", "Editar grupo", "Excluir grupo", "Criar tag", "Editar tag", "Excluir tag"])(
    "registra %s individualmente", nome => {
      render(<ConvitesDeUsuarios />);
      fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
      const categoria = nome.endsWith("grupo") ? "Grupos" : "Tags";
      registrarPermissoes(nome, categoria);
      fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
      expandir(categoria);
      expect(screen.getByRole("checkbox", { name: nome })).toBeChecked();
      expect(screen.getAllByRole("checkbox", { checked: true })).toHaveLength(1);
      expect(screen.getByRole("checkbox", { name: categoria })).not.toBeChecked();
      expect(screen.getByRole("checkbox", { name: "Perfis" })).not.toBeChecked();
    }
  );

  it.each(["Adicionar pessoas à equipe", "Editar pessoas da equipe", "Excluir pessoas da equipe"])(
    "conserva a permissão individual %s", nome => {
      render(<ConvitesDeUsuarios />);
      fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
      registrarPermissoes(nome, "Pessoas");
      fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
      expect(screen.getByRole("button", { name: "Pessoas 1 de 3" })).toHaveAttribute("aria-expanded", "false");
      expandir("Pessoas");
      expect(screen.getByRole("checkbox", { name: nome })).toBeChecked();
      expect(screen.getAllByRole("checkbox", { checked: true })).toHaveLength(1);
    }
  );

  it("registra Puxar proxy como única permissão do convite", () => {
    render(<ConvitesDeUsuarios />);
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
    registrarPermissoes("Puxar proxy", "Perfis");
    fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
    expandir("Perfis");
    const perfis = screen.getByRole("group", { name: "Perfis" });
    const push = screen.getByRole("checkbox", { name: "Puxar proxy" });
    expect(perfis).toContainElement(push);
    expect(push).toBeChecked();
    fireEvent.click(screen.getByRole("button", { name: "Registrar permissões" }));
    fireEvent.click(screen.getByRole("button", { name: "Convidar" }));
    const [convite] = JSON.parse(localStorage.getItem("clocap.convites.pendentes.v1")!);
    expect(convite.permissoes.acessos).toEqual(["geral.perfis.push-proxy"]);
  });

  it("exige registro explícito e bloqueia submissão sem permissões", () => {
    render(<ConvitesDeUsuarios />);
    expect(screen.getByRole("button", { name: "Permissões" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
    const convidar = screen.getByRole("button", { name: "Convidar" });
    expect(convidar).toBeDisabled();
    fireEvent.submit(convidar.closest("form")!);
    expect(screen.getByRole("alert")).toHaveTextContent("Registre as permissões");
    expect(localStorage.getItem("clocap.convites.pendentes.v1")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Selecionar tudo" }));
    expect(screen.getByRole("button", { name: "Registrar permissões" })).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: "Tarefas" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(convidar).toBeDisabled();
    registrarPermissoes("Tarefas");
    expect(convidar).toBeEnabled();
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "outra@example.com" } });
    expect(convidar).toBeDisabled();
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
    expect(convidar).toBeDisabled();
  });

  it("salva as permissões do destinatário e limpa o registro para o próximo convite", () => {
    render(<ConvitesDeUsuarios />);
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
    registrarPermissoes("Tarefas");
    fireEvent.click(screen.getByRole("button", { name: "Convidar" }));
    const dados = JSON.parse(localStorage.getItem("clocap.convites.pendentes.v1")!);
    expect(dados[0].permissoes).toEqual({ email: "pessoa@example.com", acessos: ["geral.tarefas"], registradoEm: expect.any(String) });
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "nova@example.com" } });
    expect(screen.getByRole("button", { name: "Convidar" })).toBeDisabled();
  });
  it("edita as permissões de um convidado conservando o código", () => {
    render(<ConvitesDeUsuarios />);
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
    registrarPermissoes("Tarefas");
    fireEvent.click(screen.getByRole("button", { name: "Convidar" }));
    const codigo = JSON.parse(localStorage.getItem("clocap.convites.pendentes.v1")!)[0].codigo;
    fireEvent.click(screen.getByRole("button", { name: "Opções de pessoa@example.com" }));
    fireEvent.click(screen.getByRole("button", { name: "Editar permissões" }));
    expect(screen.getByLabelText("Tarefas")).toBeChecked();
    fireEvent.click(screen.getByLabelText("Tarefas"));
    fireEvent.click(screen.getByLabelText("Metas"));
    fireEvent.click(screen.getByRole("button", { name: "Salvar permissões" }));
    const [salvo] = JSON.parse(localStorage.getItem("clocap.convites.pendentes.v1")!);
    expect(salvo.codigo).toBe(codigo);
    expect(salvo.permissoes.acessos).toEqual(["geral.metas"]);
  });

  it("guarda o convite sem enviar e impede e-mails duplicados ao reabrir", () => {
    const view = render(<ConvitesDeUsuarios />);
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "Pessoa@example.com" } });
    registrarPermissoes();
    fireEvent.click(screen.getByRole("button", { name: "Convidar" }));
    expect(screen.getByRole("status")).toHaveTextContent("Convite criado.");
    const codigo = JSON.parse(localStorage.getItem("clocap.convites.pendentes.v1")!)[0].codigo;
    expect(codigo).toMatch(/[A-Z]/);
    expect(codigo).toMatch(/[0-9]/);
    view.unmount();
    render(<ConvitesDeUsuarios />);
    expect(screen.getByText("pessoa@example.com")).toBeVisible();
    expect(screen.queryByText(codigo)).toBeNull();
    expect(screen.getByText("Pendente")).toBeVisible();
    expect(screen.queryByRole("button", { name: /Copiar código/ })).toBeNull();
    expect(screen.getByText("Convidados")).toBeVisible();
    fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "pessoa@example.com" } });
    registrarPermissoes();
    fireEvent.click(screen.getByRole("button", { name: "Convidar" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Este e-mail já está em Convidados");
  });
});

it.each(["admin", "fundador"])("inicia convites de %s com Admin e mostra apenas os tipos permitidos", async ator => {
  vi.spyOn(crmApi, "sessao").mockResolvedValue({ modo: "sessao", pessoa: { nome: "Teste", papel: ator } });
  render(<ConvitesDeUsuarios />);
  await waitFor(() => expect(crmApi.sessao).toHaveBeenCalled());
  fireEvent.change(screen.getByLabelText("E-mail do convidado"), { target: { value: "teste@example.com" } });
  fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
  fireEvent.click(await screen.findByText(ator === "fundador" ? "Tipo de conta · Admin" : "Tipo de conta · Usuário"));
  expect(screen.getByRole("radio", { name: ator === "fundador" ? "Admin" : "Usuário" })).toBeChecked();
  if (ator === "fundador") {
    fireEvent.click(screen.getByRole("radio", { name: "Fundador" }));
    fireEvent.click(screen.getByRole("button", { name: "Registrar permissões" }));
    fireEvent.click(screen.getByRole("button", { name: "Permissões" }));
    expect(screen.getByText("Tipo de conta · Fundador")).toBeVisible();
  } else {
    expect(screen.queryByRole("radio", { name: "Fundador" })).toBeNull();
  }
});
