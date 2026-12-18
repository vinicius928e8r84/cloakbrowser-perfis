import { request } from "./api";

export type FaseDaAtualizacao =
  | "em_dia"
  | "baixando"
  | "pronta"
  | "aplicando"
  | "erro"
  | "indisponivel"
  | "sem_chave";

export interface ParteDaAtualizacao {
  fase: FaseDaAtualizacao;
  versao: string | null;
  mensagem: string;
  progresso: number | null;
}

export interface Novidade {
  versao: string;
  notas: string;
  url: string;
}

export interface EstadoDaAtualizacao {
  distribuido?: boolean;
  beta?: boolean;
  conferindo?: boolean;
  instalavel?: boolean;
  oferta?: (Novidade & { obrigatoria: boolean; beta: boolean }) | null;
  ligado: boolean;
  automatica: boolean;
  aplicando: boolean;
  manager: ParteDaAtualizacao;
  navegador: ParteDaAtualizacao;
}

export const atualizacaoApi = {
  estado: () => request<EstadoDaAtualizacao>("/api/atualizacao"),

  gravar: (automatica: boolean) =>
    request<EstadoDaAtualizacao>("/api/atualizacao", {
      method: "PUT",
      body: JSON.stringify({ automatica }),
    }),

  vinicius: () => request<Novidade>("/api/atualizacao/vinicius"),
  beta: (ligado: boolean) => request<EstadoDaAtualizacao>("/api/atualizacao/beta", {
    method: "PUT", body: JSON.stringify({ ligado }),
  }),
  instalar: (versao: string) => request<EstadoDaAtualizacao>(`/api/atualizacao/instalar/${encodeURIComponent(versao)}`, { method: "POST" }),
  conferir: () => request<EstadoDaAtualizacao>("/api/atualizacao/conferir", { method: "POST" }),
};

const FASES_ATIVAS: FaseDaAtualizacao[] = ["baixando", "pronta", "aplicando"];

export function emAndamento(estado: EstadoDaAtualizacao | null): boolean {
  if (!estado) return false;
  if (estado.distribuido && FASES_ATIVAS.includes(estado.manager.fase)) return true;
  if (!estado.ligado || !estado.automatica) return false;
  return FASES_ATIVAS.includes(estado.manager.fase) || estado.navegador.fase === "baixando";
}

export function partesAtivas(estado: EstadoDaAtualizacao): ParteDaAtualizacao[] {
  return [estado.manager, estado.navegador].filter((parte) => FASES_ATIVAS.includes(parte.fase));
}
