import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ExtensionItem, Profile } from "../lib/api";
import { ApiError } from "../lib/api";
import { ExtensionsSection } from "./ExtensionsSection";

const mocks = vi.hoisted(() => ({
  pickExtensionFolder: vi.fn(),
  listExtensions: vi.fn(),
  addExtension: vi.fn(),
  updateExtension: vi.fn(),
  removeExtension: vi.fn(),
  copyExtension: vi.fn(),
  listProfiles: vi.fn(),
}));

vi.mock("../lib/api", async (importOriginal) => {
  const original = await importOriginal<typeof import("../lib/api")>();
  return { ...original, api: { ...original.api, ...mocks } };
});

const profile = (over: Partial<Profile> = {}): Profile =>
  ({ id: "p1", name: "Loja 01", status: "stopped", extension_paths: [], ...over }) as unknown as Profile;

const item = (over: Partial<ExtensionItem> = {}): ExtensionItem => ({
  entry: "extensions/abc", ext_id: "abc", name: "Bloqueador de anúncios", version: "1.4.0",
  missing: false, managed: true, also_in: [], newer_elsewhere: null, ...over,
});

function renderSection(p: Profile | null = profile(), onCreateChange = vi.fn(), copyFrom: string | null = null, folders: string[] = []) {
  render(<ExtensionsSection profile={p} copyFrom={copyFrom} folders={folders} onCreateChange={onCreateChange} />);
  return onCreateChange;
}

beforeEach(() => {
  mocks.listExtensions.mockResolvedValue([item()]);
  mocks.listProfiles.mockResolvedValue([profile(), profile({ id: "p2", name: "Loja 02" })]);
});
afterEach(() => {
  vi.unstubAllGlobals();
  Object.values(mocks).forEach((m) => m.mockReset());
});

describe("ExtensionsSection", () => {
  it("diz onde a extensão está e mostra o selo de versão mais nova", async () => {
    mocks.listExtensions.mockResolvedValue([
      item({ also_in: ["Loja 02", "Loja 03"], newer_elsewhere: "1.5.0" }),
      item({ entry: "extensions/def", ext_id: "def", name: "Tradutor" }),
    ]);
    renderSection();
    expect(await screen.findByText("Também em: Loja 02, Loja 03")).toBeTruthy();
    expect(screen.getByText("há 1.5.0 em outro perfil")).toBeTruthy();
    expect(screen.getByText("Só neste perfil")).toBeTruthy();
  });

  it("adiciona uma pasta e mostra nome, versão, ID e se a key foi criada", async () => {
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/pasta/ext" });
    mocks.addExtension.mockResolvedValue({ entry: "extensions/abc", ext_id: "abc", name: "Tradutor", version: "2.0.0", key_created: true });
    renderSection();
    fireEvent.click(await screen.findByText("+ Adicionar pasta de extensão…"));
    expect(await screen.findByText("Tradutor 2.0.0 · ID abc · a key foi criada na cópia")).toBeTruthy();
    expect(mocks.addExtension).toHaveBeenCalledWith("p1", "/pasta/ext");
  });

  it("fora do Mac deixa digitar o caminho da pasta", async () => {
    mocks.pickExtensionFolder.mockRejectedValue(new ApiError(501, "só existe no Mac"));
    mocks.addExtension.mockResolvedValue({ entry: "extensions/abc", ext_id: "abc", name: "Tradutor", version: "2.0.0", key_created: false });
    renderSection();
    fireEvent.click(await screen.findByText("+ Adicionar pasta de extensão…"));
    fireEvent.change(await screen.findByLabelText("Caminho da pasta"), { target: { value: "C:\\ext" } });
    fireEvent.click(screen.getByText("Usar esta pasta"));
    expect(await screen.findByText(/a key já existia/)).toBeTruthy();
    expect(mocks.addExtension).toHaveBeenCalledWith("p1", "C:\\ext");
  });

  it("atualizar mostra a troca de versão com o mesmo ID", async () => {
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/novo" });
    mocks.updateExtension.mockResolvedValue({ entry: "extensions/abc", ext_id: "abc", name: "Bloqueador de anúncios", version: "1.5.0", key_created: false });
    renderSection();
    fireEvent.click(await screen.findByText("Atualizar…"));
    expect(await screen.findByText("Bloqueador de anúncios: 1.4.0 → 1.5.0, mesmo ID ✓")).toBeTruthy();
    expect(mocks.updateExtension).toHaveBeenCalledWith("p1", "extensions/abc", "/novo");
  });

  it("mostra a recusa quando a pasta é de outra extensão", async () => {
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/outra" });
    mocks.updateExtension.mockRejectedValue(new ApiError(400, "Esta pasta é do Tradutor, não do Bloqueador de anúncios."));
    renderSection();
    fireEvent.click(await screen.findByText("Atualizar…"));
    expect((await screen.findByRole("alert")).textContent).toBe("Esta pasta é do Tradutor, não do Bloqueador de anúncios.");
  });

  it("tirar pede confirmação e só manda tirar se a pessoa confirmar", async () => {
    mocks.removeExtension.mockResolvedValue({ ok: true });
    renderSection();
    const confirmFn = vi.fn().mockReturnValueOnce(false).mockReturnValueOnce(true);
    vi.stubGlobal("confirm", confirmFn);
    fireEvent.click(await screen.findByText("Tirar"));
    expect(mocks.removeExtension).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Tirar"));
    await waitFor(() => expect(mocks.removeExtension).toHaveBeenCalledWith("p1", "extensions/abc"));
    expect(confirmFn.mock.calls[0][0]).toContain("a pasta original não é tocada");
  });

  it("usar também em… copia para os perfis marcados", async () => {
    mocks.copyExtension.mockResolvedValue([{ profile_id: "p2", result: "copiada" }]);
    renderSection();
    fireEvent.click(await screen.findByText("Usar também em…"));
    fireEvent.click(await screen.findByLabelText("Loja 02"));
    fireEvent.click(screen.getByText("Copiar para os marcados"));
    expect(await screen.findByText("Bloqueador de anúncios: copiada para 1 de 1 perfis.")).toBeTruthy();
    expect(mocks.copyExtension).toHaveBeenCalledWith("p1", "extensions/abc", ["p2"]);
  });

  it("perfil aberto avisa que vale na próxima vez que abrir", async () => {
    renderSection(profile({ status: "running" }));
    expect(await screen.findByText("Vale na próxima vez que você abrir este perfil.")).toBeTruthy();
  });

  it("ao criar perfil oferece copiar de outro e adicionar pasta", async () => {
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/pasta/ext" });
    const onCreateChange = renderSection(null);
    fireEvent.change(await screen.findByLabelText("Copiar as extensões de…"), { target: { value: "p2" } });
    expect(onCreateChange).toHaveBeenCalledWith("p2", []);
    fireEvent.click(screen.getByText("+ Adicionar pasta…"));
    await waitFor(() => expect(onCreateChange).toHaveBeenCalledWith(null, ["/pasta/ext"]));
    expect(mocks.addExtension).not.toHaveBeenCalled();
  });
});
