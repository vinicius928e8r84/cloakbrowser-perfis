import { request } from "./api";

export interface EstadoDaSubida {
  ativo: boolean;
  posicao: number;
  total: number;
  atual: string | null;
  aguardando: number;
  erro: string | null;
}

export const subidaApi = {
  estado: () => request<EstadoDaSubida>("/api/subida"),
};

export function rotuloDaSubida(posicao: number, total: number): string {
  return `Enviando perfis: ${posicao} de ${total}`;
}
