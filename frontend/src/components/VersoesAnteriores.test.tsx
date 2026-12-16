import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";
import type { ListasComuns } from "../lib/listasApi";
import { abrir, mudanca, resposta, versoes } from "./apoioDasListas";

afterEach(() => vi.restoreAllMocks());

async function abrirOPainel(inicial = resposta()) {
  const gancho = abrir(inicial);
  await screen.findByDisplayValue("wikipedia.org");
  fireEvent.click(screen.getByRole("button", { name: "Versões anteriores" }));
  const painel = await screen.findByRole("complementary", { name: "Versões anteriores" });
  return { ...gancho, painel };
}

function cartao(painel: HTMLElement, numero: number) {
  return within(painel).getByRole("listitem", { name: `Versão ${numero}` });
}

function pedirParaVoltar(painel: HTMLElement, numero: number) {
  fireEvent.click(within(cartao(painel, numero)).getByRole("button", { name: "Restaurar" }));
}

describe("Versões anteriores", () => {
  it("abre num painel do lado com a mais nova primeiro, número, data, Mac e o que mudou", async () => {
    const { lista, painel } = await abrirOPainel();

    expect(lista).toHaveBeenCalledTimes(1);
    const cartoes = within(painel).getAllByRole("listitem", { name: /^Versão \d/ });
    expect(cartoes.map((c) => c.getAttribute("aria-label"))).toEqual(["Versão 3", "Versão 2", "Versão 1"]);
    expect(within(cartoes[0]!).getByText("26/11 às 14:10 · Mac de casa")).toBeTruthy();
    expect(within(cartoes[0]!).getByText("a atual")).toBeTruthy();
    expect(
      within(cartoes[0]!).getByText("+ Brasil · busca “farmácia aberta agora” (serviços públicos, com cidade)"),
    ).toBeTruthy();
    expect(within(cartoes[1]!).getByText("25/11 às 16:40 · Mac do escritório")).toBeTruthy();
    expect(within(cartoes[1]!).getByText("− Brasil · site “uol.com.br” (notícias)")).toBeTruthy();
    expect(within(cartoes[1]!).getByText("+ Itália · lista nova")).toBeTruthy();
    expect(within(cartoes[1]!).queryByText("a atual")).toBeNull();
    expect(within(cartoes[2]!).getByText("Primeira versão, com as sugestões do Manager")).toBeTruthy();
  });

  it("a atual não tem Voltar a esta; as outras têm", async () => {
    const { painel } = await abrirOPainel();

    expect(within(painel).getAllByRole("button", { name: "Restaurar" })).toHaveLength(2);
    expect(within(cartao(painel, 3)).queryByRole("button")).toBeNull();
  });

  it("Voltar a esta pede confirmação e só então grava uma versão nova igual", async () => {
    const { voltar, painel } = await abrirOPainel();
    const antiga: ListasComuns = { geral: { sites: [{ texto: "uol.com.br", tipo: "notícias" }], buscas: [] } };
    voltar.mockResolvedValue(resposta({ versao: 4, listas: antiga }));

    pedirParaVoltar(painel, 2);

    const confirmacao = within(painel).getByRole("alertdialog");
    expect(confirmacao.textContent).toContain("Voltar à versão 2?");
    expect(confirmacao.textContent).toContain("isso é gravado como uma versão nova");
    expect(confirmacao.textContent).toContain("A versão de agora continua guardada");
    expect(voltar).not.toHaveBeenCalled();

    fireEvent.click(within(confirmacao).getByRole("button", { name: "Restaurar" }));

    await waitFor(() => expect(screen.getByDisplayValue("uol.com.br")).toBeTruthy());
    expect(voltar).toHaveBeenCalledWith(2, 3);
    expect(screen.getByText("Voltou à versão 2. Isso virou a versão 4.")).toBeTruthy();
    expect(screen.getByText("Nada a salvar")).toBeTruthy();
    expect(screen.queryByDisplayValue("wikipedia.org")).toBeNull();
  });

  it("cancelar a confirmação não grava nada", async () => {
    const { voltar, painel } = await abrirOPainel();
    pedirParaVoltar(painel, 1);

    fireEvent.click(within(within(painel).getByRole("alertdialog")).getByRole("button", { name: "Cancelar" }));

    expect(within(painel).queryByRole("alertdialog")).toBeNull();
    expect(voltar).not.toHaveBeenCalled();
  });

  it("avisa na confirmação que a mudança não salva da tela se perde", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");
    fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));
    fireEvent.click(screen.getByRole("button", { name: "Versões anteriores" }));
    const painel = await screen.findByRole("complementary", { name: "Versões anteriores" });

    pedirParaVoltar(painel, 2);

    expect(within(painel).getByRole("alertdialog").textContent).toContain(
      "A mudança não salva que está na tela será descartada.",
    );
  });

  it("se o outro Mac salvou no meio, mostra o aviso do servidor e atualiza a lista", async () => {
    const { voltar, lista, painel } = await abrirOPainel();
    voltar.mockRejectedValue(new ApiError(409, "Mac do escritório mudou as listas às 10:05 enquanto você editava."));
    pedirParaVoltar(painel, 2);

    fireEvent.click(within(within(painel).getByRole("alertdialog")).getByRole("button", { name: "Restaurar" }));

    expect((await within(painel).findByRole("alert")).textContent).toContain(
      "Mac do escritório mudou as listas às 10:05",
    );
    await waitFor(() => expect(lista).toHaveBeenCalledTimes(2));
  });

  it("mostra só as primeiras linhas de uma versão grande e diz quantas faltam", async () => {
    const muitas = Array.from({ length: 9 }, (_, i) => mudanca({ texto: `site${i}.com`, tipo: "notícias" }));
    const gancho = abrir();
    gancho.lista.mockResolvedValue({ versoes: [{ ...versoes[1]!, atual: true, mudancas: muitas }] });
    await screen.findByDisplayValue("wikipedia.org");

    fireEvent.click(screen.getByRole("button", { name: "Versões anteriores" }));

    const painel = await screen.findByRole("complementary", { name: "Versões anteriores" });
    expect(within(painel).getByText("+ Geral (inglês) · site “site5.com” (notícias)")).toBeTruthy();
    expect(within(painel).queryByText("+ Geral (inglês) · site “site6.com” (notícias)")).toBeNull();
    expect(within(painel).getByText("…e mais 3 mudanças")).toBeTruthy();
  });

  it("fecha o painel pelo X", async () => {
    const { painel } = await abrirOPainel();

    fireEvent.click(within(painel.parentElement!).getByRole("button", { name: "Fechar" }));

    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it("sem servidor o botão Versões anteriores não aparece", async () => {
    abrir(resposta({ estado: "sem_servidor", somente_leitura: true, mensagem: "Sem servidor." }));
    await screen.findByText("Sem servidor.");
    expect(screen.queryByRole("button", { name: "Versões anteriores" })).toBeNull();
  });

  it("mostra a mensagem quando as versões não carregam", async () => {
    const { lista } = abrir();
    lista.mockRejectedValue(new ApiError(502, "Não consegui falar com o servidor, então não consegui mostrar."));
    await screen.findByDisplayValue("wikipedia.org");

    fireEvent.click(screen.getByRole("button", { name: "Versões anteriores" }));

    expect((await screen.findByRole("alert")).textContent).toContain("Não consegui falar com o servidor");
  });
});
