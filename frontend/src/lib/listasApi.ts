import { request } from "./api";

export interface ItemDaLista {
  texto: string;
  tipo: string;
  com_cidade?: boolean;
}

export interface ListaDoPais {
  sites: ItemDaLista[];
  buscas: ItemDaLista[];
}

export type ListasComuns = Record<string, ListaDoPais>;

export interface RespostaDasListas {
  estado: "ok" | "desligado" | "sem_servidor";
  mensagem: string;
  somente_leitura: boolean;
  versao: number | null;
  mac: string | null;
  quando: string | null;
  copiada_em: string | null;
  listas: ListasComuns | null;
}

export interface Mudanca {
  sinal: "+" | "-";
  pais: string;
  o_que: "lista" | "site" | "busca";
  texto: string | null;
  tipo: string | null;
  com_cidade: boolean;
}

export interface VersaoDaLista {
  versao: number;
  mac: string;
  quando: string;
  atual: boolean;
  primeira: boolean;
  mudancas: Mudanca[];
}

export const listasApi = {
  ler: () => request<RespostaDasListas>("/api/aquecimento/listas"),

  salvar: (versao: number, listas: ListasComuns) =>
    request<RespostaDasListas>("/api/aquecimento/listas", {
      method: "PUT",
      body: JSON.stringify({ versao, listas }),
    }),

  versoes: () => request<{ versoes: VersaoDaLista[] }>("/api/aquecimento/listas/versoes"),

  voltar: (numero: number, versao: number) =>
    request<RespostaDasListas>(`/api/aquecimento/listas/versoes/${numero}/voltar`, {
      method: "POST",
      body: JSON.stringify({ versao }),
    }),
};
