import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { request } from "../src/lib/api";
import { Compartilhamento } from "./Compartilhamento";

vi.mock("../src/lib/api", () => ({ request: vi.fn() }));

const servidor = {
  endereco: "servidor.interno",
  conectado: true,
  versao: "1.8.2",
  anterior: "1.8.1",
  maquinas: ["Escritório", "Suporte"],
  gb: 186,
  capacidade: 500,
  latencia: 42,
  disponibilidade: "99,98%",
  backups: ["Hoje às 03:00"],
};
const conta = { conta: "teste", papel: "admin", usado: 2.4, limite: 10, versoes: 12 };
const agora = Date.now();
const itens = [1, -1].map((n) => ({
  id: String(n),
  atual: n === 1,
  criado_em: new Date(agora).toISOString(),
  expira_em: new Date(agora + n * 3600000).toISOString(),
}));

function preparar(papel: string) {
  vi.mocked(request).mockImplementation(async (path) => {
    if (path === "/api/previa/conta") return { ...conta, papel };
    if (path === "/api/previa/servidor") return servidor;
    if (path === "/api/sessao/aparelhos") return { itens };
    throw new Error("Rota inesperada");
  });
  render(<Compartilhamento permiteTailscale />);
}

describe("Prévia de Compartilhamento", () => {
  afterEach(() => {
    cleanup();
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  it("filtra sessões vencidas e nunca pede dados administrativos para Pro", async () => {
    preparar("admin");
    const abrir = await screen.findByRole("button", { name: "Ver sessões" });
    await act(async () => { fireEvent.click(abrir); });
    expect(screen.getByText("Este navegador")).toBeTruthy();
    expect(screen.queryByText(/Outra sessão/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Fechar" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByText("Servidor privado")).toBeNull();
    expect(vi.mocked(request).mock.calls.some(([p]) => p === "/api/previa/servidor")).toBe(false);
  });

  it("separa as preferências da conta e simula atualizações localmente", async () => {
    preparar("admin");
    fireEvent.click(await screen.findByRole("switch", { name: "Sincronização automática" }));
    expect(screen.getByText("Sincronização pausada")).toBeTruthy();
    const atualizacao = screen.getByRole("switch", { name: "Atualização automática" }) as HTMLInputElement;
    expect(atualizacao.checked).toBe(true);
    fireEvent.click(atualizacao);
    expect(atualizacao.checked).toBe(false);
    fireEvent.click(screen.getByText("Conferir agora"));
    await waitFor(() => expect(screen.getByText(/Verificado às/)).toBeTruthy(), { timeout: 2500 });
    expect(vi.mocked(request).mock.calls.map(([p]) => p)).toEqual(["/api/previa/conta", "/api/sessao/aparelhos"]);
  });

  it("restringe os controles ao fundador e descarta a edição cancelada", async () => {
    preparar("fundador");
    expect(await screen.findByText("Tailscale conectado")).toBeTruthy();
    for (const texto of [
      "Servidor privado",
      "Versão combinada",
      "Computadores autorizados",
      "Folha de recuperação",
      "Armazenamento do servidor",
      "Monitoramento da API",
      "Backups gerais",
      "Atualização automática",
    ]) {
      expect(screen.getByText(texto)).toBeTruthy();
    }
    fireEvent.click(screen.getByText("Configurar"));
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "outro.interno" } });
    fireEvent.click(screen.getByText("Cancelar"));
    expect(screen.getByText("servidor.interno")).toBeTruthy();
    fireEvent.click(screen.getByText("Configurar"));
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "outro.interno" } });
    fireEvent.click(screen.getByText("Salvar na prévia"));
    expect(screen.getByText("outro.interno")).toBeTruthy();
  });

  it("não mostra controles com uma conta sem permissão", async () => {
    preparar("leitor");
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByRole("switch")).toBeNull();
    expect(vi.mocked(request)).toHaveBeenCalledTimes(1);
  });

  it("recupera a lista de sessões sem sair da janela ao falhar a primeira leitura", async () => {
    let leituras = 0;
    vi.mocked(request).mockImplementation(async (path) => {
      if (path === "/api/previa/conta") return conta;
      if (path !== "/api/sessao/aparelhos") throw new Error("Rota inesperada");
      if (++leituras <= 2) throw new Error("Indisponível");
      return { itens };
    });
    render(<Compartilhamento permiteTailscale />);
    fireEvent.click(await screen.findByRole("button", { name: "Ver sessões" }));
    const janela = screen.getByRole("dialog", { name: "Dispositivos" });
    await waitFor(() => expect(leituras).toBe(2));
    expect(screen.getByRole("alert").textContent).toContain("consultar as sessões");
    fireEvent.click(screen.getByRole("button", { name: "Tentar de novo" }));
    expect(await screen.findByText("Este navegador")).toBeTruthy();
    expect(screen.getByRole("dialog")).toBe(janela);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("button", { name: "Tentar de novo" })).toBeNull();
  });

  it("remove a administração e sua janela quando o foco volta em uma conta Pro", async () => {
    preparar("fundador");
    fireEvent.click(await screen.findByRole("button", { name: "Configurar" }));
    expect(screen.getByRole("dialog", { name: "Servidor privado" })).toBeTruthy();
    vi.mocked(request).mockClear().mockImplementation(async (path) => {
      if (path === "/api/previa/conta") return { ...conta, conta: "outra" };
      if (path === "/api/sessao/aparelhos") return { itens };
      throw new Error("Rota inesperada");
    });
    fireEvent(window, new Event("focus"));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(await screen.findByText("Ver sessões")).toBeTruthy();
    expect(screen.queryByText("Administração do servidor")).toBeNull();
    expect(vi.mocked(request).mock.calls.map(([path]) => path)).toEqual([
      "/api/previa/conta", "/api/sessao/aparelhos",
    ]);
  });

  it("mantém os backups da demonstração no componente, inclusive ao simular uma restauração", async () => {
    preparar("fundador");
    fireEvent.click(await screen.findByRole("button", { name: "Gerenciar backups" }));
    const criar = screen.getByRole("button", { name: "Criar backup de teste" });
    expect(criar.closest("footer.rodape-modal")).toBeTruthy();
    fireEvent.click(criar);
    expect(screen.getByText("Backup simulado.")).toBeTruthy();
    const restaurar = screen.getAllByRole("button", { name: "Restaurar" });
    expect(restaurar).toHaveLength(2);
    fireEvent.click(restaurar[0]!);
    expect(screen.getByText(/Restauração simulada/)).toBeTruthy();
    expect(vi.mocked(request).mock.calls.map(([path]) => path)).toEqual([
      "/api/previa/conta", "/api/sessao/aparelhos", "/api/previa/servidor",
    ]);
  });
});
