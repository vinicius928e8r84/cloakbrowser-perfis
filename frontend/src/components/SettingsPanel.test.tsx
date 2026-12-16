import { simularGrupos } from "../lib/gruposDeTeste";
import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api, type ManagerSettings } from "../lib/api";
import { VERSAO_DO_MANAGER } from "../lib/versao";
import { iaApi } from "../lib/iaApi";
import { listasApi } from "../lib/listasApi";
import { servidorApi } from "../lib/servidorApi";
import { MembrosPorGrupo } from "./MembrosPorGrupo";
import { readGroups } from "../lib/localGroups";
import { ProxiesEvomi } from "./ProxiesEvomi";
import { SettingsPanel } from "./SettingsPanel";

const settings: ManagerSettings = {
  license_key_set: true,
  license_key_masked: "cb_ba…63aa",
  mac_name: "Mac do escritório",
  mac_name_default: "Mac do computador",
  data_dir: "/dados/de/teste",
};

const status = { tier: "free" } as never;

function open(overrides: Partial<ManagerSettings> = {}, abrirSoftware = true, permiteTailscale = false) {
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
  const view = render(<SettingsPanel onClose={onClose} onSaved={onSaved} permiteTailscale={permiteTailscale} />);
  if (abrirSoftware) fireEvent.click(screen.getByRole("button", { name: "Software" }));
  return { update, onClose, onSaved, ...view };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
  localStorage.clear();
  sessionStorage.clear();
});

describe("SettingsPanel", () => {
  it("abre em Usuário novamente depois de fechar em Software", () => {
    const view = open({}, false);
    expect(screen.getByRole("button", { name: "Usuário" })).toHaveAttribute("aria-current", "page");
    fireEvent.click(screen.getByRole("button", { name: "Software" }));
    view.unmount();
    open({}, false);
    expect(screen.getByRole("button", { name: "Usuário" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("heading", { name: "Usuário" })).toBeVisible();
  });

  it("mostra nome, licença e pasta de dados ao escolher Software", async () => {
    open();
    expect(await screen.findByDisplayValue("Mac do escritório")).toBeTruthy();
    expect(screen.getByLabelText("Licença do CloakBrowser")).toBeTruthy();
    expect(screen.getByText("/dados/de/teste")).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Software" }).getAttribute("aria-current"),
    ).toBe("page");
  });

  it("mostra a versão do Manager em Sistema", async () => {
    open();
    await screen.findByDisplayValue("Mac do escritório");
    expect(screen.getByText(/Versão/)).toBeTruthy();
    expect(screen.getByText(VERSAO_DO_MANAGER)).toBeTruthy();
  });

  it("o menu troca as seções", async () => {
    open();
    await screen.findByDisplayValue("Mac do escritório");

    const menu = within(screen.getByRole("navigation", { name: "Seções das configurações" }));
    const software = menu.getByRole("button", { name: "Software" });
    expect(menu.getByRole("button", { name: "Usuário" }).nextElementSibling).toBe(software);
    fireEvent.click(software);

    const esteMac = screen.getByRole("region", { name: "Este Mac" });
    const sistema = screen.getByRole("region", { name: "Sistema" });
    const armazenamento = screen.getByRole("region", { name: "Armazenamento" });
    expect(menu.queryByRole("button", { name: "Este Mac" })).toBeNull();
    expect(esteMac.nextElementSibling).toBe(sistema);
    expect(sistema.nextElementSibling).toBe(armazenamento);
    expect(within(sistema).getByText(VERSAO_DO_MANAGER)).toBeVisible();
    expect(screen.queryByRole("region", { name: "Compartilhamento" })).toBeNull();
    expect(servidorApi.ler).not.toHaveBeenCalled();
    expect(within(esteMac).getByLabelText("Nome do computador")).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Aquecimento" }));
    expect(screen.getByRole("heading", { name: "Aquecimento" })).toBeTruthy();
    expect(screen.getByText("igual nos dois Macs")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Remover chave" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Software" }));
    expect(screen.getByDisplayValue("Mac do escritório")).toBeTruthy();
  });

  it("simula o download e a reinstalação só com a atualização automática ligada", async () => {
    vi.stubEnv("VITE_PREVIA_ATUALIZACAO", "1");
    open({}, false);
    fireEvent.click(screen.getByRole("button", { name: "Software" }));
    const botao = { name: "Baixar e reinstalar" };
    const controle = within(screen.getByRole("region", { name: "Sistema" }))
      .getByRole("switch", { name: "Atualização automática" });
    expect(screen.queryByRole("button", botao)).toBeNull();
    fireEvent.click(controle);
    expect(screen.getByRole("button", botao)).toBeVisible();
    fireEvent.click(controle);
    expect(screen.queryByRole("button", botao)).toBeNull();
    fireEvent.click(controle);
    vi.useFakeTimers();
    try {
      fireEvent.click(screen.getByRole("button", botao));
      expect(screen.getByText("Baixando a nova versão…")).toBeVisible();
      await act(() => vi.advanceTimersByTimeAsync(1100));
      expect(screen.getByText("Reinstalando o Clocap Browser…")).toBeVisible();
      await act(() => vi.advanceTimersByTimeAsync(1100));
      expect(screen.getByText("Atualização simulada concluída.")).toBeVisible();
      expect(screen.getByText("1.1.0")).toBeVisible();
    } finally {
      vi.useRealTimers();
    }
  });

  it("mostra HTTPS e Tailscale para a conta Admin", async () => {
    open({}, false, true);
    fireEvent.click(screen.getByRole("button", { name: "Software" }));
    const secao = within(screen.getByRole("region", { name: "Compartilhamento" }));
    expect(screen.getByRole("region", { name: "Armazenamento" }).nextElementSibling)
      .toBe(screen.getByRole("region", { name: "Compartilhamento" }));
    expect(secao.getByText("Servidor HTTPS")).toBeVisible();
    expect(secao.getByRole("heading", { name: "Tailscale" })).toBeVisible();
    expect(secao.getByRole("switch", { name: "Usar o compartilhamento neste Mac" })).toBeVisible();
    await screen.findByDisplayValue("Mac do escritório");
    const configurar = secao.getByRole("button", { name: "Configurar" });
    expect(configurar).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(configurar);
    expect(secao.getByRole("button", { name: "Recolher" })).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(screen.getByRole("button", { name: "Aquecimento" }));
    fireEvent.click(screen.getByRole("button", { name: "Software" }));
    expect(await screen.findByRole("button", { name: "Configurar" })).toHaveAttribute("aria-expanded", "false");
  });

  it("mostra Software e Faturamento logo abaixo de Usuário e mantém as APIs em configurações", async () => {
    vi.spyOn(iaApi, "ler").mockResolvedValue({ chave_guardada: false });
    open();
    await screen.findByDisplayValue("Mac do escritório");
    const menu = within(screen.getByRole("navigation", { name: "Seções das configurações" }));
    expect(menu.getAllByRole("button").map((button) => button.textContent))
      .toEqual(["Usuário", "Software", "Faturamento", "Amigos", "APIs", "Modelos", "Aquecimento"]);

    expect(menu.queryByRole("button", { name: "Grupos" })).toBeNull();
    fireEvent.click(menu.getByRole("button", { name: "Usuário" }));
    expect(screen.getByRole("heading", { name: "Usuário" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "Cadastrar usuário" })).toBeNull();
    fireEvent.click(menu.getByRole("button", { name: "APIs" }));
    expect(await screen.findByText("Claude")).toBeVisible();
    for (const name of ["da OpenAI", "da Evomi", "da DeepSeek", "do Claude"]) {
      fireEvent.click(screen.getByRole("button", { name: "Gerenciar chave de " + name.split(" ")[1] }));
      expect(screen.getByLabelText(`Chave de API ${name}`)).toHaveAttribute("type", "password");
    }
    fireEvent.click(menu.getByRole("button", { name: "Modelos" }));
    expect(screen.getByRole("heading", { name: "Modelos" })).toBeTruthy();
  });

  it("abre a documentação e gera um token na seção Cloud API", async () => {
    const fetcher = vi.spyOn(globalThis, "fetch").mockImplementation(async url =>
      Response.json(url === "/api/publica/token" ? { token: "valor-de-teste" } : { chave_guardada: false }));
    open();
    fireEvent.click(screen.getByRole("button", { name: "APIs" }));
    expect(screen.queryByRole("heading", { name: "Conexões" })).toBeNull();
    const cloud = within(screen.getByRole("region", { name: "Cloud API" }));
    expect(cloud.getByRole("link", { name: "Ver documentação" })).toHaveAttribute("href", "/documentacao/cloud-api");
    fireEvent.click(cloud.getByRole("button", { name: "Gerar token API" }));
    const modal = within(await screen.findByRole("dialog", { name: "Token da Cloud API" }));
    expect(modal.getByLabelText("Token API")).toHaveValue("valor-de-teste");
    expect(fetcher).toHaveBeenCalledWith("/api/publica/token", expect.objectContaining({ method: "POST" }));
    const escrever = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error());
    vi.stubGlobal("navigator", Object.create(navigator, { clipboard: { value: { writeText: escrever } } }));
    try {
      fireEvent.click(modal.getByRole("button", { name: "Copiar token" }));
      expect(await modal.findByText("Token copiado.")).toBeVisible();
      expect(escrever).toHaveBeenCalledWith("valor-de-teste");
      fireEvent.click(modal.getByRole("button", { name: "Copiar token" }));
      expect(await modal.findByText("Selecione o token e copie manualmente.")).toBeVisible();
      expect(modal.getByLabelText("Token API")).toHaveAttribute("type", "text");
    } finally {
      vi.unstubAllGlobals();
    }
    fireEvent.click(modal.getByRole("button", { name: "Fechar" }));
    expect(screen.queryByLabelText("Token API")).toBeNull();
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
    render(<ProxiesEvomi habilitado />);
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
    await simularGrupos();
    render(<MembrosPorGrupo pessoas={[]} local={readGroups()} fechar={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Grupos e contatos" }));
    fireEvent.click(screen.getByRole("button", { name: "Cadastrar usuário" }));
    fireEvent.change(screen.getByLabelText("Nome"), { target: { value: "Pessoa de teste" } });
    fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "pessoa@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar usuário" }));

    await waitFor(() => expect(screen.queryByRole("button", { name: "Salvar usuário" })).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: "Novo grupo" }));
    fireEvent.change(screen.getByLabelText("Nome do grupo"), { target: { value: "Equipe de teste" } });
    fireEvent.change(screen.getByLabelText("Nome da primeira pasta"), { target: { value: "Principal" } });
    fireEvent.click(screen.getByRole("checkbox", { name: /pessoa@example.com/ }));
    fireEvent.click(screen.getByRole("button", { name: "Criar grupo" }));

    await screen.findByText("Grupo criado.");
    fireEvent.click(screen.getByRole("button", { name: "Editar Pessoa de teste" }));
    fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "novo@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar usuário" }));

    await waitFor(() => expect(screen.queryByRole("button", { name: "Salvar usuário" })).toBeNull());
    const editGroup = screen.getByRole("button", { name: "Editar membros de Equipe de teste" });
    fireEvent.click(editGroup);
    const member = screen.getByRole("checkbox", { name: /novo@example.com/ });
    expect(member).toBeChecked();
    fireEvent.click(member);
    fireEvent.click(screen.getByRole("button", { name: "Salvar membros" }));
    await screen.findByText("Membros atualizados.");
    fireEvent.click(editGroup);
    expect(screen.getByRole("checkbox", { name: /novo@example.com/ })).not.toBeChecked();
  });

  it("guarda o que foi digitado ao trocar de seção", async () => {
    open();
    const input = await screen.findByLabelText("Nome do computador");
    fireEvent.change(input, { target: { value: "Mac de casa" } });
    fireEvent.click(screen.getByRole("button", { name: "Aquecimento" }));
    fireEvent.click(screen.getByRole("button", { name: "Software" }));
    expect(screen.getByDisplayValue("Mac de casa")).toBeTruthy();
  });

  it("salva o nome novo", async () => {
    const { update, onSaved, onClose } = open();
    const input = await screen.findByLabelText("Nome do computador");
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
    const key = await screen.findByLabelText("Licença do CloakBrowser");
    expect(key.getAttribute("placeholder")).toContain("cb_ba…63aa");
    fireEvent.change(key, { target: { value: " cb_nova " } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({ license_key: "cb_nova" }),
    );

    fireEvent.click(screen.getByRole("button", { name: "Gerenciar" }));
    fireEvent.click(screen.getByRole("button", { name: "Remover chave" }));
    expect(update).not.toHaveBeenCalledWith({ license_key: "" });
    fireEvent.click(screen.getByRole("button", { name: "Remover" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith({ license_key: "" }));
  });

  it("mostra o erro em português quando o nome é recusado", async () => {
    const { update, onClose } = open();
    update.mockRejectedValue(new Error("O nome do Mac não pode passar de 60 caracteres."));
    const input = await screen.findByLabelText("Nome do computador");
    fireEvent.change(input, { target: { value: "Mac de casa" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText(/não pode passar de 60/)).toBeTruthy();
    expect(onClose).not.toHaveBeenCalled();
  });
});
