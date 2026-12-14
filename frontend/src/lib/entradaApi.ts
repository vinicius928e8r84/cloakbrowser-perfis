import { request } from "./api";
import type { ConferenciaDeVersao } from "./versaoCombinadaApi";

export const ABRIR_ENTRADA = "entrada:abrir";
export const EVENTO_DA_ENTRADA = "entrada:mudou";

export interface SituacaoDaEntrada {
  ligado: boolean;
  estado: "adiada" | "concluida" | null;
  abrir_sozinho: boolean;
  faixa: boolean;
  nome_do_mac: string;
  filevault: "ligado" | "desligado" | "desconhecido" | null;
  senha_neste_mac: boolean;
  papel: "primeiro" | "outro" | null;
}

export interface ResumoDaEntrada {
  nome_do_mac: string;
  servidor: { endereco: string; conta: string; conectado: boolean };
  versao: ConferenciaDeVersao;
  perfis_neste_mac: number;
  perfis_subindo: number;
  perfis_do_outro_mac: number;
}

export interface FolhaDeRecuperacao {
  senha_do_restic: string;
  endereco: string;
  conta: string;
}

export const entradaApi = {
  ler: () => request<SituacaoDaEntrada>("/api/entrada"),

  gravarNome: (nome: string) =>
    request<{ nome_do_mac: string }>("/api/entrada/nome", {
      method: "PUT",
      body: JSON.stringify({ nome }),
    }),

  adiar: () => request<SituacaoDaEntrada>("/api/entrada/adiar", { method: "POST" }),

  juntarSenha: () =>
    request<{ papel: "primeiro" | "outro" }>("/api/entrada/senha", { method: "POST" }),

  folha: () => request<FolhaDeRecuperacao>("/api/entrada/folha"),

  resumo: () => request<ResumoDaEntrada>("/api/entrada/resumo"),

  concluir: () => request<SituacaoDaEntrada>("/api/entrada/concluir", { method: "POST" }),
};
