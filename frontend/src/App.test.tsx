import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { unzipSync, zipSync } from "fflate";
import { simularGrupos } from "./lib/gruposDeTeste";
import App from "./App";
import { api } from "./lib/api";
import { PERGUNTA_DE_SAIR } from "./lib/emprestimoApi";
import { useProfiles } from "./hooks/useProfiles";

vi.mock("./lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./lib/api")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      authStatus: vi.fn(),
      getConfig: vi.fn(),
      getStatus: vi.fn(),
      logout: vi.fn(),
    },
    setOnUnauthorized: vi.fn(),
  };
});

vi.mock("./hooks/useProfiles", () => ({
  useProfiles: vi.fn(),
}));

const mockApi = api as typeof api & {
  authStatus: ReturnType<typeof vi.fn>;
  getConfig: ReturnType<typeof vi.fn>;
  getStatus: ReturnType<typeof vi.fn>;
  logout: ReturnType<typeof vi.fn>;
};
const mockUseProfiles = useProfiles as ReturnType<typeof vi.fn>;

beforeEach(async () => {
  await simularGrupos({ ownedPersonalProfiles: ["running"] });
  mockApi.authStatus.mockResolvedValue({ auth_required: false, authenticated: false });
  mockApi.getConfig.mockResolvedValue({ sidebar_width: "20rem" });
  mockApi.getStatus.mockRejectedValue(new Error("not available in unit test"));
  mockApi.logout.mockResolvedValue({ ok: true });
  mockUseProfiles.mockReturnValue({
    profiles: [],
    loading: false,
    error: null,
    refresh: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    reorder: vi.fn(),
    launch: vi.fn(),
    stop: vi.fn(),
    reset: vi.fn(),
    duplicate: vi.fn(),
  });
});

describe("App", () => {
  it("volta da sessão para a lista de perfis pela seta Voltar", async () => {
    mockUseProfiles.mockReturnValue({
      ...mockUseProfiles(),
      profiles: [{ id: "running", name: "Perfil de teste", status: "running", tags: [] }],
    });
    render(<App />);

    const nome = await screen.findByRole("button", { name: "Perfil de teste" });
    expect(screen.queryByRole("button", { name: "Ver agente" })).toBeNull();
    fireEvent.click(nome);
    fireEvent.click(await screen.findByRole("button", { name: "Ver agente" }));
    const voltar = await screen.findByRole("button", { name: "Voltar" });
    expect(screen.queryByRole("button", { name: "Trocar perfil" })).toBeNull();
    fireEvent.click(voltar);
    expect(await screen.findByRole("button", { name: "Perfil de teste" })).toBeTruthy();
  });

  it("cria um perfil automático com a contingência e todo o lote selecionado", async () => {
    const create = vi.fn().mockResolvedValue({ id: "novo", name: "[SHOPIFY] - [11/12] - #03" });
    mockUseProfiles.mockReturnValue({ ...mockUseProfiles(), create });
    const anexar = vi.spyOn(api, "uploadProfileFile").mockResolvedValue({} as Awaited<ReturnType<typeof api.uploadProfileFile>>);
    try {
      render(<App />);
      const novoPerfil = await screen.findByRole("button", { name: "Novo perfil" });
      expect(screen.queryByRole("button", { name: "Importar" })).toBeNull();
      fireEvent.click(novoPerfil);
      fireEvent.click(screen.getByRole("button", { name: "Automático" }));
      const modal = within(screen.getByRole("dialog", { name: "Novo perfil · Automático" }));
      fireEvent.change(modal.getByLabelText("Tipo de contingência"), { target: { value: "shopify" } });
      const arquivo = new File(["texto"], "anexo.txt");
      const pasta = {
        name: "Documentos", fullPath: "/Documentos", isDirectory: true, isFile: false,
        createReader: () => ({ readEntries: (callback: (items: unknown[]) => void) => callback([]) }),
      };
      fireEvent.drop(modal.getByRole("region", { name: "Arquivos" }), { dataTransfer: {
        items: [
          { kind: "file", webkitGetAsEntry: () => pasta },
          { kind: "file", getAsFile: () => arquivo },
        ],
      } });
      expect(await modal.findByText("anexo.txt")).toBeInTheDocument();
      await waitFor(() => expect(modal.getByRole("button", { name: "Criar perfil" })).toBeEnabled());
      fireEvent.click(modal.getByRole("button", { name: "Criar perfil" }));
      await waitFor(() => expect(screen.queryByRole("dialog", { name: "Novo perfil · Automático" })).toBeNull());
      expect(create).toHaveBeenCalledExactlyOnceWith({ name: "", contingencia_categoria: "shopify", grupo: "", subdivisao: undefined, modo_criacao: "automatico" });
      expect(anexar.mock.calls.map(([id, file, kind]) => [id, file.name, kind])).toEqual([
        ["novo", "Documentos.zip", "folder"], ["novo", "anexo.txt", undefined],
      ]);
    } finally {
      anexar.mockRestore();
    }
  });

  it("usa um único botão para selecionar arquivos e pastas no Mac", async () => {
    mockApi.getStatus.mockResolvedValue({ host_os: "macos" });
    vi.stubGlobal("location", new URL("http://127.0.0.1:8181"));
    const selecionar = vi.spyOn(api, "pickDraftFiles").mockResolvedValue({
      files: [
        { file: new File(["texto"], "anexo.txt") },
        { file: new File(["zip"], "Documentos.zip"), kind: "folder" },
      ],
      errors: [],
    });
    try {
      render(<App />);
      fireEvent.click(await screen.findByRole("button", { name: "Novo perfil" }));
      fireEvent.click(screen.getByRole("button", { name: "Automático" }));
      const arquivos = within(screen.getByRole("region", { name: "Arquivos" }));
      const botoes = arquivos.getAllByRole("button");
      expect(botoes).toHaveLength(1);
      expect(botoes[0]).toHaveAccessibleName("Anexar");
      fireEvent.click(botoes[0]);
      expect(await arquivos.findByText("anexo.txt", {}, { timeout: 3000 })).toBeInTheDocument();
      expect(arquivos.getByText("Documentos")).toBeInTheDocument();
      expect(selecionar).toHaveBeenCalledOnce();
    } finally {
      selecionar.mockRestore();
      vi.unstubAllGlobals();
    }
  });

  it("preenche cada perfil e salva o conteúdo da pasta User, repetindo só a etapa pendente", async () => {
    const create = vi.fn()
      .mockResolvedValueOnce({ id: "nora" })
      .mockResolvedValueOnce({ id: "caleb" });
    mockUseProfiles.mockReturnValue({ ...mockUseProfiles(), create });
    mockApi.getStatus.mockResolvedValue({ host_os: "macos" });
    vi.stubGlobal("location", new URL("http://127.0.0.1:8181"));
    const nora = { first_name: "Nora", city: "Madison", address_region: "WI", address_country: "US" };
    const caleb = { first_name: "Caleb", city: "Austin", address_region: "TX", address_country: "US" };
    const logins = { shopify: { email: "nora@example.com", password: "ficticia", two_factor: "simulado" } };
    const bytes = (texto: string) => new Uint8Array(new TextEncoder().encode(texto));
    const binario = new Uint8Array(zipSync({
      "Exemplos/Nora/user/user.txt": bytes(JSON.stringify({ user: nora, logins, perfil: { notes: "Exemplo" } })),
      "Exemplos/Nora/user/leia.txt": bytes("Apenas o anexo comum"),
      "Exemplos/Nora/user/documentos/notas.txt": bytes("Subpasta"),
      "Exemplos/Caleb/users/USER.TXT": bytes(JSON.stringify({ user: caleb })),
    }));
    const arquivo = new File([binario], "Exemplos.zip", { type: "application/zip" });
    Object.defineProperty(arquivo, "arrayBuffer", { value: async () => binario.buffer });
    const selecionar = vi.spyOn(api, "pickDraftFiles").mockResolvedValue({
      files: [{ file: arquivo, kind: "folder" }], errors: [],
    });
    const puxar = vi.spyOn(api, "pushProxyEvomi").mockResolvedValue({ proxy: "socks5://proxy.example.com:1002" });
    const testar = vi.spyOn(api, "testProxy").mockResolvedValue({ ok: true, locale: "en-US", timezone: "America/Chicago" });
    const gravar = vi.spyOn(api, "saveUserInfo").mockRejectedValueOnce(new Error("Temporário"))
      .mockResolvedValue({ ok: true });
    const listar = vi.spyOn(api, "listProfileFiles").mockImplementation(async (id) => [
      { id: `user-${id}`, name: "User", kind: "folder", state: "ready", default_folder: true } as Awaited<ReturnType<typeof api.listProfileFiles>>[number],
    ]);
    const anexar = vi.spyOn(api, "uploadProfileFile").mockResolvedValue({} as Awaited<ReturnType<typeof api.uploadProfileFile>>);
    try {
      render(<App />);
      fireEvent.click(await screen.findByRole("button", { name: "Novo perfil" }));
      fireEvent.click(screen.getByRole("button", { name: "Automático" }));
      const modal = within(screen.getByRole("dialog", { name: "Novo perfil · Automático" }));
      fireEvent.change(modal.getByLabelText("Tipo de contingência"), { target: { value: "shopify" } });
      fireEvent.click(modal.getByRole("button", { name: "Anexar", exact: true }));
      const botao = await modal.findByRole("button", { name: "Criar 2 perfis" });
      expect(modal.getByText("Nora · Madison, WI, US")).toBeVisible();
      expect(create).not.toHaveBeenCalled();
      fireEvent.click(botao);
      expect(await modal.findByText(/não foi possível salvar os dados de User e Logins/)).toBeVisible();
      expect(puxar.mock.calls.map(([local]) => local)).toEqual([
        { country: "US", city: "Madison", region: "Wisconsin" },
        { country: "US", city: "Austin", region: "Texas" },
      ]);
      expect(create).toHaveBeenNthCalledWith(1, expect.objectContaining({
        contingencia_categoria: "shopify", notes: "Exemplo", proxy: "socks5://proxy.example.com:1002",
        locale: "en-US", timezone: "America/Chicago",
      }));
      fireEvent.click(modal.getByRole("button", { name: "Tentar novamente" }));
      expect(await screen.findByText("2 perfis importados")).toBeVisible();
      expect(create).toHaveBeenCalledTimes(2);
      expect(testar).toHaveBeenCalledTimes(2);
      expect(gravar.mock.calls).toEqual([["nora", { ...nora, logins }], ["caleb", { ...caleb, logins: {} }], ["nora", { ...nora, logins }]]);
      expect(listar.mock.calls).toEqual([["caleb", true], ["nora", true]]);
      expect(anexar.mock.calls.map(([id, file, kind, destino]) => [id, file.name, kind, destino])).toEqual([
        ["caleb", "USER.TXT", undefined, { folderId: "user-caleb", path: "" }],
        ["nora", "user.txt", undefined, { folderId: "user-nora", path: "" }],
        ["nora", "leia.txt", undefined, { folderId: "user-nora", path: "" }],
        ["nora", "documentos.zip", "folder", { folderId: "user-nora", path: "" }],
      ]);
      const subpasta = anexar.mock.calls.at(-1)?.[1];
      if (!subpasta) throw new Error("Subpasta ausente no envio");
      const arquivoZip = await new Promise<ArrayBuffer>((resolve, reject) => {
        const leitor = new FileReader();
        leitor.onload = () => resolve(leitor.result as ArrayBuffer);
        leitor.onerror = () => reject(leitor.error);
        leitor.readAsArrayBuffer(subpasta);
      });
      expect(Object.keys(unzipSync(new Uint8Array(arquivoZip)))).toEqual(["documentos/notas.txt"]);
    } finally {
      for (const mock of [selecionar, puxar, testar, gravar, listar, anexar]) mock.mockRestore();
      vi.unstubAllGlobals();
    }
  });

  it("cria o perfil pelas abas compartilhadas e reenvia só os anexos pendentes", async () => {
    const create = vi.fn().mockResolvedValue({ id: "novo", name: "Perfil novo" });
    mockUseProfiles.mockReturnValue({ ...mockUseProfiles(), create });
    const gravar = vi.spyOn(api, "saveUserInfo").mockResolvedValue({ ok: true });
    const anexar = vi.spyOn(api, "uploadProfileFile")
      .mockResolvedValueOnce({} as Awaited<ReturnType<typeof api.uploadProfileFile>>)
      .mockRejectedValueOnce(new Error("Falha temporária"))
      .mockResolvedValueOnce({} as Awaited<ReturnType<typeof api.uploadProfileFile>>);
    try {
      render(<App />);
      fireEvent.click(await screen.findByRole("button", { name: "Novo perfil" }));
      const modos = within(screen.getByRole("dialog", { name: "Novo perfil" }));
      fireEvent.click(modos.getByRole("button", { name: "Automático" }));
      const automatico = within(screen.getByRole("dialog", { name: "Novo perfil · Automático" }));
      expect(create).not.toHaveBeenCalled();
      fireEvent.click(automatico.getByRole("button", { name: "Voltar" }));
      fireEvent.click(within(screen.getByRole("dialog", { name: "Novo perfil" })).getByRole("button", { name: "Manual" }));
      const form = within(screen.getByRole("region", { name: "Novo perfil" }));
      const tabs = within(form.getByRole("navigation", { name: "Seções do perfil" }));
      expect(tabs.getAllByRole("button").map((button) => button.textContent))
        .toEqual(["Perfil", "Logins", "Usuário", "Loja", "Contestação", "Processos", "Arquivos"]);
      expect(form.getByRole("button", { name: "Criar perfil" }).closest("header")).not.toBeNull();
      fireEvent.change(form.getByLabelText("Nome do perfil"), { target: { value: "Perfil novo" } });
      expect(screen.queryByLabelText("Pesquisar perfis")).toBeNull();
      const preencher = (campo: string, value: string) => {
        const input = form.getByLabelText(campo);
        expect(input).toBeVisible();
        expect(input).toBeEnabled();
        fireEvent.change(input, { target: { value } });
      };
      fireEvent.click(tabs.getByRole("button", { name: "Logins" }));
      expect(form.getByRole("button", { name: "Shopify", pressed: true })).toBeVisible();
      preencher("E-mail", "loja@example.test");
      fireEvent.click(form.getByRole("button", { name: "Aplicativos" }));
      preencher("Domínio", "loja.example.test");
      fireEvent.click(form.getByRole("button", { name: "Gmail" }));
      expect(form.getByLabelText("E-mail")).toHaveValue("");
      preencher("E-mail", "contato@example.test");
      fireEvent.click(tabs.getByRole("button", { name: "Usuário" }));
      preencher("Nome", "Exemplo");
      preencher("Cidade", "Fortaleza");
      preencher("Nome da empresa", "Loja de exemplo");
      preencher("Link do Drive", "https://example.com/drive");
      fireEvent.click(tabs.getByRole("button", { name: "Logins" }));
      expect(form.getByLabelText("E-mail")).toHaveValue("contato@example.test");
      fireEvent.click(form.getByRole("button", { name: "Shopify" }));
      expect(form.getByLabelText("E-mail")).toHaveValue("loja@example.test");
      fireEvent.click(tabs.getByRole("button", { name: "Usuário" }));
      expect(form.getByLabelText("Cidade")).toHaveValue("Fortaleza");
      expect(gravar).not.toHaveBeenCalled();
      fireEvent.click(tabs.getByRole("button", { name: "Loja" }));
      fireEvent.change(form.getByLabelText("Formato"), { target: { value: "vitrine" } });
      fireEvent.click(tabs.getByRole("button", { name: "Arquivos" }));

      const pronto = new File(["pronto"], "pronto.txt");
      const pendente = new File(["pendente"], "pendente.txt");
      fireEvent.change(form.getByLabelText("Selecionar anexos"), { target: { files: [pronto, pendente] } });
      expect(create).not.toHaveBeenCalled();
      expect(anexar).not.toHaveBeenCalled();

      await waitFor(() => expect(form.getByRole("button", { name: "Criar perfil" })).toBeEnabled());
      fireEvent.click(form.getByRole("button", { name: "Criar perfil" }));
      expect(await form.findByRole("alert")).toHaveTextContent("Ainda falta salvar pendente.txt");
      expect(form.queryByText("pronto.txt")).toBeNull();
      expect(form.getByText("pendente.txt")).toBeTruthy();
      fireEvent.click(form.getByRole("button", { name: "Tentar novamente" }));
      await waitFor(() => expect(screen.queryByRole("region", { name: "Novo perfil" })).toBeNull());
      expect(create).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ name: "Perfil novo" }));
      expect(gravar).toHaveBeenCalledExactlyOnceWith("novo", expect.objectContaining({
        drive_link: "https://example.com/drive",
        first_name: "Exemplo", city: "Fortaleza", company_name: "Loja de exemplo",
        logins: {
          shopify: { email: "loja@example.test", apps: { online_store: { domain: "loja.example.test" } } },
          gmail: { email: "contato@example.test" },
        },
        store_generation: expect.objectContaining({ format: "vitrine" }),
      }));
      expect(anexar.mock.calls).toEqual([["novo", pronto, undefined], ["novo", pendente, undefined], ["novo", pendente, undefined]]);
    } finally {
      anexar.mockRestore();
      gravar.mockRestore();
    }
  });

  it("pergunta em português antes de sair e não para o servidor se o dono desiste", async () => {
    const parar = vi.spyOn(api, "shutdown");
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: /^Configurações,/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Opções da conta" }));
    fireEvent.click(await screen.findByTitle("Sair do Manager (para o servidor)"));

    expect(screen.getByText(PERGUNTA_DE_SAIR)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByText(PERGUNTA_DE_SAIR)).toBeNull();
    expect(PERGUNTA_DE_SAIR.startsWith("Sair do CloakBrowser Manager?")).toBe(true);
    expect(parar).not.toHaveBeenCalled();
  });
});
