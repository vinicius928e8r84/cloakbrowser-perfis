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

export interface EstadoDaAtualizacao {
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

  conferir: () => request<EstadoDaAtualizacao>("/api/atualizacao/conferir", { method: "POST" }),
};

const FASES_ATIVAS: FaseDaAtualizacao[] = ["baixando", "pronta", "aplicando"];

export function emAndamento(estado: EstadoDaAtualizacao | null): boolean {
  if (!estado || !estado.ligado || !estado.automatica) return false;
  return FASES_ATIVAS.includes(estado.manager.fase) || estado.navegador.fase === "baixando";
}

export function partesAtivas(estado: EstadoDaAtualizacao): ParteDaAtualizacao[] {
  return [estado.manager, estado.navegador].filter((parte) => FASES_ATIVAS.includes(parte.fase));
}
