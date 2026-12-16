import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";
import { listasApi, type ListasComuns } from "../lib/listasApi";
import { abrir, resposta } from "./apoioDasListas";

afterEach(() => vi.restoreAllMocks());

const dele: ListasComuns = {
  geral: {
    sites: [
      { texto: "wikipedia.org", tipo: "referência" },
      { texto: "bbc.com/news", tipo: "notícias" },
    ],
    buscas: [],
  },
  br: {
    sites: [
      { texto: "g1.globo.com", tipo: "notícias" },
      { texto: "uol.com.br", tipo: "notícias" },
    ],
    buscas: [],
  },
};

async function salvarSobreTelaVelha() {
  const aberto = abrir();
  aberto.salvar.mockRejectedValue(new ApiError(409, "texto do servidor"));
  const hora = new Date(2026, 10, 27, 10, 5).toISOString();
  await screen.findByDisplayValue("wikipedia.org");
  vi.mocked(listasApi.ler).mockResolvedValue(
    resposta({ versao: 4, mac: "Mac do escritório", quando: hora, listas: dele }),
  );
  fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
  fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));
  fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
  return aberto;
}

describe("Aviso de que o outro Mac salvou antes", () => {
  it("diz quem salvou e a que horas e lista as mudanças de quem editava", async () => {
    await salvarSobreTelaVelha();

    const aviso = await screen.findByRole("alert");
    expect(aviso.textContent).toContain("Mac do escritório mudou as listas às 10:05 enquanto você editava.");
    expect(aviso.textContent).toContain("Suas mudanças continuam aqui embaixo; recarregue e faça de novo.");
    expect(within(aviso).getByText("− Geral (inglês) · site “bbc.com/news” (notícias)")).toBeTruthy();
    expect(screen.queryByDisplayValue("bbc.com/news")).toBeNull();
    expect(screen.getByText("1 mudança não salva")).toBeTruthy();
  });

  it("Recarregar traz a versão do outro e deixa a lista das suas mudanças à vista até Pronto, já refiz", async () => {
    await salvarSobreTelaVelha();
    const aviso = await screen.findByRole("alert");

    fireEvent.click(within(aviso).getByRole("button", { name: "Recarregar" }));

    await waitFor(() => expect(screen.getByDisplayValue("bbc.com/news")).toBeTruthy());
    const depois = screen.getByRole("alert");
    expect(depois.textContent).toContain(
      "Já está na tela a versão de Mac do escritório. Refaça à mão as suas mudanças:",
    );
    expect(within(depois).getByText("− Geral (inglês) · site “bbc.com/news” (notícias)")).toBeTruthy();
    expect(screen.getByText("Nada a salvar")).toBeTruthy();
    expect(screen.getByText("Última mudança: Mac do escritório, 27/11 às 10:05")).toBeTruthy();

    fireEvent.click(within(depois).getByRole("button", { name: "Pronto, já refiz" }));

    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("salvar de novo depois de refazer tira o aviso", async () => {
    const { salvar } = await salvarSobreTelaVelha();
    fireEvent.click(within(await screen.findByRole("alert")).getByRole("button", { name: "Recarregar" }));
    await waitFor(() => expect(screen.getByDisplayValue("bbc.com/news")).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));
    salvar.mockImplementation(async (_versao, novas) => resposta({ versao: 5, listas: novas }));

    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));

    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(salvar).toHaveBeenLastCalledWith(4, expect.anything());
  });

  it("Ver o que ele mudou abre as versões anteriores", async () => {
    await salvarSobreTelaVelha();
    const aviso = await screen.findByRole("alert");

    fireEvent.click(within(aviso).getByRole("button", { name: "Ver o que ele mudou" }));

    expect(await screen.findByRole("complementary", { name: "Versões anteriores" })).toBeTruthy();
  });

  it("quando é outro Mac salvando agora, só repete a mensagem do servidor", async () => {
    const { salvar } = abrir();
    salvar.mockRejectedValue(new ApiError(409, "Outro Mac está salvando as listas agora."));
    await screen.findByDisplayValue("wikipedia.org");
    fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));

    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));

    const aviso = await screen.findByRole("alert");
    expect(aviso.textContent).toBe("Outro Mac está salvando as listas agora.");
    expect(within(aviso).queryByRole("button")).toBeNull();
  });
});
