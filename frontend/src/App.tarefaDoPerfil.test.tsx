import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { simularGrupos } from "./lib/gruposDeTeste";
import App from "./App";
import { useProfiles } from "./hooks/useProfiles";
import { api } from "./lib/api";
import { loteApi } from "./lib/loteApi";

const criarTarefa = vi.fn();
const listarPessoas = vi.fn();

vi.mock("./lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./lib/api")>();
  return {
    ...actual,
    api: { ...actual.api, authStatus: vi.fn(), getConfig: vi.fn(), getStatus: vi.fn(), shutdown: vi.fn() },
    setOnUnauthorized: vi.fn(),
  };
});

vi.mock("./hooks/useProfiles", () => ({ useProfiles: vi.fn() }));

vi.mock("./lib/crmApi", async (importOriginal) => {
  const modulo = await importOriginal<typeof import("./lib/crmApi")>();
  return {
    ...modulo,
    crmApi: {
      criarTarefa: (...args: unknown[]) => criarTarefa(...args),
      listarTarefas: () => Promise.resolve({ itens: [] }),
      listarPessoas: (...args: unknown[]) => listarPessoas(...args),
      sessao: () => Promise.resolve({ modo: "aberto", pessoa: null }),
    },
  };
});

const mockApi = api as typeof api & Record<"authStatus" | "getConfig" | "getStatus" | "shutdown", ReturnType<typeof vi.fn>>;

function perfil(id: string, name: string) {
  return {
    id, name, tags: [], notes: null, proxy: null, extension_paths: [],
    archived_at: null, status: "stopped", fingerprint_seed: 1, timezone: null,
    locale: null, screen_width: 1280, screen_height: 720, gpu_family: "auto",
    humanize: true, human_preset: "natural", geoip: false, clipboard_sync: false,
    auto_launch: false, color_scheme: null, launch_args: [], allow_3p_cookies: false,
    search_engine: "google", capture_preview: false, restore_session: false,
    transparent_proxy: false, portable_cookies: false, user_data_dir: "/tmp/perfil",
    created_at: "2026-01-01T00:00:00Z",
  };
}

beforeEach(async () => {
  await simularGrupos({ ownedPersonalProfiles: ["a"] });
  vi.clearAllMocks();
  mockApi.authStatus.mockResolvedValue({ auth_required: false, authenticated: false });
  mockApi.getConfig.mockResolvedValue({ sidebar_width: "20rem" });
  mockApi.getStatus.mockRejectedValue(new Error("fora do teste"));
  (useProfiles as ReturnType<typeof vi.fn>).mockReturnValue({
    profiles: [perfil("a", "Loja 01")],
    loading: false,
    error: null,
    reorder: vi.fn(),
  });
  vi.spyOn(loteApi, "ler").mockResolvedValue({ existe: false, ativo: false, itens: [] });
  listarPessoas.mockResolvedValue({ itens: [{ id: "p1", nome: "Nora", email: "nora@example.com", papel: "operador", ativo: true, equipes: [] }] });
  criarTarefa.mockResolvedValue({
    id: "t1", titulo: "Conferir login da loja", estado: "a_fazer", prioridade: "media",
    responsavel: null, equipe: null, prazo: null, concluido_em: null, links: [],
    comentarios: 0, atualizado_em: "2026-01-02T10:00:00Z",
  });
});

afterEach(() => vi.restoreAllMocks());

describe("nova tarefa a partir do menu do perfil", () => {
  it("abre o formulário já ligado ao perfil e cria a tarefa com o vínculo", async () => {
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: "Opções de Loja 01" }));
    const menu = screen.getByRole("button", { name: "Nova tarefa" });
    expect(menu).toBeEnabled();
    fireEvent.click(menu);

    const dialogo = await screen.findByRole("dialog", { name: "Nova tarefa para Loja 01" });
    expect(within(dialogo).getByText(/ligada ao perfil/)).toHaveTextContent("Loja 01");

    fireEvent.change(within(dialogo).getByLabelText("Título"), { target: { value: "Conferir login da loja" } });
    fireEvent.click(within(dialogo).getByRole("button", { name: "Salvar tarefa" }));

    await waitFor(() => expect(criarTarefa).toHaveBeenCalledWith(expect.objectContaining({
      titulo: "Conferir login da loja",
      links: [{ kind: "perfil", ref_id: "a" }],
    })));
    expect(await screen.findByText(/criada para o perfil “Loja 01”/)).toBeInTheDocument();
  });

  it("mostra o motivo quando o servidor recusa a tarefa", async () => {
    const { ApiError } = await import("./lib/api");
    criarTarefa.mockRejectedValue(new ApiError(422, "O texto parece ter uma credencial. Tire a senha da tarefa."));
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: "Opções de Loja 01" }));
    fireEvent.click(screen.getByRole("button", { name: "Nova tarefa" }));
    const dialogo = await screen.findByRole("dialog", { name: "Nova tarefa para Loja 01" });
    fireEvent.change(within(dialogo).getByLabelText("Título"), { target: { value: "Trocar senha: abc12345" } });
    fireEvent.click(within(dialogo).getByRole("button", { name: "Salvar tarefa" }));

    expect(await within(dialogo).findByRole("alert")).toHaveTextContent("Tire a senha da tarefa.");
    expect(dialogo).toBeInTheDocument();
  });
});
