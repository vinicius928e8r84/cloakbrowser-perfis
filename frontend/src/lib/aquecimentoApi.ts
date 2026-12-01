import { request } from "./api";

export interface MarcaDeAquecimento {
  dias: number;
  ultimo: string | null;
  aquecido: boolean;
  texto: string | null;
}

export interface AndamentoDoAquecimento {
  fase: "abrindo" | "aquecendo" | "pausado" | "enviando";
  site: number;
  de: number;
  visitados: number;
}

export type TipoDeCronograma = "novo" | "manter";

export interface EstadoDoAquecimento {
  marca: MarcaDeAquecimento;
  andamento: AndamentoDoAquecimento | null;
  ultimo: { contou: boolean; mensagem: string; usado_a_mao?: boolean; janela_fechada?: boolean } | null;
  cronograma: TipoDeCronograma | null;
}

export const aquecimentoApi = {
  ler: (id: string) => request<EstadoDoAquecimento>(`/api/profiles/${id}/aquecimento`),

  aquecer: (id: string) => request<EstadoDoAquecimento>(`/api/profiles/${id}/aquecer`, { method: "POST" }),

  assumir: (id: string) =>
    request<{ assumido: boolean }>(`/api/profiles/${id}/aquecimento/assumir`, { method: "POST" }),

  definirCronograma: (id: string, tipo: TipoDeCronograma | null) =>
    request<EstadoDoAquecimento>(`/api/profiles/${id}/aquecimento/cronograma`, {
      method: "PUT",
      body: JSON.stringify({ tipo }),
    }),

  parar: (id: string) =>
    request<{ parado: boolean }>(`/api/profiles/${id}/aquecimento/parar`, { method: "POST" }),
};

export function rotuloDoAquecimento(andamento: AndamentoDoAquecimento): string {
  if (andamento.fase === "abrindo") return "Abrindo para aquecer…";
  if (andamento.fase === "pausado") return "Pausado: você mexeu na janela. Volta sozinho depois de 1 minuto sem mexer.";
  if (andamento.fase === "enviando") return "Fechando e guardando…";
  return `Aquecendo: site ${Math.min(andamento.site, andamento.de)} de ${andamento.de}`;
}
