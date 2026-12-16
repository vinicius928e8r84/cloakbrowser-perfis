import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import { entradaApi, EVENTO_DA_ENTRADA, type ResumoDaEntrada, type SituacaoDaEntrada } from "../lib/entradaApi";
import { servidorApi } from "../lib/servidorApi";
import { versaoCombinadaApi, type ConferenciaDeVersao } from "../lib/versaoCombinadaApi";
import { Compartilhamento } from "./Compartilhamento";
import { EntradaNoCompartilhamento } from "./EntradaNoCompartilhamento";

const desligada: SituacaoDaEntrada = {
  ligado: false,
  estado: null,
  abrir_sozinho: false,
  faixa: false,
  nome_do_mac: "Mac de casa",
  filevault: null,
  senha_neste_mac: false,
  papel: null,
};
const primeiraVez: SituacaoDaEntrada = {
  ...desligada,
  ligado: true,
  abrir_sozinho: true,
  filevault: "desligado",
};
const adiada: SituacaoDaEntrada = { ...primeiraVez, estado: "adiada", abrir_sozinho: false, faixa: true };
const concluida: SituacaoDaEntrada = { ...adiada, estado: "concluida", faixa: false, senha_neste_mac: true, papel: "primeiro" };

const versaoIgual: ConferenciaDeVersao = {
  ligado: true,
  estado: "igual",
  mensagem: "Este Mac está na versão combinada.",
  local: { manager: "1.0.0", navegador: "145.0.7718.0" },
  combinada: { manager: "1.0.0", navegador: "145.0.7718.0", por: "Mac de casa", quando: "2026-12-01T10:00:00+00:00" },
  pecas: [],
  volta: false,
};

const resumo: ResumoDaEntrada = {
  nome_do_mac: "Mac do escritório",
  servidor: { endereco: "servidor-de-teste", conta: "arquivos", conectado: true },
  versao: versaoIgual,
  perfis_neste_mac: 3,
  perfis_subindo: 3,
  perfis_do_outro_mac: 0,
};

function preparar(situacao: SituacaoDaEntrada) {
  const ler = vi.spyOn(entradaApi, "ler").mockResolvedValue(situacao);
  const adiar = vi.spyOn(entradaApi, "adiar").mockResolvedValue(adiada);
  const concluir = vi.spyOn(entradaApi, "concluir").mockImplementation(async () => {
    ler.mockResolvedValue(concluida);
    return concluida;
  });
  vi.spyOn(entradaApi, "gravarNome").mockImplementation(async (nome) => ({ nome_do_mac: nome }));
  vi.spyOn(entradaApi, "resumo").mockResolvedValue(resumo);
  vi.spyOn(api, "getDataFolder").mockResolvedValue({
    path: "/Users/<usuario>/Library/Application Support/CloakBrowser Manager",
    standard_path: "/Users/<usuario>/Library/Application Support/CloakBrowser Manager",
    blocked: false,
    reason: null,
    message: null,
    pinned_by_env: false,
    next_path: null,
    moving: false,
  });
  vi.spyOn(servidorApi, "ler").mockResolvedValue({ endereco: "servidor-de-teste", conta: "arquivos" });
  vi.spyOn(servidorApi, "gravar").mockResolvedValue({ endereco: "servidor-de-teste", conta: "arquivos" });
  vi.spyOn(servidorApi, "testarConexao").mockResolvedValue({ estado: "ok", mensagem: "Tudo certo com o servidor." });
  vi.spyOn(versaoCombinadaApi, "conferir").mockResolvedValue(versaoIgual);
  vi.spyOn(versaoCombinadaApi, "novidades").mockResolvedValue({ navegador_novo: null, manager_novo: null, url_do_manager: null });
  render(<EntradaNoCompartilhamento />);
  return { ler, adiar, concluir };
}

async function continuar() {
  const botao = await screen.findByRole("button", { name: "Continuar" });
  await waitFor(() => expect((botao as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(botao);
}

afterEach(() => vi.restoreAllMocks());

describe("Entrada no compartilhamento", () => {
  it("com a opção desligada não mostra assistente nem faixa", async () => {
    const { ler } = preparar(desligada);
    await waitFor(() => expect(ler).toHaveBeenCalled());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByText(/ainda não entrou no compartilhamento/)).toBeNull();
  });

  it("na primeira vez abre sozinho no passo do nome", async () => {
    preparar(primeiraVez);
    expect(await screen.findByRole("dialog", { name: "Entrada no compartilhamento" })).toBeTruthy();
    expect(screen.getByText("Etapa 1 de 7")).toBeTruthy();
    expect(screen.getByText("Nome do Mac")).toBeTruthy();
    expect((screen.getByLabelText("Nome deste Mac") as HTMLInputElement).value).toBe("Mac de casa");
  });

  it('"Agora não" fecha o assistente e deixa a faixa com "Continuar a entrada"', async () => {
    const { adiar } = preparar(primeiraVez);
    fireEvent.click(await screen.findByRole("button", { name: "Agora não" }));

    await waitFor(() => expect(adiar).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("Este Mac ainda não entrou no compartilhamento.")).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByText(/não abrem nem aquecem/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Continuar a entrada" }));
    expect(await screen.findByRole("dialog", { name: "Entrada no compartilhamento" })).toBeTruthy();
  });

  it("a faixa já aparece quando a entrada foi adiada em outra sessão", async () => {
    preparar(adiada);
    expect(await screen.findByRole("button", { name: "Continuar a entrada" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("ligar a opção com o Manager aberto chama o assistente", async () => {
    const ler = vi.spyOn(entradaApi, "ler").mockResolvedValueOnce(desligada).mockResolvedValue(primeiraVez);
    vi.spyOn(api, "getDataFolder").mockResolvedValue(null as never);
    render(<EntradaNoCompartilhamento />);
    await waitFor(() => expect(ler).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("dialog")).toBeNull();

    act(() => {
      window.dispatchEvent(new Event(EVENTO_DA_ENTRADA));
    });

    expect(await screen.findByRole("dialog", { name: "Entrada no compartilhamento" })).toBeTruthy();
  });

  it("o passo da pasta avisa do FileVault desligado sem bloquear", async () => {
    preparar(primeiraVez);
    await continuar();
    expect(await screen.findByText(/O FileVault deste Mac está desligado/)).toBeTruthy();
    expect(screen.getByText(/criptografia do backup/)).toBeTruthy();
    await continuar();
    expect(await screen.findByLabelText("Endereço do servidor")).toBeTruthy();
  });

  it("pasta em lugar proibido para o assistente até mover", async () => {
    preparar(primeiraVez);
    vi.spyOn(api, "getDataFolder").mockResolvedValue({
      path: "/Users/<usuario>/Library/Mobile Documents/dados",
      standard_path: "/Users/<usuario>/Library/Application Support/CloakBrowser Manager",
      blocked: true,
      reason: "icloud",
      message: "A pasta de dados está no iCloud Drive.",
      pinned_by_env: false,
      next_path: null,
      moving: false,
    });
    await continuar();

    expect(await screen.findByText("A pasta de dados está no iCloud Drive.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Mover a pasta de dados" })).toBeTruthy();
    expect((screen.getByRole("button", { name: "Continuar" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("do começo ao Pronto: o outro Mac lê a senha sozinho e a tela mostra o resumo", async () => {
    const { concluir } = preparar(primeiraVez);
    const juntar = vi.spyOn(entradaApi, "juntarSenha").mockResolvedValue({ papel: "outro" });

    fireEvent.change(await screen.findByLabelText("Nome deste Mac"), { target: { value: "Mac do escritório" } });
    await continuar();
    expect(entradaApi.gravarNome).toHaveBeenCalledWith("Mac do escritório");
    await continuar();

    expect((screen.getByRole("button", { name: "Continuar" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(await screen.findByRole("button", { name: "Testar conexão" }));
    expect(await screen.findByText("Tudo certo com o servidor.")).toBeTruthy();
    await continuar();

    expect(await screen.findByText("Este Mac está na versão combinada.")).toBeTruthy();
    await continuar();

    fireEvent.click(await screen.findByRole("button", { name: "Conferir o servidor" }));
    await waitFor(() => expect(juntar).toHaveBeenCalled());
    expect(await screen.findByText(/Este é o outro Mac/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Imprimir a folha" })).toBeNull();
    await continuar();

    expect(await screen.findByText(/Este Mac tem/)).toBeTruthy();
    expect(screen.getByText("3")).toBeTruthy();
    await continuar();

    expect(await screen.findByText("Pronto: este Mac entrou no compartilhamento.")).toBeTruthy();
    expect(screen.getByText("Mac do escritório")).toBeTruthy();
    expect(screen.getByText("conectado")).toBeTruthy();
    expect(screen.getByText("Este Mac está na versão combinada.")).toBeTruthy();
    expect(screen.getByText("3 perfis sobem por trás depois que você entrar")).toBeTruthy();
    expect(screen.getByText("ainda não aparecem aqui")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Ir para os perfis" }));
    await waitFor(() => expect(concluir).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("o primeiro Mac pode imprimir a folha ou pular", async () => {
    preparar(primeiraVez);
    vi.spyOn(entradaApi, "juntarSenha").mockResolvedValue({ papel: "primeiro" });
    const folha = vi
      .spyOn(entradaApi, "folha")
      .mockResolvedValue({ senha_do_restic: "senha-de-teste", endereco: "servidor-de-teste", conta: "arquivos" });
    const imprimir = vi.spyOn(window, "print").mockImplementation(() => {});
    await continuar();
    await continuar();
    fireEvent.click(await screen.findByRole("button", { name: "Testar conexão" }));
    await screen.findByText("Tudo certo com o servidor.");
    await continuar();
    await screen.findByText("Este Mac está na versão combinada.");
    await continuar();
    fireEvent.click(await screen.findByRole("button", { name: "Conferir o servidor" }));

    expect(await screen.findByText(/Este é o primeiro Mac/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Imprimir a folha" }));

    await waitFor(() => expect(folha).toHaveBeenCalled());
    expect(await screen.findByText("Folha de recuperação do CloakBrowser Manager")).toBeTruthy();
    expect(screen.getByText("senha-de-teste")).toBeTruthy();
    await waitFor(() => expect(imprimir).toHaveBeenCalled());
    expect(screen.queryByText(/rede privada/i)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Pular" }));
    expect(await screen.findByText(/Este Mac tem/)).toBeTruthy();
  });

  it("o passo das versões para quando o Mac difere da combinada", async () => {
    preparar(primeiraVez);
    vi.spyOn(versaoCombinadaApi, "conferir").mockResolvedValue({
      ...versaoIgual,
      estado: "difere",
      mensagem: "O navegador deste Mac é o 146.0.7800.1, e o combinado é o 145.0.7718.0.",
      pecas: [
        {
          peca: "navegador",
          local: "146.0.7800.1",
          combinada: "145.0.7718.0",
          acao: "baixar_navegador",
          url: null,
          mensagem: "O navegador deste Mac é o 146.0.7800.1, e o combinado é o 145.0.7718.0.",
        },
      ],
    });
    await continuar();
    await continuar();
    fireEvent.click(await screen.findByRole("button", { name: "Testar conexão" }));
    await screen.findByText("Tudo certo com o servidor.");
    await continuar();

    expect(await screen.findByRole("button", { name: "Baixar a versão combinada" })).toBeTruthy();
    expect(screen.getByText("Este Mac não está na versão combinada. Iguale a versão antes de continuar.")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Continuar" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("servidor fora no passo das versões: diz o que fazer e confere de novo quando ele volta", async () => {
    preparar(primeiraVez);
    const conferir = vi.spyOn(versaoCombinadaApi, "conferir").mockResolvedValue({
      ...versaoIgual,
      estado: "sem_servidor",
      combinada: null,
      mensagem: "Não consegui falar com o servidor.",
    });
    await continuar();
    await continuar();
    fireEvent.click(await screen.findByRole("button", { name: "Testar conexão" }));
    await screen.findByText("Tudo certo com o servidor.");
    await continuar();

    expect(await screen.findByText(/O servidor não respondeu/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Continuar" }) as HTMLButtonElement).disabled).toBe(true);

    conferir.mockResolvedValue(versaoIgual);
    fireEvent.click(screen.getByRole("button", { name: "Conferir de novo" }));
    expect(await screen.findByText("Este Mac está na versão combinada.")).toBeTruthy();
    expect(screen.queryByText(/O servidor não respondeu/)).toBeNull();
    await continuar();
    expect(await screen.findByRole("button", { name: "Conferir o servidor" })).toBeTruthy();
  });

  it("marcar a opção em Configurações avisa o assistente; ela segue desligada até alguém marcar", async () => {
    vi.spyOn(servidorApi, "ler").mockResolvedValue({ endereco: "", conta: "" });
    vi.spyOn(versaoCombinadaApi, "lerOpcao").mockResolvedValue({ ligado: false });
    const gravar = vi.spyOn(versaoCombinadaApi, "gravarOpcao").mockResolvedValue({ ligado: true });
    vi.spyOn(versaoCombinadaApi, "conferir").mockResolvedValue({ ...versaoIgual, ligado: false, estado: "desligado" });
    vi.spyOn(versaoCombinadaApi, "novidades").mockResolvedValue({ navegador_novo: null, manager_novo: null, url_do_manager: null });
    const avisou = vi.fn();
    window.addEventListener(EVENTO_DA_ENTRADA, avisou);
    render(<Compartilhamento permiteTailscale />);

    const caixa = (await screen.findByLabelText("Usar o compartilhamento neste Mac")) as HTMLInputElement;
    expect(caixa.checked).toBe(false);
    expect(avisou).not.toHaveBeenCalled();
    fireEvent.click(caixa);

    await waitFor(() => expect(avisou).toHaveBeenCalledTimes(1));
    expect(gravar).toHaveBeenCalledWith(true);
    window.removeEventListener(EVENTO_DA_ENTRADA, avisou);
  });
});
