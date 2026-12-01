import { request } from "./api";

export interface MarcaDeAquecimento {
  dias: number;
  ultimo: string | null;
  aquecido: boolean;
  texto: string | null;
}

export interface AndamentoDoAquecimento {
  fase: "abrindo" | "aquecendo" | "enviando";
  site: number;
  de: number;
  visitados: number;
}

export interface EstadoDoAquecimento {
  marca: MarcaDeAquecimento;
  andamento: AndamentoDoAquecimento | null;
  ultimo: { contou: boolean; mensagem: string } | null;
}

export const aquecimentoApi = {
  ler: (id: string) => request<EstadoDoAquecimento>(`/api/profiles/${id}/aquecimento`),

  aquecer: (id: string) => request<EstadoDoAquecimento>(`/api/profiles/${id}/aquecer`, { method: "POST" }),

  parar: (id: string) =>
    request<{ parado: boolean }>(`/api/profiles/${id}/aquecimento/parar`, { method: "POST" }),
};

export function rotuloDoAquecimento(andamento: AndamentoDoAquecimento): string {
  if (andamento.fase === "abrindo") return "Abrindo para aquecer…";
  if (andamento.fase === "enviando") return "Fechando e guardando…";
  return `Aquecendo: site ${Math.min(andamento.site, andamento.de)} de ${andamento.de}`;
}
