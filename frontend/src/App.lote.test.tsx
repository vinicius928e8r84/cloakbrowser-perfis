import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { simularGrupos } from "./lib/gruposDeTeste";
import App from "./App";
import { useProfiles } from "./hooks/useProfiles";
import { api } from "./lib/api";
import { loteApi } from "./lib/loteApi";
import { item, lote } from "./lib/loteFalso";

vi.mock("./lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./lib/api")>();
  return {
    ...actual,
    api: { ...actual.api, authStatus: vi.fn(), getConfig: vi.fn(), getStatus: vi.fn(), shutdown: vi.fn() },
    setOnUnauthorized: vi.fn(),
  };
});

vi.mock("./hooks/useProfiles", () => ({ useProfiles: vi.fn() }));

const mockApi = api as typeof api & Record<"authStatus" | "getConfig" | "getStatus" | "shutdown", ReturnType<typeof vi.fn>>;

function perfil(id: string, name: string) {
  return { id, name, tags: [], notes: null, proxy: null, extension_paths: [], archived_at: null, status: "stopped" };
}

beforeEach(async () => {
  await simularGrupos({ ownedPersonalProfiles: ["a", "b"] });
  mockApi.authStatus.mockResolvedValue({ auth_required: false, authenticated: false });
  mockApi.getConfig.mockResolvedValue({ sidebar_width: "20rem" });
  mockApi.getStatus.mockRejectedValue(new Error("fora do teste"));
  mockApi.shutdown.mockResolvedValue({});
  (useProfiles as ReturnType<typeof vi.fn>).mockReturnValue({
    profiles: [perfil("a", "Loja 01"), perfil("b", "Loja 02")],
    loading: false,
    error: null,
    reorder: vi.fn(),
  });
});

afterEach(() => vi.restoreAllMocks());

const ANDANDO = lote(
  [
    item({ perfil_id: "a", nome: "Loja 01", estado: "aquecendo", andamento: { fase: "aquecendo", site: 4, de: 6, visitados: 3 } }),
    item({ perfil_id: "b", nome: "Loja 02" }),
  ],
  { atual: item({ perfil_id: "a", nome: "Loja 01", estado: "aquecendo", andamento: { fase: "aquecendo", site: 4, de: 6, visitados: 3 } }) },
);

describe("App com lote de aquecimento", () => {
  it("sem lote não mostra o botão do topo", async () => {
    vi.spyOn(loteApi, "ler").mockResolvedValue({ existe: false, ativo: false, itens: [] });

    render(<App />);
    await screen.findByRole("table");

    expect(screen.queryByRole("button", { name: /Abrir o painel do lote|🔥 \d de/ })).toBeNull();
  });

  it("mostra o botão no topo, abre o painel e o estado aparece na lista", async () => {
    vi.spyOn(loteApi, "ler").mockResolvedValue(ANDANDO);

    render(<App />);
    const botao = await screen.findByRole("button", { name: /🔥 1 de 2 · Loja 01 · site 4 de 6/ });
    expect(within(screen.getByRole("table")).getByRole("button", { name: "Aquecimento · Em andamento · Loja 01" })).toBeTruthy();

    fireEvent.click(botao);

    const painel = screen.getByRole("dialog", { name: "Lote de aquecimento" });
    expect(within(painel).getByText("Parar depois deste")).toBeTruthy();
    expect(within(painel).getByText("na fila")).toBeTruthy();
  });

  it("avisa ao fechar o Manager no meio do lote", async () => {
    vi.spyOn(loteApi, "ler").mockResolvedValue(ANDANDO);

    render(<App />);
    await screen.findByRole("button", { name: /🔥 1 de 2/ });
    fireEvent.click(screen.getByRole("button", { name: /^Configurações,/ }));
    fireEvent.click(screen.getByRole("button", { name: "Opções da conta" }));
    fireEvent.click(screen.getByTitle("Sair do Manager (para o servidor)"));

    expect(screen.getByRole("dialog", { name: "Encerrar o Clocap?" }).textContent).toContain("lote de aquecimento andando");
    expect(screen.getByRole("dialog", { name: "Encerrar o Clocap?" }).textContent).toContain("Parar agora");
    expect(mockApi.shutdown).not.toHaveBeenCalled();
  });

  it("não fala de lote ao fechar o Manager quando não há lote", async () => {
    vi.spyOn(loteApi, "ler").mockResolvedValue({ existe: false, ativo: false, itens: [] });

    render(<App />);
    await screen.findByRole("table");
    fireEvent.click(screen.getByRole("button", { name: /^Configurações,/ }));
    fireEvent.click(screen.getByRole("button", { name: "Opções da conta" }));
    fireEvent.click(screen.getByTitle("Sair do Manager (para o servidor)"));

    expect(screen.getByRole("dialog", { name: "Encerrar o Clocap?" }).textContent).not.toContain("lote");
  });
});
