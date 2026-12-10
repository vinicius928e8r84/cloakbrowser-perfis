import { request } from "./api";

export type EstadoDaVersao =
  | "desligado"
  | "sem_servidor"
  | "sem_combinada"
  | "sem_chave"
  | "igual"
  | "difere";

export interface PecaQueDifere {
  peca: "manager" | "navegador";
  local: string | null;
  combinada: string;
  acao: "baixar_navegador" | "baixar_manager" | null;
  url: string | null;
  mensagem: string;
}

export interface ConferenciaDeVersao {
  ligado: boolean;
  estado: EstadoDaVersao;
  mensagem: string;
  local: { manager: string; navegador: string | null };
  combinada: { manager: string; navegador: string; por: string; quando: string } | null;
  pecas: PecaQueDifere[];
  volta: boolean;
}

export interface NavegadorAtrasado {
  combinada: string;
  ultimo: string;
  dias: number;
  aviso: boolean;
  este_mac_tem_o_novo: boolean;
}

export interface NovidadesDeVersao {
  navegador_novo: string | null;
  manager_novo: string | null;
  url_do_manager: string | null;
  navegador_atrasado?: NavegadorAtrasado | null;
}

export const versaoCombinadaApi = {
  lerOpcao: () => request<{ ligado: boolean }>("/api/compartilhamento"),

  gravarOpcao: (ligado: boolean) =>
    request<{ ligado: boolean }>("/api/compartilhamento", {
      method: "PUT",
      body: JSON.stringify({ ligado }),
    }),

  conferir: () => request<ConferenciaDeVersao>("/api/versao-combinada"),

  combinar: (confirmar: boolean) =>
    request<ConferenciaDeVersao>("/api/versao-combinada/combinar", {
      method: "POST",
      body: JSON.stringify({ confirmar }),
    }),

  baixarNavegador: () =>
    request<ConferenciaDeVersao>("/api/versao-combinada/baixar-navegador", { method: "POST" }),

  novidades: () => request<NovidadesDeVersao>("/api/versao-combinada/novidades"),
};
