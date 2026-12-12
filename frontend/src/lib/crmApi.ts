import { request } from "./api";

export type EstadoDaTarefa = "a_fazer" | "fazendo" | "revisao" | "feito" | "cancelada";
export type Prioridade = "baixa" | "media" | "alta" | "urgente";

export interface PessoaResumo {
  id: string;
  nome: string;
}

export interface EquipeResumo {
  id: string;
  nome: string;
}

export interface LinkDaTarefa {
  id: string;
  kind: string;
  ref_id: string;
  rotulo: string;
}

export interface Tarefa {
  id: string;
  titulo: string;
  estado: EstadoDaTarefa;
  prioridade: Prioridade;
  responsavel: PessoaResumo | null;
  equipe: EquipeResumo | null;
  prazo: string | null;
  concluido_em: string | null;
  sort_order?: number;
  links: LinkDaTarefa[];
  comentarios: number;
  atualizado_em: string;
  descricao?: string | null;
}

export interface EventoDaTarefa {
  id: string;
  tipo: string;
  texto: string | null;
  pessoa: PessoaResumo | null;
  dado?: { estado?: { de: EstadoDaTarefa; para: EstadoDaTarefa } } | null;
  criado_em: string;
}

export interface TarefaCompleta extends Tarefa {
  descricao: string | null;
  eventos: EventoDaTarefa[];
}

export interface PessoaDoCrm {
  id: string;
  nome: string;
  email: string;
  papel: string;
  ativo: boolean;
  equipes: EquipeResumo[];
  ultimo_login_em?: string | null;
}

export interface MetaDoCrm {
  id: string;
  titulo: string;
  metrica: "manual" | "perfis_ativos" | "lotes_concluidos" | "tarefas_concluidas";
  alvo: number;
  valor_atual: number;
  periodo: "semana" | "mes" | "trimestre" | "livre";
  inicio: string | null;
  fim: string | null;
  percentual: number | null;
  responsavel: { id: string; nome: string } | null;
  equipe: { id: string; nome: string } | null;
}

export const metricas: { valor: MetaDoCrm["metrica"]; rotulo: string }[] = [
  { valor: "manual", rotulo: "Manual" },
  { valor: "perfis_ativos", rotulo: "Perfis ativos" },
  { valor: "lotes_concluidos", rotulo: "Lotes concluídos" },
  { valor: "tarefas_concluidas", rotulo: "Tarefas concluídas" },
];

export const periodos: { valor: MetaDoCrm["periodo"]; rotulo: string }[] = [
  { valor: "semana", rotulo: "Semana" },
  { valor: "mes", rotulo: "Mês" },
  { valor: "trimestre", rotulo: "Trimestre" },
  { valor: "livre", rotulo: "Livre" },
];

export const estados: { valor: EstadoDaTarefa; rotulo: string }[] = [
  { valor: "a_fazer", rotulo: "A fazer" },
  { valor: "fazendo", rotulo: "Fazendo" },
  { valor: "revisao", rotulo: "Revisão" },
  { valor: "feito", rotulo: "Feito" },
  { valor: "cancelada", rotulo: "Cancelada" },
];

export const prioridades: { valor: Prioridade; rotulo: string }[] = [
  { valor: "baixa", rotulo: "Baixa" },
  { valor: "media", rotulo: "Média" },
  { valor: "alta", rotulo: "Alta" },
  { valor: "urgente", rotulo: "Urgente" },
];

export function rotuloDoEstado(estado: EstadoDaTarefa): string {
  return estados.find((item) => item.valor === estado)?.rotulo ?? estado;
}

export function rotuloDaPrioridade(prioridade: Prioridade): string {
  return prioridades.find((item) => item.valor === prioridade)?.rotulo ?? prioridade;
}

export interface FiltrosDasTarefas {
  estado?: EstadoDaTarefa;
  responsavel_id?: string;
  busca?: string;
  prioridade?: Prioridade;
}

function comFiltros(filtros: FiltrosDasTarefas): string {
  const partes = Object.entries(filtros)
    .filter(([, valor]) => Boolean(valor))
    .map(([chave, valor]) => `${chave}=${encodeURIComponent(String(valor))}`);
  return partes.length ? `?${partes.join("&")}` : "";
}

export const crmApi = {
  listarTarefas: (filtros: FiltrosDasTarefas = {}) =>
    request<{ itens: Tarefa[] }>(`/api/tarefas${comFiltros(filtros)}`),
  obterTarefa: (id: string) => request<TarefaCompleta>(`/api/tarefas/${encodeURIComponent(id)}`),
  criarTarefa: (dados: {
    titulo: string;
    descricao?: string;
    estado?: EstadoDaTarefa;
    prioridade?: Prioridade;
    responsavel_id?: string | null;
    prazo?: string | null;
    links?: { kind: string; ref_id: string }[];
  }) => request<Tarefa>(`/api/tarefas`, { method: "POST", body: JSON.stringify(dados) }),
  atualizarTarefa: (id: string, dados: Partial<{
    titulo: string;
    descricao: string;
    estado: EstadoDaTarefa;
    prioridade: Prioridade;
    responsavel_id: string | null;
    prazo: string | null;
  }>) => request<Tarefa>(`/api/tarefas/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: JSON.stringify(dados),
  }),
  comentar: (id: string, texto: string) => request<EventoDaTarefa>(
    `/api/tarefas/${encodeURIComponent(id)}/eventos`,
    { method: "POST", body: JSON.stringify({ texto }) },
  ),
  listarPessoas: () => request<{ itens: PessoaDoCrm[] }>(`/api/pessoas`),
  listarMetas: () => request<{ itens: MetaDoCrm[] }>(`/api/metas`),
  criarMeta: (dados: {
    titulo: string;
    alvo: number;
    valor_atual?: number;
    metrica?: MetaDoCrm["metrica"];
    periodo?: MetaDoCrm["periodo"];
    inicio?: string | null;
    fim?: string | null;
    responsavel_id?: string | null;
  }) => request<MetaDoCrm>(`/api/metas`, { method: "POST", body: JSON.stringify(dados) }),
  atualizarMeta: (id: string, dados: Partial<{ titulo: string; alvo: number; metrica: MetaDoCrm["metrica"]; periodo: MetaDoCrm["periodo"]; inicio: string | null; fim: string | null; responsavel_id: string | null }>) =>
    request<MetaDoCrm>(`/api/metas/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(dados) }),
  lancarProgresso: (id: string, valor: number, observacao?: string) =>
    request<MetaDoCrm>(`/api/metas/${encodeURIComponent(id)}/progresso`, { method: "POST", body: JSON.stringify({ valor, observacao }) }),
  criarPessoa: (dados: { nome: string; email: string; papel?: string; senha?: string }) =>
    request<PessoaDoCrm>(`/api/pessoas`, { method: "POST", body: JSON.stringify(dados) }),
  atualizarPessoa: (id: string, dados: Partial<{ nome: string; papel: string; ativo: boolean }>) =>
    request<PessoaDoCrm>(`/api/pessoas/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(dados) }),
  notificacoes: () => request<{ itens: Array<{
    id: string;
    tipo: string;
    task_id: string;
    titulo_da_tarefa: string;
    texto: string | null;
    criado_em: string;
  }> }>("/api/notificacoes"),
  sessao: () => request<{ modo: string; pessoa: { nome: string; papel: string } | null }>(`/api/sessao`),
};
