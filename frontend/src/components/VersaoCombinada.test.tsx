import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../lib/api";
import {
  versaoCombinadaApi,
  type ConferenciaDeVersao,
  type NovidadesDeVersao,
} from "../lib/versaoCombinadaApi";
import { Compartilhamento } from "./Compartilhamento";
import { servidorApi } from "../lib/servidorApi";
import { VersaoCombinada } from "./VersaoCombinada";

const igual: ConferenciaDeVersao = {
  ligado: true,
  estado: "igual",
  mensagem: "Este Mac está na versão combinada.",
  local: { manager: "1.0.0", navegador: "145.0.7718.0" },
  combinada: { manager: "1.0.0", navegador: "145.0.7718.0", por: "Mac de casa", quando: "2026-12-01T10:00:00+00:00" },
  pecas: [],
  volta: false,
};

const navegadorDifere: ConferenciaDeVersao = {
  ...igual,
  estado: "difere",
  mensagem: "O navegador deste Mac é o 146.0.7800.1, e o combinado é o 145.0.7718.0.",
  local: { manager: "1.0.0", navegador: "146.0.7800.1" },
  pecas: [
    {
      peca: "navegador",
      local: "146.0.7800.1",
      combinada: "145.0.7718.0",
      acao: "baixar_navegador",
      url: null,
      mensagem: "O navegador deste Mac é o 146.0.7800.1, e o combinado é o 145.0.7718.0.",
    },
  ],
};

const managerDifere: ConferenciaDeVersao = {
  ...igual,
  estado: "difere",
  mensagem: "O Manager deste Mac é o 1.1.0, e o combinado é o 1.0.0.",
  local: { manager: "1.1.0", navegador: "145.0.7718.0" },
  pecas: [
    {
      peca: "manager",
      local: "1.1.0",
      combinada: "1.0.0",
      acao: "baixar_manager",
      url: "https://exemplo.test/versao/v1.0.0",
      mensagem: "O Manager deste Mac é o 1.1.0, e o combinado é o 1.0.0.",
    },
  ],
};

const semNovidades: NovidadesDeVersao = { navegador_novo: null, manager_novo: null, url_do_manager: null };

function abrir(conferencia: ConferenciaDeVersao, novidades: NovidadesDeVersao = semNovidades) {
  const conferir = vi.spyOn(versaoCombinadaApi, "conferir").mockResolvedValue(conferencia);
  vi.spyOn(versaoCombinadaApi, "novidades").mockResolvedValue(novidades);
  const combinar = vi.spyOn(versaoCombinadaApi, "combinar").mockResolvedValue(igual);
  const baixar = vi.spyOn(versaoCombinadaApi, "baixarNavegador").mockResolvedValue(igual);
  const abrirExterno = vi.spyOn(api, "openExternal").mockResolvedValue({ ok: true });
  render(<VersaoCombinada />);
  return { conferir, combinar, baixar, abrirExterno };
}

afterEach(() => vi.restoreAllMocks());

describe("VersaoCombinada", () => {
  it("desligado, não mostra nada", async () => {
    const { conferir } = abrir({ ...igual, ligado: false, estado: "desligado", combinada: null });
    await waitFor(() => expect(conferir).toHaveBeenCalled());
    expect(screen.queryByText("Versão combinada")).toBeNull();
  });

  it("mostra as versões deste Mac e a combinada", async () => {
    abrir(igual);
    expect(await screen.findByText("Este Mac está na versão combinada.")).toBeTruthy();
    expect(screen.getByText("145.0.7718.0", { selector: "dd" })).toBeTruthy();
    expect(screen.getByText(/por Mac de casa/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Baixar a versão combinada" })).toBeNull();
  });

  it("navegador diferente: diz qual peça difere e oferece baixar, só no clique", async () => {
    const { baixar } = abrir(navegadorDifere);
    expect(await screen.findByText(/O navegador deste Mac é o 146/)).toBeTruthy();
    expect(baixar).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Baixar a versão combinada" }));
    await waitFor(() => expect(baixar).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("Este Mac está na versão combinada.")).toBeTruthy();
  });

  it("Manager diferente: oferece abrir a página da versão, sem baixar o navegador", async () => {
    const { abrirExterno, baixar } = abrir(managerDifere);
    fireEvent.click(await screen.findByRole("button", { name: "Baixar o Manager combinado" }));
    expect(abrirExterno).toHaveBeenCalledWith("https://exemplo.test/versao/v1.0.0");
    expect(baixar).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Baixar a versão combinada" })).toBeNull();
  });

  it("Combinar esta versão grava sem pedir confirmação quando não volta atrás", async () => {
    const { combinar } = abrir(igual);
    fireEvent.click(await screen.findByRole("button", { name: "Combinar esta versão" }));
    await waitFor(() => expect(combinar).toHaveBeenCalledWith(false));
  });

  it("voltar para uma versão anterior avisa e só grava depois de confirmar", async () => {
    const { combinar } = abrir({ ...navegadorDifere, volta: true });
    fireEvent.click(await screen.findByRole("button", { name: "Combinar esta versão" }));
    expect(combinar).not.toHaveBeenCalled();
    expect(screen.getByRole("alert").textContent).toContain("podem não abrir na antiga");
    fireEvent.click(screen.getByRole("button", { name: "Combinar mesmo assim" }));
    await waitFor(() => expect(combinar).toHaveBeenCalledWith(true));
  });

  it("cancelar a volta não grava nada", async () => {
    const { combinar } = abrir({ ...navegadorDifere, volta: true });
    fireEvent.click(await screen.findByRole("button", { name: "Combinar esta versão" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(combinar).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Combinar mesmo assim" })).toBeNull();
  });

  it("sem chave Pro, diz que a versão exata depende dela e não deixa combinar", async () => {
    abrir({
      ...igual,
      estado: "sem_chave",
      mensagem: "A versão exata do navegador depende da chave Pro. Coloque a chave em Configurações › Software › Este Mac e tente de novo.",
      local: { manager: "1.0.0", navegador: null },
    });
    expect(await screen.findByText(/depende da chave Pro/)).toBeTruthy();
    expect(screen.getByText("nenhum baixado")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Combinar esta versão" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("avisa de navegador novo e de Manager novo sem baixar nada", async () => {
    const { baixar, combinar, abrirExterno } = abrir(igual, {
      navegador_novo: "146.0.7800.1",
      manager_novo: "1.2.0",
      url_do_manager: "https://exemplo.test/versao/v1.2.0",
    });
    expect(await screen.findByText(/navegador novo do CloakBrowser \(146.0.7800.1\)/)).toBeTruthy();
    expect(screen.getByText(/Manager novo \(1.2.0\)/)).toBeTruthy();
    expect(baixar).not.toHaveBeenCalled();
    expect(combinar).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Ver a versão no GitHub" }));
    expect(abrirExterno).toHaveBeenCalledWith("https://exemplo.test/versao/v1.2.0");
  });

  it("avisa quando o navegador combinado ficou mais de 30 dias atrás do mais novo", async () => {
    abrir(igual, {
      ...semNovidades,
      navegador_novo: "146.0.7800.1",
      navegador_atrasado: {
        combinada: "145.0.7718.0",
        ultimo: "146.0.7800.1",
        dias: 34,
        aviso: true,
        este_mac_tem_o_novo: true,
      },
    });
    const aviso = await screen.findByText(/há 34 dias atrás do mais novo/);
    expect(aviso.textContent).toContain("Combinar esta versão");
    expect(screen.getByRole("button", { name: "Combinar esta versão" })).toBeTruthy();
  });

  it("antes dos 30 dias não avisa de navegador velho", async () => {
    abrir(igual, {
      ...semNovidades,
      navegador_atrasado: {
        combinada: "145.0.7718.0",
        ultimo: "146.0.7800.1",
        dias: 5,
        aviso: false,
        este_mac_tem_o_novo: false,
      },
    });
    await screen.findByText("Este Mac está na versão combinada.");
    expect(screen.queryByText(/atrás do mais novo/)).toBeNull();
  });

  it("mostra o erro em português quando o servidor recusa", async () => {
    const { combinar } = abrir(igual);
    combinar.mockRejectedValue(new Error("Não consegui falar com o servidor."));
    fireEvent.click(await screen.findByRole("button", { name: "Combinar esta versão" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Não consegui falar com o servidor.");
  });
});

describe("opção de compartilhamento neste Mac", () => {
  it("vem desligada e a escolha é guardada", async () => {
    vi.spyOn(servidorApi, "ler").mockResolvedValue({ endereco: "", conta: "" });
    vi.spyOn(versaoCombinadaApi, "lerOpcao").mockResolvedValue({ ligado: false });
    const gravar = vi.spyOn(versaoCombinadaApi, "gravarOpcao").mockResolvedValue({ ligado: true });
    const conferir = vi
      .spyOn(versaoCombinadaApi, "conferir")
      .mockResolvedValue({ ...igual, estado: "desligado", ligado: false });
    vi.spyOn(versaoCombinadaApi, "novidades").mockResolvedValue(semNovidades);
    render(<Compartilhamento permiteTailscale />);

    const caixa = (await screen.findByLabelText("Usar o compartilhamento neste Mac")) as HTMLInputElement;
    expect(caixa.checked).toBe(false);
    fireEvent.click(caixa);
    await waitFor(() => expect(gravar).toHaveBeenCalledWith(true));
    await waitFor(() => expect(caixa.checked).toBe(true));
    await waitFor(() => expect(conferir).toHaveBeenCalledTimes(2));
  });
});
