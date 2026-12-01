import { request } from "./api";

export interface AndamentoDaAbertura {
  etapa: "trava" | "baixando" | "abrindo" | null;
  baixado: number;
  total: number;
}

export const aberturaApi = {
  ler: (id: string) => request<AndamentoDaAbertura>(`/api/profiles/${id}/abertura`),

  cancelar: (id: string) =>
    request<{ cancelado: boolean }>(`/api/profiles/${id}/abertura/cancelar`, { method: "POST" }),
};

const MB = 1024 * 1024;

export function rotuloDaAbertura(andamento: AndamentoDaAbertura | null): string | null {
  if (!andamento || !andamento.etapa) return null;
  if (andamento.etapa === "trava") return "Pegando a trava…";
  if (andamento.etapa === "abrindo") return "Abrindo…";
  const feito = Math.floor(andamento.baixado / MB);
  const total = Math.max(Math.ceil(andamento.total / MB), feito);
  return `Baixando (${feito} de ${total} MB)…`;
}
