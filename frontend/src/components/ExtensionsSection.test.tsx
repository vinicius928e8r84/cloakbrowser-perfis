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
  addExtensionToProfiles: vi.fn(),
  updateExtensionInProfiles: vi.fn(),
  listProfiles: vi.fn(),
}));

vi.mock("../lib/api", async (importOriginal) => {
  const original = await importOriginal<typeof import("../lib/api")>();
  return { ...original, api: { ...original.api, ...mocks } };
});

const profile = (over: Partial<Profile> = {}): Profile =>
  ({ id: "p1", name: "Loja 01", status: "stopped", extension_paths: [], ...over }) as unknown as Profile;

const feito = (id: string, extra: object = {}) => ({ profile_id: id, result: "adicionada", mensagem: "Pegou a trava, gravou, enviou e soltou.", mac: null, extensao: null, ...extra });
const pulado = (id: string) => feito(id, { result: "pulado", mensagem: "Com Mac do escritório desde 14:32. Não mudou.", mac: "Mac do escritório" });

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
    mocks.addExtensionToProfiles.mockResolvedValue([
      feito("p1", { extensao: { entry: "extensions/abc", ext_id: "abc", name: "Tradutor", version: "2.0.0", key_created: true } }),
    ]);
    renderSection();
    fireEvent.click(await screen.findByText("+ Adicionar pasta de extensão…"));
    fireEvent.click(await screen.findByText("Adicionar em 1 perfil"));
    expect(await screen.findByText("Tradutor 2.0.0 · ID abc · a key foi criada na cópia")).toBeTruthy();
    expect(mocks.addExtensionToProfiles).toHaveBeenCalledWith("/pasta/ext", ["p1"]);
  });

  it("adicionar começa só com o perfil da tela marcado e deixa marcar outros", async () => {
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/pasta/ext" });
    mocks.addExtensionToProfiles.mockResolvedValue([feito("p1"), feito("p2")]);
    renderSection();
    fireEvent.click(await screen.findByText("+ Adicionar pasta de extensão…"));
    expect((await screen.findByLabelText(/Loja 01/) as HTMLInputElement).checked).toBe(true);
    const loja2 = screen.getByLabelText(/Loja 02/) as HTMLInputElement;
    expect(loja2.checked).toBe(false);
    fireEvent.click(loja2);
    fireEvent.click(screen.getByText("Adicionar em 2 perfis"));
    await waitFor(() => expect(mocks.addExtensionToProfiles).toHaveBeenCalledWith("/pasta/ext", ["p1", "p2"]));
  });

  it("perfil arquivado fica fora da escolha de adicionar, atualizar e usar também em", async () => {
    const arquivado = profile({ id: "p9", name: "Loja Velha", archived_at: "2026-11-01T10:00:00", extension_paths: ["extensions/abc"] });
    mocks.listProfiles.mockResolvedValue([profile({ extension_paths: ["extensions/abc"] }), profile({ id: "p2", name: "Loja 02", extension_paths: ["extensions/abc"] }), arquivado]);
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/novo" });
    mocks.updateExtensionInProfiles.mockResolvedValue([feito("p1", { result: "atualizada" }), feito("p2", { result: "atualizada" })]);
    renderSection(profile({ extension_paths: ["extensions/abc"] }));
    await screen.findByText("Bloqueador de anúncios");

    fireEvent.click(screen.getByText("+ Adicionar pasta de extensão…"));
    await screen.findByText("Adicionar em quais perfis?");
    expect(screen.getByLabelText(/Loja 02/)).toBeTruthy();
    expect(screen.queryByLabelText(/Loja Velha/)).toBeNull();
    fireEvent.click(screen.getByText("Cancelar"));

    fireEvent.click(screen.getByText("Usar também em…"));
    await screen.findByText("Usar também em quais perfis?");
    expect(screen.queryByLabelText(/Loja Velha/)).toBeNull();
    fireEvent.click(screen.getByText("Cancelar"));

    fireEvent.click(screen.getByText("Atualizar…"));
    await screen.findByText("Atualizar em quais perfis?");
    expect(screen.queryByLabelText(/Loja Velha/)).toBeNull();
    fireEvent.click(screen.getByText("Atualizar em 2 perfis"));
    await waitFor(() => expect(mocks.updateExtensionInProfiles).toHaveBeenCalledWith("extensions/abc", "/novo", ["p1", "p2"]));
  });

  it("falha no meio do lote mostra o que mudou e o que não mudou em cada perfil", async () => {
    mocks.listProfiles.mockResolvedValue([profile(), profile({ id: "p2", name: "Loja 02" }), profile({ id: "p3", name: "Loja 03" })]);
    mocks.copyExtension.mockResolvedValue([
      feito("p2", { result: "copiada" }),
      feito("p3", { result: "falhou", mensagem: "Algo deu errado neste perfil e ele ficou sem a mudança. Tente de novo." }),
    ]);
    renderSection();
    fireEvent.click(await screen.findByText("Usar também em…"));
    fireEvent.click(await screen.findByLabelText(/Loja 02/));
    fireEvent.click(screen.getByLabelText(/Loja 03/));
    fireEvent.click(screen.getByText("Copiar para 2 perfis"));
    expect(await screen.findByText(/✅ Loja 02 · Pegou a trava/)).toBeTruthy();
    expect(screen.getByText(/⚠️ Loja 03 · Algo deu errado neste perfil/)).toBeTruthy();
    expect(screen.getByText("Tentar de novo nos que faltaram")).toBeTruthy();
  });

  it("fora do Mac deixa digitar o caminho da pasta", async () => {
    mocks.pickExtensionFolder.mockRejectedValue(new ApiError(501, "só existe no Mac"));
    mocks.addExtensionToProfiles.mockResolvedValue([
      feito("p1", { extensao: { entry: "extensions/abc", ext_id: "abc", name: "Tradutor", version: "2.0.0", key_created: false } }),
    ]);
    renderSection();
    fireEvent.click(await screen.findByText("+ Adicionar pasta de extensão…"));
    fireEvent.change(await screen.findByLabelText("Caminho da pasta"), { target: { value: "C:\\ext" } });
    fireEvent.click(screen.getByText("Usar esta pasta"));
    fireEvent.click(await screen.findByText("Adicionar em 1 perfil"));
    expect(await screen.findByText(/a key já existia/)).toBeTruthy();
    expect(mocks.addExtensionToProfiles).toHaveBeenCalledWith("C:\\ext", ["p1"]);
  });

  it("atualizar mostra a troca de versão com o mesmo ID", async () => {
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/novo" });
    mocks.updateExtensionInProfiles.mockResolvedValue([
      feito("p1", { result: "atualizada", extensao: { entry: "extensions/abc", ext_id: "abc", name: "Bloqueador de anúncios", version: "1.5.0", key_created: false } }),
    ]);
    renderSection();
    fireEvent.click(await screen.findByText("Atualizar…"));
    fireEvent.click(await screen.findByText("Atualizar em 1 perfil"));
    expect(await screen.findByText("Bloqueador de anúncios: 1.4.0 → 1.5.0, mesmo ID ✓")).toBeTruthy();
    expect(mocks.updateExtensionInProfiles).toHaveBeenCalledWith("extensions/abc", "/novo", ["p1"]);
  });

  it("mostra a recusa quando a pasta é de outra extensão", async () => {
    mocks.pickExtensionFolder.mockResolvedValue({ path: "/outra" });
    mocks.updateExtensionInProfiles.mockRejectedValue(new ApiError(400, "Esta pasta é do Tradutor, não do Bloqueador de anúncios."));
    renderSection();
    fireEvent.click(await screen.findByText("Atualizar…"));
    fireEvent.click(await screen.findByText("Atualizar em 1 perfil"));
    expect((await screen.findByRole("alert")).textContent).toBe("Esta pasta é do Tradutor, não do Bloqueador de anúncios.");
  });

  it("tirar pede confirmação e só manda tirar se a pessoa confirmar", async () => {
    mocks.removeExtension.mockResolvedValue({ ok: true });
    renderSection();
    fireEvent.click(await screen.findByText("Tirar"));
    expect(screen.getByText(/a pasta original não é tocada/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(mocks.removeExtension).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Tirar"));
    fireEvent.click(screen.getByRole("button", { name: "Tirar extensão" }));
    await waitFor(() => expect(mocks.removeExtension).toHaveBeenCalledWith("p1", "extensions/abc"));
  });

  it("usar também em… mostra o resultado por perfil e deixa tentar de novo só nos que faltaram", async () => {
    mocks.listProfiles.mockResolvedValue([
      profile(),
      profile({ id: "p2", name: "Loja 02" }),
      profile({ id: "p3", name: "Loja 03", trava: { mac: "Mac do escritório", desde: "2026-12-01T14:32:00" } }),
    ]);
    mocks.copyExtension
      .mockResolvedValueOnce([feito("p2", { result: "copiada" }), pulado("p3")])
      .mockResolvedValueOnce([feito("p3", { result: "copiada" })]);
    renderSection();
    fireEvent.click(await screen.findByText("Usar também em…"));
    fireEvent.click(await screen.findByLabelText(/Loja 02/));
    const loja3 = await screen.findByLabelText(/Loja 03/);
    expect(screen.getByText(/🔒 Com Mac do escritório desde/)).toBeTruthy();
    fireEvent.click(loja3);
    expect(screen.getByText(/vai ser pulado/)).toBeTruthy();
    fireEvent.click(screen.getByText("Copiar para 2 perfis"));

    expect(await screen.findByText(/Loja 02 · Pegou a trava, gravou, enviou e soltou\./)).toBeTruthy();
    expect(screen.getByText(/Loja 03 · Com Mac do escritório desde 14:32\. Não mudou\./)).toBeTruthy();
    expect(screen.getByText("Bloqueador de anúncios: 1 feito(s), 1 sem a mudança")).toBeTruthy();
    expect(mocks.copyExtension).toHaveBeenCalledWith("p1", "extensions/abc", ["p2", "p3"]);

    fireEvent.click(screen.getByText("Tentar de novo nos que faltaram"));
    await waitFor(() => expect(mocks.copyExtension).toHaveBeenLastCalledWith("p1", "extensions/abc", ["p3"]));
    expect(await screen.findByText("Bloqueador de anúncios: 2 feito(s)")).toBeTruthy();
    expect(screen.queryByText("Tentar de novo nos que faltaram")).toBeNull();
  });

  it("a faixa lembra quantos ficaram sem a mudança depois de fechar o resultado", async () => {
    mocks.listProfiles.mockResolvedValue([profile(), profile({ id: "p2", name: "Loja 02" })]);
    mocks.copyExtension.mockResolvedValue([pulado("p2")]);
    renderSection();
    fireEvent.click(await screen.findByText("Usar também em…"));
    fireEvent.click(await screen.findByLabelText(/Loja 02/));
    fireEvent.click(screen.getByText("Copiar para 1 perfil"));
    fireEvent.click(await screen.findByText("Fechar"));
    expect(await screen.findByText(/1 perfil ficou sem a mudança de Bloqueador de anúncios/)).toBeTruthy();
  });

  it("perfil com o outro Mac mostra as extensões só para ver", async () => {
    renderSection(profile({ trava: { mac: "Mac do escritório", desde: "2026-12-01T14:32:00" } }));
    expect(await screen.findByText(/as extensões aparecem só para ver/)).toBeTruthy();
    expect(screen.getByText("Bloqueador de anúncios")).toBeTruthy();
    expect(screen.queryByText("Tirar")).toBeNull();
    expect(screen.queryByText("Atualizar…")).toBeNull();
    expect(screen.queryByText("Usar também em…")).toBeNull();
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
