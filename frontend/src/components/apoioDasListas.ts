import { render } from "@testing-library/react";
import { vi } from "vitest";
import {
  listasApi,
  type ListasComuns,
  type Mudanca,
  type RespostaDasListas,
  type VersaoDaLista,
} from "../lib/listasApi";
import { ListasDeAquecimento } from "./ListasDeAquecimento";
import { createElement } from "react";

export const listas: ListasComuns = {
  geral: {
    sites: [
      { texto: "wikipedia.org", tipo: "referência" },
      { texto: "bbc.com/news", tipo: "notícias" },
    ],
    buscas: [],
  },
  br: { sites: [{ texto: "g1.globo.com", tipo: "notícias" }], buscas: [] },
};

export function resposta(extra: Partial<RespostaDasListas> = {}): RespostaDasListas {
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

export function mudanca(extra: Partial<Mudanca>): Mudanca {
  return { sinal: "+", pais: "geral", o_que: "site", texto: null, tipo: null, com_cidade: false, ...extra };
}

export const versoes: VersaoDaLista[] = [
  {
    versao: 3,
    mac: "Mac de casa",
    quando: "2026-11-26T14:10:00",
    atual: true,
    primeira: false,
    mudancas: [
      mudanca({
        pais: "br",
        o_que: "busca",
        texto: "farmácia aberta agora",
        tipo: "serviços públicos",
        com_cidade: true,
      }),
    ],
  },
  {
    versao: 2,
    mac: "Mac do escritório",
    quando: "2026-11-25T16:40:00",
    atual: false,
    primeira: false,
    mudancas: [
      mudanca({ sinal: "-", pais: "br", texto: "uol.com.br", tipo: "notícias" }),
      mudanca({ pais: "br", texto: "g1.globo.com", tipo: "notícias" }),
      mudanca({ pais: "it", o_que: "lista" }),
    ],
  },
  { versao: 1, mac: "Mac de casa", quando: "2026-11-24T09:12:00", atual: false, primeira: true, mudancas: [] },
];

export function abrir(inicial: RespostaDasListas = resposta()) {
  vi.spyOn(listasApi, "ler").mockResolvedValue(inicial);
  const lista = vi.spyOn(listasApi, "versoes").mockResolvedValue({ versoes });
  const voltar = vi.spyOn(listasApi, "voltar");
  const salvar = vi.spyOn(listasApi, "salvar");
  render(createElement(ListasDeAquecimento));
  return { lista, voltar, salvar };
}
