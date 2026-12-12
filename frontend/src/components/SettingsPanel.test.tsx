import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, type ManagerSettings } from "../lib/api";
import { iaApi } from "../lib/iaApi";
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

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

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

  it("mostra Usuário, Grupos e APIs antes de Este Mac", async () => {
    vi.spyOn(iaApi, "ler").mockResolvedValue({ chave_guardada: false });
    open();
    await screen.findByDisplayValue("Mac do escritório");
    const menu = within(screen.getByRole("navigation", { name: "Seções das configurações" }));
    expect(menu.getAllByRole("button").slice(0, 5).map((button) => button.textContent))
      .toEqual(["Usuário", "Grupos", "APIs", "Modelos", "Este Mac"]);

    fireEvent.click(menu.getByRole("button", { name: "Usuário" }));
    expect(screen.getByRole("heading", { name: "Usuário" })).toBeTruthy();

    fireEvent.click(menu.getByRole("button", { name: "Grupos" }));
    expect(screen.getByText("Geral")).toBeTruthy();

    fireEvent.click(menu.getByRole("button", { name: "APIs" }));
    expect(await screen.findByText("Nenhuma chave guardada.")).toBeTruthy();
    for (const name of ["da OpenAI", "da Evomi", "da DeepSeek", "do Claude"]) {
      expect(screen.getByLabelText(`Chave de API ${name}`)).toHaveAttribute("type", "password");
    }
    fireEvent.click(menu.getByRole("button", { name: "Modelos" }));
    expect(screen.getByRole("heading", { name: "Modelos" })).toBeTruthy();
  });

  it("consulta e puxa proxies da Evomi sem exibir as senhas", async () => {
    vi.spyOn(iaApi, "ler").mockResolvedValue({ chave_guardada: false });
    const fetcher = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, options) => {
      if (url === "/api/credenciais/evomi/proxies") {
        return Response.json(options?.method === "POST"
          ? { proxies: ["http://pessoa:senha-ficticia@example.com:1000"] }
          : [{ produto: "rpc", saldo_mb: 125 }]);
      }
      return Response.json({ chave_guardada: url === "/api/credenciais/evomi" });
    });
    open();
    await screen.findByDisplayValue("Mac do escritório");
    fireEvent.click(screen.getByRole("button", { name: "APIs" }));
    const consultar = screen.getByRole("button", { name: "Consultar proxies" });
    await waitFor(() => expect(consultar).toBeEnabled());
    fireEvent.click(consultar);
    expect(await screen.findByText("Saldo de tráfego 125 MB")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Puxar proxies" }));
    expect(await screen.findByRole("button", { name: "Copiar proxies" })).toBeEnabled();
    expect(screen.queryByText(/senha-ficticia/)).toBeNull();
    expect(fetcher).toHaveBeenCalledWith("/api/credenciais/evomi/proxies", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ produto: "rpc", protocolo: "http", quantidade: 1 }),
    }));
  });

  it("cadastra usuários e mantém a associação ao trocar o e-mail", async () => {
    open();
    await screen.findByDisplayValue("Mac do escritório");
    fireEvent.click(screen.getByRole("button", { name: "Usuário" }));
    fireEvent.click(screen.getByRole("button", { name: "Cadastrar usuário" }));
    fireEvent.change(screen.getByLabelText("Nome"), { target: { value: "Pessoa de teste" } });
    fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "pessoa@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar usuário" }));

    fireEvent.click(screen.getByRole("button", { name: "Grupos" }));
    fireEvent.click(screen.getByRole("button", { name: "Novo grupo" }));
    fireEvent.change(screen.getByLabelText("Nome do grupo"), { target: { value: "Equipe de teste" } });
    fireEvent.click(screen.getByRole("checkbox", { name: /pessoa@example.com/ }));
    fireEvent.click(screen.getByRole("button", { name: "Criar grupo" }));

    fireEvent.click(screen.getByRole("button", { name: "Usuário" }));
    fireEvent.click(screen.getByRole("button", { name: "Editar Pessoa de teste" }));
    fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "novo@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar usuário" }));

    fireEvent.click(screen.getByRole("button", { name: "Grupos" }));
    const editGroup = screen.getByRole("button", { name: "Editar membros de Equipe de teste" });
    fireEvent.click(editGroup);
    const member = screen.getByRole("checkbox", { name: /novo@example.com/ });
    expect(member).toBeChecked();
    fireEvent.click(member);
    fireEvent.click(screen.getByRole("button", { name: "Salvar membros" }));
    fireEvent.click(editGroup);
    expect(screen.getByRole("checkbox", { name: /novo@example.com/ })).not.toBeChecked();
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
