import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, type ManagerSettings } from "../lib/api";
import { listasApi } from "../lib/listasApi";
import { servidorApi } from "../lib/servidorApi";
import { SettingsPanel } from "./SettingsPanel";

const settings: ManagerSettings = {
  license_key_set: true,
  license_key_masked: "cb_ba…63aa",
  mac_name: "Mac do escritório",
  mac_name_default: "Mac do computador",
  data_dir: "/dados/de/teste",
};

const status = { tier: "free" } as never;

function open(overrides: Partial<ManagerSettings> = {}) {
  vi.spyOn(api, "getSettings").mockResolvedValue({ ...settings, ...overrides });
  vi.spyOn(servidorApi, "ler").mockResolvedValue({ endereco: "", conta: "" });
  vi.spyOn(listasApi, "ler").mockResolvedValue({
    estado: "ok",
    mensagem: "",
    somente_leitura: false,
    versao: 1,
    mac: "Mac de casa",
    quando: "2026-11-26T14:10:00",
    copiada_em: null,
    listas: { geral: { sites: [], buscas: [] } },
  });
  const update = vi.spyOn(api, "updateSettings").mockResolvedValue(status);
  const onClose = vi.fn();
  const onSaved = vi.fn();
  render(<SettingsPanel onClose={onClose} onSaved={onSaved} />);
  return { update, onClose, onSaved };
}

afterEach(() => vi.restoreAllMocks());

describe("SettingsPanel", () => {
  it("abre em Este Mac, com nome, licença e pasta de dados", async () => {
    open();
    expect(await screen.findByDisplayValue("Mac do escritório")).toBeTruthy();
    expect(screen.getByLabelText("Chave de licença do CloakBrowser")).toBeTruthy();
    expect(screen.getByText("/dados/de/teste")).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Este Mac" }).getAttribute("aria-current"),
    ).toBe("page");
  });

  it("mostra a versão do Manager em Este Mac", async () => {
    open();
    await screen.findByDisplayValue("Mac do escritório");
    expect(screen.getByText("Versão do Manager")).toBeTruthy();
    expect(screen.getByText("1.0.0")).toBeTruthy();
  });

  it("o menu troca as seções", async () => {
    open();
    await screen.findByDisplayValue("Mac do escritório");

    fireEvent.click(screen.getByRole("button", { name: "Compartilhamento" }));
    expect(screen.getByRole("heading", { name: "Compartilhamento" })).toBeTruthy();
    expect(screen.queryByLabelText("Nome deste Mac")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Aquecimento" }));
    expect(screen.getByRole("heading", { name: "Aquecimento" })).toBeTruthy();
    expect(screen.getByText("igual nos dois Macs")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Remover chave" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Este Mac" }));
    expect(screen.getByDisplayValue("Mac do escritório")).toBeTruthy();
  });

  it("guarda o que foi digitado ao trocar de seção", async () => {
    open();
    const input = await screen.findByLabelText("Nome deste Mac");
    fireEvent.change(input, { target: { value: "Mac de casa" } });
    fireEvent.click(screen.getByRole("button", { name: "Aquecimento" }));
    fireEvent.click(screen.getByRole("button", { name: "Este Mac" }));
    expect(screen.getByDisplayValue("Mac de casa")).toBeTruthy();
  });

  it("salva o nome novo", async () => {
    const { update, onSaved, onClose } = open();
    const input = await screen.findByLabelText("Nome deste Mac");
    fireEvent.change(input, { target: { value: "  Mac de casa " } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(status));
    expect(update).toHaveBeenCalledWith({ mac_name: "Mac de casa" });
    expect(onClose).toHaveBeenCalled();
  });

  it("não manda o nome nem a licença quando nada mudou", async () => {
    const { update } = open();
    await screen.findByDisplayValue("Mac do escritório");
    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(update).toHaveBeenCalled());
    expect(update).toHaveBeenCalledWith({});
  });

  it("a licença continua funcionando: troca e remove", async () => {
    const { update } = open();
    const key = await screen.findByLabelText("Chave de licença do CloakBrowser");
    expect(key.getAttribute("placeholder")).toContain("cb_ba…63aa");
    fireEvent.change(key, { target: { value: " cb_nova " } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({ license_key: "cb_nova" }),
    );

    fireEvent.click(screen.getByRole("button", { name: "Remover chave" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith({ license_key: "" }));
  });

  it("mostra o erro em português quando o nome é recusado", async () => {
    const { update, onClose } = open();
    update.mockRejectedValue(new Error("O nome do Mac não pode passar de 60 caracteres."));
    const input = await screen.findByLabelText("Nome deste Mac");
    fireEvent.change(input, { target: { value: "Mac de casa" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText(/não pode passar de 60/)).toBeTruthy();
    expect(onClose).not.toHaveBeenCalled();
  });
});
