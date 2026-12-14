import { request } from "./api";
import type { AndamentoDoAquecimento } from "./aquecimentoApi";

export type EstadoDoItem =
  | "na_fila"
  | "aquecendo"
  | "esperando_vaga"
  | "contou"
  | "nao_contou"
  | "pulado"
  | "erro"
  | "pausado";

export interface OpcoesLote {
  total_urls: number;
  profundidade: number;
  segundos_por_url: number;
  urls_padrao: boolean;
  conferir_email?: boolean;
  usar_email?: boolean;
}

export type IniciarLote = (perfis: string[], opcoes?: OpcoesLote) => Promise<void>;

export interface ItemDoLote {
  opcoes?: OpcoesLote;
  perfil_id: string;
  nome: string;
  estado: EstadoDoItem;
  mensagem: string;
  motivo: "outro_usuario" | "proxy" | "sem_vaga" | "parado" | null;
  tentativas: number;
  andamento: AndamentoDoAquecimento | null;
}

export interface AvisoDoLote {
  tipo: "gostos_nao_descobertos" | "sem_busca_com_cidade";
  titulo: string;
  perfis: { perfil_id: string; nome: string }[];
}

export interface EstadoDoLote {
  existe: boolean;
  ativo: boolean;
  terminou?: boolean;
  total?: number;
  feitos?: number;
  atual?: ItemDoLote | null;
  parar_depois?: boolean;
  parar_agora?: boolean;
  resumo?: string | null;
  avisos?: AvisoDoLote[];
  itens: ItemDoLote[];
}

const JSON_POST = (corpo: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(corpo) });

export const loteApi = {
  ler: () => request<EstadoDoLote>("/api/aquecimento/lote"),

  contas: (perfis: string[], signal: AbortSignal) => request<{ perfis: string[] }>(
    "/api/aquecimento/lote/contas", { ...JSON_POST({ perfis }), signal },
  ),

  iniciar: (perfis: string[], opcoes?: OpcoesLote) => request<EstadoDoLote>("/api/aquecimento/lote", JSON_POST({ perfis, opcoes })),

  pararDepois: () => request<EstadoDoLote>("/api/aquecimento/lote/parar-depois", { method: "POST" }),

  pararAgora: () => request<EstadoDoLote>("/api/aquecimento/lote/parar-agora", { method: "POST" }),

  frios: (dias = 7) => request<{ dias: number; perfis: string[] }>(`/api/aquecimento/frios?dias=${dias}`),

  sitesQueFalham: () =>
    request<{ sites: Record<string, { falhas: number; de: number }> }>("/api/aquecimento/falhas"),
};

export const ROTULO_DO_ESTADO: Record<EstadoDoItem, string> = {
  na_fila: "na fila",
  aquecendo: "aquecendo",
  esperando_vaga: "esperando vaga",
  contou: "contou",
  nao_contou: "não contou",
  pulado: "pulado",
  erro: "erro",
  pausado: "pausado",
};

export function rotuloDoBotao(estado: EstadoDoLote): string {
  const total = estado.total ?? estado.itens.length;
  if (!estado.ativo) {
    const contaram = estado.itens.filter((i) => i.estado === "contou").length;
    return `✓ Lote terminou · ${contaram} de ${total} contaram`;
  }
  const atual = estado.atual;
  const feitos = estado.feitos ?? 0;
  const partes = [`🔥 ${Math.min(feitos + 1, total)} de ${total}`];
  if (atual) {
    partes.push(atual.nome);
    if (atual.andamento?.fase === "login_email") partes.push("aguardando login de e-mail");
    else if (atual.estado === "esperando_vaga") partes.push("esperando vaga");
    else if (atual.andamento?.fase === "aquecendo") {
      partes.push(`site ${Math.min(atual.andamento.site, atual.andamento.de)} de ${atual.andamento.de}`);
    }
  }
  return partes.join(" · ");
}

export function porcentagemDoLote(estado: EstadoDoLote): number {
  const total = estado.total ?? estado.itens.length;
  return total === 0 ? 0 : Math.round((100 * (estado.feitos ?? 0)) / total);
}
