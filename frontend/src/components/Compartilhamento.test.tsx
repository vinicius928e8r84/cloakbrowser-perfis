import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { compartilhamentoApi } from "../lib/compartilhamentoApi";
import { servidorApi } from "../lib/servidorApi";
import { versaoCombinadaApi } from "../lib/versaoCombinadaApi";
import { Compartilhamento } from "./Compartilhamento";

function abrir(config = { endereco: "", conta: "" }, ligado = false) {
  vi.spyOn(servidorApi, "ler").mockResolvedValue(config);
  const gravar = vi.spyOn(servidorApi, "gravar").mockImplementation(async (d) => ({
    ...config,
    ...d,
  }));
  const testar = vi.spyOn(servidorApi, "testarConexao");
  vi.spyOn(versaoCombinadaApi, "lerOpcao").mockResolvedValue({ ligado });
  vi.spyOn(versaoCombinadaApi, "conferir").mockResolvedValue({
    ligado: false,
    estado: "desligado",
    mensagem: "",
    local: { manager: "1.0.0", navegador: null },
    combinada: null,
    pecas: [],
    volta: false,
  });
  vi.spyOn(versaoCombinadaApi, "novidades").mockResolvedValue({
    navegador_novo: null,
    manager_novo: null,
    url_do_manager: null,
  });
  render(<Compartilhamento permiteTailscale />);
  fireEvent.click(screen.getByRole("button", { name: "Configurar" }));
  return { gravar, testar };
}

async function preencher(endereco: string, conta: string) {
  fireEvent.change(await screen.findByLabelText("Endereço do servidor"), {
    target: { value: endereco },
  });
  fireEvent.change(screen.getByLabelText("Conta de arquivos"), { target: { value: conta } });
}

afterEach(() => vi.restoreAllMocks());

describe("Compartilhamento", () => {
  it("mostra a visão Admin de demonstração sem chamar o servidor", () => {
    const ler = vi.spyOn(servidorApi, "ler");
    const gravar = vi.spyOn(servidorApi, "gravar");
    const testar = vi.spyOn(servidorApi, "testarConexao");
    const gravarOpcao = vi.spyOn(versaoCombinadaApi, "gravarOpcao");
    render(<Compartilhamento demonstracao />);
    fireEvent.click(screen.getByRole("switch", { name: "Usar o compartilhamento neste Mac" }));
    fireEvent.click(screen.getByRole("button", { name: "Configurar" }));
    fireEvent.click(screen.getByRole("button", { name: "Testar conexão" }));
    expect(screen.getByText("Conexão simulada com sucesso.")).toBeTruthy();
    expect(ler).not.toHaveBeenCalled();
    expect(gravar).not.toHaveBeenCalled();
    expect(testar).not.toHaveBeenCalled();
    expect(gravarOpcao).not.toHaveBeenCalled();
  });

  it("com a opção ligada, mostra a conferência do compartilhamento; desligada, não", async () => {
    const conferir = vi.spyOn(compartilhamentoApi, "conferir").mockResolvedValue({
      ligado: true,
      servidor: true,
      filevault: "ligado",
      macs: [],
      disco: null,
      senha_refeita: null,
    });
    abrir({ endereco: "servidor-de-teste", conta: "conta-de-teste" }, true);
    expect(await screen.findByRole("heading", { name: "Macs que entraram" })).toBeTruthy();
    expect(conferir).toHaveBeenCalledTimes(1);
  });

  it("com a opção desligada, não fala com o servidor para conferir nada", async () => {
    const conferir = vi.spyOn(compartilhamentoApi, "conferir");
    abrir();
    await screen.findByRole("button", { name: "Testar conexão" });
    expect(conferir).not.toHaveBeenCalled();
  });

  it("mostra o que este Mac já guardou", async () => {
    abrir({ endereco: "servidor-de-teste", conta: "conta-de-teste" });
    expect(await screen.findByDisplayValue("servidor-de-teste")).toBeTruthy();
    expect(screen.getByDisplayValue("conta-de-teste")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Compartilhamento" })).toBeTruthy();
  });

  it("sem endereço e conta, não deixa testar", async () => {
    abrir();
    const botao = await screen.findByRole("button", { name: "Testar conexão" });
    expect((botao as HTMLButtonElement).disabled).toBe(true);
  });

  it("guarda o que foi digitado e testa em seguida", async () => {
    const { gravar, testar } = abrir();
    testar.mockResolvedValue({ estado: "ok", mensagem: "Tudo certo: fala com o servidor." });
    await preencher(" servidor-de-teste ", "conta-de-teste");

    fireEvent.click(screen.getByRole("button", { name: "Testar conexão" }));

    expect(await screen.findByText("Tudo certo: fala com o servidor.")).toBeTruthy();
    expect(gravar).toHaveBeenCalledWith({
      endereco: "servidor-de-teste",
      conta: "conta-de-teste",
    });
    expect(testar).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["fora_da_rede", "Este Mac não está na rede privada. Entre nela primeiro."],
    ["servidor_sem_resposta", "O servidor não respondeu."],
  ] as const)("mostra a resposta %s em português", async (estado, mensagem) => {
    const { testar } = abrir({ endereco: "servidor-de-teste", conta: "conta-de-teste" });
    testar.mockResolvedValue({ estado, mensagem });
    await screen.findByDisplayValue("servidor-de-teste");

    fireEvent.click(screen.getByRole("button", { name: "Testar conexão" }));

    const aviso = await screen.findByRole("status");
    expect(aviso.textContent).toBe(mensagem);
    expect(aviso.getAttribute("data-estado")).toBe(estado);
  });

  it("se o endereço for recusado, mostra o motivo e não testa", async () => {
    const { gravar, testar } = abrir();
    gravar.mockRejectedValue(new Error("O endereço do servidor tem caracteres que não posso usar."));
    await preencher("a b", "conta-de-teste");

    fireEvent.click(screen.getByRole("button", { name: "Testar conexão" }));

    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toContain("caracteres que não posso usar"),
    );
    expect(testar).not.toHaveBeenCalled();
  });

  it("não confunde endereço e conta: o endereço fica visível, nada some ao testar", async () => {
    const { testar } = abrir({ endereco: "servidor-de-teste", conta: "conta-de-teste" });
    testar.mockResolvedValue({ estado: "ok", mensagem: "ok" });
    await screen.findByDisplayValue("servidor-de-teste");

    fireEvent.click(screen.getByRole("button", { name: "Testar conexão" }));
    await screen.findByRole("status");

    expect(screen.getByDisplayValue("servidor-de-teste")).toBeTruthy();
    expect(screen.getByDisplayValue("conta-de-teste")).toBeTruthy();
  });
});
