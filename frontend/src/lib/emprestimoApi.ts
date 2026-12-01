import { request } from "./api";

export interface EstadoDoEmprestimo {
  pendentes: string[];
  enviando: string[];
  encerrando: { enviando: number } | null;
  avisos: string[];
}

export const emprestimoApi = {
  estado: () => request<EstadoDoEmprestimo>("/api/emprestimo"),

  enviarAgora: (id: string) =>
    request<{ enviado: boolean }>(`/api/profiles/${id}/enviar-agora`, { method: "POST" }),
};

export function rotuloDoEnvioAoSair(quantos: number): string {
  return `Enviando ${quantos} ${quantos === 1 ? "perfil" : "perfis"}…`;
}
