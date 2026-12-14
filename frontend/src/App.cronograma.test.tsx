import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { simularGrupos } from "./lib/gruposDeTeste";
import App from "./App";
import { useProfiles } from "./hooks/useProfiles";
import { api } from "./lib/api";
import { aquecimentoApi, type EstadoDoAquecimento } from "./lib/aquecimentoApi";
import { loteApi } from "./lib/loteApi";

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

function estado(parcial: Partial<EstadoDoAquecimento> = {}): EstadoDoAquecimento {
  return {
    marca: { dias: 0, ultimo: null, aquecido: false, texto: null },
    andamento: null,
    ultimo: null,
    cronograma: null,
    ...parcial,
  };
}

beforeEach(async () => {
  await simularGrupos({ ownedPersonalProfiles: ["a", "b"] });
  mockApi.authStatus.mockResolvedValue({ auth_required: false, authenticated: false });
  mockApi.getConfig.mockResolvedValue({ sidebar_width: "20rem" });
  mockApi.getStatus.mockRejectedValue(new Error("fora do teste"));
  (useProfiles as ReturnType<typeof vi.fn>).mockReturnValue({
    profiles: [perfil("a", "Loja 01"), perfil("b", "Loja 02")],
    loading: false,
    error: null,
    reorder: vi.fn(),
  });
  vi.spyOn(loteApi, "ler").mockResolvedValue({ existe: false, ativo: false, itens: [] });
});

afterEach(() => vi.restoreAllMocks());

async function abrir(nome: string) {
  render(<App />);
  await abrirAquecimento(nome);
  await screen.findByLabelText("Cronograma de aquecimento");
}

async function abrirAquecimento(nome: string) {
  fireEvent.click(await screen.findByRole("button", { name: `Opções de ${nome}` }));
  fireEvent.click(screen.getByRole("button", { name: "Aquecimento", exact: true }));
}

describe("aquecimento de um perfil na home", () => {
  it("mostra um só seletor de cronograma e um só botão Aquecer, também ao trocar de perfil", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado());

    await abrir("Loja 01");
    expect(screen.getAllByLabelText("Cronograma de aquecimento")).toHaveLength(1);
    expect(within(screen.getByRole("dialog", { name: "Aquecimento" })).getAllByRole("button", { name: /^Aquecer$/ })).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Fechar" }));
    await abrirAquecimento("Loja 02");
    await waitFor(() => expect(aquecimentoApi.ler).toHaveBeenCalledWith("b"));

    expect(screen.getAllByLabelText("Cronograma de aquecimento")).toHaveLength(1);
    expect(within(screen.getByRole("dialog", { name: "Aquecimento" })).getAllByRole("button", { name: /^Aquecer$/ })).toHaveLength(1);
  });

  it("logo depois de escolher, o seletor mostra a escolha, mesmo antes do servidor responder", async () => {
    vi.spyOn(aquecimentoApi, "ler").mockResolvedValue(estado());
    let responder: (e: EstadoDoAquecimento) => void = () => {};
    vi.spyOn(aquecimentoApi, "definirCronograma").mockReturnValue(new Promise((ok) => (responder = ok)));

    await abrir("Loja 01");
    const escolha = screen.getByLabelText("Cronograma de aquecimento") as HTMLSelectElement;
    fireEvent.change(escolha, { target: { value: "novo" } });

    expect(escolha.value).toBe("novo");
    responder(estado({ cronograma: "novo" }));
    await waitFor(() => expect(escolha.disabled).toBe(false));
    expect(escolha.value).toBe("novo");
  });
});
