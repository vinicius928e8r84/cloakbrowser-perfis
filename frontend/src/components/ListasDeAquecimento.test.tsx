import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";
import {
  listasApi,
  type ListasComuns,
  type RespostaDasListas,
} from "../lib/listasApi";
import { loteApi } from "../lib/loteApi";
import { ListasDeAquecimento } from "./ListasDeAquecimento";

const listas: ListasComuns = {
  geral: {
    sites: [
      { texto: "wikipedia.org", tipo: "referência" },
      { texto: "bbc.com/news", tipo: "notícias" },
    ],
    buscas: [{ texto: "weather tomorrow", tipo: "clima e mapas", com_cidade: true }],
  },
  br: {
    sites: [{ texto: "g1.globo.com", tipo: "notícias" }],
    buscas: [
      { texto: "receita de bolo", tipo: "receitas e casa", com_cidade: false },
      { texto: "tabela do brasileirão", tipo: "esportes", com_cidade: false },
    ],
  },
};

function resposta(extra: Partial<RespostaDasListas> = {}): RespostaDasListas {
  return {
    estado: "ok",
    mensagem: "",
    somente_leitura: false,
    versao: 3,
    mac: "Mac de casa",
    quando: "2026-11-26T14:10:00",
    copiada_em: null,
    listas,
    ...extra,
  };
}

function abrir(inicial: RespostaDasListas = resposta()) {
  vi.spyOn(listasApi, "ler").mockResolvedValue(inicial);
  const salvar = vi.spyOn(listasApi, "salvar");
  render(<ListasDeAquecimento />);
  return { salvar };
}

afterEach(() => vi.restoreAllMocks());

describe("ListasDeAquecimento", () => {
  it("mostra os países com sites · buscas e a última mudança", async () => {
    abrir();
    expect(await screen.findByText("Última mudança: Mac de casa, 26/11 às 14:10")).toBeTruthy();
    expect(screen.getByText("igual nos dois Macs")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Brasil/ }).textContent).toContain("1 · 2");
    expect(screen.getByRole("button", { name: /Geral \(inglês\)/ }).textContent).toContain("2 · 1");
    expect(screen.getByText("sites · buscas")).toBeTruthy();
    expect(screen.getByText("Nada a salvar")).toBeTruthy();
  });

  it("troca de país e de aba, e filtra pelo que se procura e pelo tipo", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");

    fireEvent.change(screen.getByLabelText("Procurar na lista"), { target: { value: "bbc" } });
    expect(screen.queryByDisplayValue("wikipedia.org")).toBeNull();
    expect(screen.getByDisplayValue("bbc.com/news")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Procurar na lista"), { target: { value: "" } });

    fireEvent.click(screen.getByRole("button", { name: /^referência 1$/ }));
    expect(screen.getByDisplayValue("wikipedia.org")).toBeTruthy();
    expect(screen.queryByDisplayValue("bbc.com/news")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Brasil/ }));
    fireEvent.click(screen.getByRole("tab", { name: "Buscas (2)" }));
    expect(screen.getByDisplayValue("receita de bolo")).toBeTruthy();
    expect(screen.getByDisplayValue("tabela do brasileirão")).toBeTruthy();
  });

  it("adiciona um item com tipo, destaca o novo e conta a mudança", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");

    fireEvent.change(screen.getByLabelText("Novo site, por exemplo uol.com.br"), {
      target: { value: "  uol.com.br " },
    });
    fireEvent.change(screen.getByLabelText("Tipo do novo item"), { target: { value: "notícias" } });
    fireEvent.click(screen.getByRole("button", { name: "Adicionar" }));

    const linha = screen.getByDisplayValue("uol.com.br").closest("tr");
    expect(linha?.getAttribute("data-novo")).toBe("sim");
    expect(screen.getByDisplayValue("wikipedia.org").closest("tr")?.getAttribute("data-novo")).toBeNull();
    expect(screen.getByText("1 mudança não salva")).toBeTruthy();
  });

  it("não deixa adicionar um item que já está na lista", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");
    fireEvent.change(screen.getByLabelText("Novo site, por exemplo uol.com.br"), {
      target: { value: "Wikipedia.org" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Adicionar" }));
    expect(screen.getByRole("alert").textContent).toContain("já está na lista");
    expect(screen.getByText("Nada a salvar")).toBeTruthy();
  });

  it("muda o tipo na própria linha, marca com cidade e tira um item", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");

    fireEvent.change(screen.getByLabelText("Tipo de wikipedia.org"), { target: { value: "vídeo" } });
    fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));
    fireEvent.click(screen.getByRole("tab", { name: "Buscas (1)" }));
    fireEvent.click(screen.getByLabelText("Com cidade: weather tomorrow"));

    expect(screen.queryByDisplayValue("bbc.com/news")).toBeNull();
    expect(screen.getByText("5 mudanças não salvas")).toBeTruthy();
  });

  it("descartar volta ao que estava salvo", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");
    fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));
    expect(screen.getByText("1 mudança não salva")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Descartar" }));

    expect(screen.getByDisplayValue("bbc.com/news")).toBeTruthy();
    expect(screen.getByText("Nada a salvar")).toBeTruthy();
  });

  it("salva mandando a versão em que a tela abriu e passa a mostrar a nova", async () => {
    const { salvar } = abrir();
    salvar.mockImplementation(async (_versao, novas) =>
      resposta({ versao: 4, mac: "Mac de casa", listas: novas }),
    );
    await screen.findByDisplayValue("wikipedia.org");
    fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));

    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));

    await waitFor(() => expect(screen.getByText("Nada a salvar")).toBeTruthy());
    expect(salvar).toHaveBeenCalledTimes(1);
    const [versao, mandadas] = salvar.mock.calls[0];
    expect(versao).toBe(3);
    expect(mandadas.geral.sites.map((s) => s.texto)).toEqual(["wikipedia.org"]);
  });

  it("quando o outro Mac salvou antes, avisa e mantém as mudanças na tela", async () => {
    const { salvar } = abrir();
    const aviso =
      "Mac do escritório mudou as listas às 10:05 enquanto você editava. Suas mudanças continuam aqui embaixo; recarregue e faça de novo.";
    salvar.mockRejectedValue(new ApiError(409, aviso));
    await screen.findByDisplayValue("wikipedia.org");
    fireEvent.click(screen.getByRole("button", { name: "Opções de bbc.com/news" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar da lista" }));

    fireEvent.click(screen.getByRole("button", { name: "Salvar" }));

    expect((await screen.findByRole("alert")).textContent).toBe(aviso);
    expect(screen.queryByDisplayValue("bbc.com/news")).toBeNull();
    expect(screen.getByText("1 mudança não salva")).toBeTruthy();
  });

  it("sem servidor, mostra a última cópia com a data, só para ler, sem poder salvar nem editar", async () => {
    abrir(
      resposta({
        estado: "sem_servidor",
        somente_leitura: true,
        mensagem: "Sem servidor: você está vendo a última cópia que este Mac guardou, só para ler.",
        copiada_em: "2026-11-27T09:30:00",
      }),
    );
    expect(await screen.findByText(/você está vendo a última cópia/)).toBeTruthy();
    expect(screen.getByText("Cópia guardada neste Mac em 27/11 às 09:30")).toBeTruthy();
    expect(screen.getByText("Só para ler")).toBeTruthy();
    expect((screen.getByDisplayValue("wikipedia.org") as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByRole("button", { name: "Salvar" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByRole("button", { name: "+ País" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Adicionar" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Opções de bbc.com/news" })).toBeNull();
  });

  it("sem servidor e sem cópia, só mostra o aviso", async () => {
    abrir(
      resposta({
        estado: "sem_servidor",
        somente_leitura: true,
        mensagem: "Não consegui falar com o servidor e este Mac ainda não guardou uma cópia das listas.",
        listas: null,
        versao: null,
        mac: null,
        quando: null,
      }),
    );
    expect(await screen.findByText(/ainda não guardou uma cópia/)).toBeTruthy();
    expect(screen.queryByLabelText("Procurar na lista")).toBeNull();
  });

  it("+ País cria uma lista vazia que segue usando a geral, com Copiar da lista geral", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");

    fireEvent.click(screen.getByRole("button", { name: "+ País" }));
    fireEvent.change(screen.getByLabelText("País da lista nova"), { target: { value: "it" } });
    fireEvent.click(screen.getByRole("button", { name: "Criar a lista" }));

    expect(screen.getByRole("button", { name: /Itália/ }).textContent).toContain("0 · 0");
    expect(screen.getByText(/seguem usando a geral/)).toBeTruthy();
    expect(screen.getByText("1 mudança não salva")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Copiar da lista geral" }));

    expect(screen.getByDisplayValue("wikipedia.org")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Itália/ }).textContent).toContain("2 · 1");
  });

  it("Tirar a lista deste país pede confirmação, e a geral não sai", async () => {
    abrir();
    await screen.findByDisplayValue("wikipedia.org");
    expect(screen.queryByRole("button", { name: "Tirar a lista deste país" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Brasil/ }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar a lista deste país" }));
    const pergunta = screen.getByRole("alertdialog");
    expect(pergunta.textContent).toContain("voltam a usar a lista geral");

    fireEvent.click(within(pergunta).getByRole("button", { name: "Cancelar" }));
    expect(screen.getByRole("button", { name: /Brasil/ })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Tirar a lista deste país" }));
    fireEvent.click(screen.getByRole("button", { name: "Tirar a lista" }));

    expect(screen.queryByRole("button", { name: /Brasil/ })).toBeNull();
    expect(screen.getByText("1 mudança não salva")).toBeTruthy();
  });
});

describe("sites que falham muito", () => {
  it("põe o aviso na linha do site", async () => {
    vi.spyOn(loteApi, "sitesQueFalham").mockResolvedValue({ sites: { "wikipedia.org": { falhas: 3, de: 5 } } });
    abrir();

    expect(await screen.findByText(/Falhou em 3 das últimas 5 visitas/)).toBeTruthy();
    expect(screen.getAllByText(/Falhou em/)).toHaveLength(1);
  });
});
