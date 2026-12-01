import { request } from "./api";

export interface SituacaoDaIa {
  chave_guardada: boolean;
}

export const iaApi = {
  ler: () => request<SituacaoDaIa>("/api/ia"),

  guardarChave: (chave: string) =>
    request<SituacaoDaIa>("/api/ia/chave", { method: "PUT", body: JSON.stringify({ chave }) }),
};
