import { request } from "./api";
import type { FolhaDeRecuperacao } from "./entradaApi";

export interface MacDoCompartilhamento {
  id: string;
  nome: string;
  desde: string;
  este: boolean;
  fora: boolean;
  fora_em: string | null;
}

export interface SituacaoDoCompartilhamento {
  ligado: boolean;
  servidor?: boolean;
  motivo?: string;
  filevault?: "ligado" | "desligado" | "desconhecido" | null;
  macs?: MacDoCompartilhamento[];
  disco?: { percentual: number | null; aviso: string | null } | null;
  senha_refeita?: { mensagem: string; quando: string } | null;
}

export interface MacTirado {
  id: string;
  nome: string;
  instrucao: string;
}

export const compartilhamentoApi = {
  conferir: () =>
    request<SituacaoDoCompartilhamento>("/api/compartilhamento/conferir", { method: "POST" }),

  tirar: (id: string) =>
    request<MacTirado>(`/api/compartilhamento/macs/${encodeURIComponent(id)}/tirar`, {
      method: "POST",
    }),

  folha: (senhaDoMac: string) =>
    request<FolhaDeRecuperacao>("/api/compartilhamento/folha", {
      method: "POST",
      body: JSON.stringify({ senha_do_mac: senhaDoMac }),
    }),

  dispensarAvisoDaSenha: () =>
    request<{ ok: boolean }>("/api/compartilhamento/aviso-da-senha", { method: "DELETE" }),
};
