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
  mostrar_equipe?: boolean;
  pode_editar?: boolean;
  pode_gerenciar?: boolean;
  acesso_removido?: boolean;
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
  criado_em?: string;
  atualizado_em?: string;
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
  limite?: number;
  estado?: EstadoDaTarefa;
  responsavel_id?: string;
  busca?: string;
  prioridade?: Prioridade;
}

function comFiltros(filtros: FiltrosDasTarefas): string {
  const partes = Object.entries(filtros)
    .filter(([, valor]) => valor === 0 || Boolean(valor))
    .map(([chave, valor]) => `${chave}=${encodeURIComponent(String(valor))}`);
  return partes.length ? `?${partes.join("&")}` : "";
}

type EventoRecebido = Omit<EventoDaTarefa, "pessoa"> & {
  pessoa?: PessoaResumo | null;
  pessoa_id?: string | null;
  pessoa_nome?: string | null;
};

type DetalheRecebido = Omit<TarefaCompleta, "responsavel" | "equipe" | "eventos" | "comentarios"> & {
  responsavel?: PessoaResumo | null;
  responsavel_id?: string | null;
  responsavel_nome?: string | null;
  equipe?: EquipeResumo | null;
  equipe_id?: string | null;
  equipe_nome?: string | null;
  eventos?: EventoRecebido[];
  comentarios?: number;
};

function resumo(id?: string | null, nome?: string | null) {
  return id && nome ? { id, nome } : null;
}

function eventoRecebido(evento: EventoRecebido): EventoDaTarefa {
  return { ...evento, pessoa: evento.pessoa ?? resumo(evento.pessoa_id, evento.pessoa_nome) };
}

function normalizarTarefa(dados: DetalheRecebido): TarefaCompleta {
  const eventos = (dados.eventos ?? []).map(eventoRecebido);
  return {
    ...dados, eventos,
    responsavel: dados.responsavel ?? resumo(dados.responsavel_id, dados.responsavel_nome),
    equipe: dados.equipe ?? resumo(dados.equipe_id, dados.equipe_nome),
    comentarios: dados.comentarios ?? eventos.filter(e => e.tipo === "comentario").length,
  };
}

export const amizadesAlteradas = "clocap:amizades-alteradas";

export const crmApi = {
  listarTarefas: (filtros: FiltrosDasTarefas = {}) =>
    request<{ itens: Tarefa[] }>(`/api/tarefas${comFiltros(filtros)}`),
  obterTarefa: (id: string) => request<DetalheRecebido>(`/api/tarefas/${encodeURIComponent(id)}`).then(normalizarTarefa),
  criarTarefa: (dados: {
    titulo: string;
    mostrar_equipe?: boolean;
    descricao?: string;
    estado?: EstadoDaTarefa;
    prioridade?: Prioridade;
    responsavel_id?: string | null;
    prazo?: string | null;
    destino?: { grupo: string; subgrupo: string | null };
    links?: { kind: string; ref_id: string }[];
  }) => request<DetalheRecebido>(`/api/tarefas`, { method: "POST", body: JSON.stringify(dados) }).then(normalizarTarefa),
  atualizarTarefa: (id: string, dados: Partial<{
    titulo: string;
    mostrar_equipe: boolean;
    descricao: string;
    estado: EstadoDaTarefa;
    prioridade: Prioridade;
    responsavel_id: string | null;
    prazo: string | null;
  }>) => request<DetalheRecebido>(`/api/tarefas/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: JSON.stringify(dados),
  }).then(normalizarTarefa),
  comentar: (id: string, texto: string) => request<EventoRecebido>(
    `/api/tarefas/${encodeURIComponent(id)}/eventos`,
    { method: "POST", body: JSON.stringify({ texto }) },
  ).then(eventoRecebido),
  listarPessoas: (escopo?: "amigos" | "membros") => request<{ itens: PessoaDoCrm[] }>(
    escopo ? `/api/pessoas?escopo=${escopo}` : "/api/pessoas"),
  listarEquipes: () => request<{ itens: EquipeResumo[] }>("/api/equipes"),
  listarMetas: () => request<{ itens: MetaDoCrm[] }>(`/api/metas`),
  criarMeta: (dados: {
    titulo: string;
    alvo: number;
    equipe_id?: string;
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
  excluirMembro: (email: string) => request("/api/convidados/excluir-cadastro", { method: "POST", body: JSON.stringify({ email }) }),
  criarPessoa: (dados: { nome: string; email: string; papel?: string; senha?: string }) =>
    request<PessoaDoCrm>(`/api/pessoas`, { method: "POST", body: JSON.stringify(dados) }),
  atualizarPessoa: (id: string, dados: Partial<{ nome: string; papel: string; ativo: boolean }>) =>
    request<PessoaDoCrm>(`/api/pessoas/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(dados) }),
  marcarLidas: (ate: string) => request<{ lida_ate: string }>("/api/notificacoes/lidas", {
    method: "POST", body: JSON.stringify({ ate }),
  }),
  notificacoes: () => request<{ proximo?: string; lida_ate?: string; itens: Array<{
    id: string;
    tipo: string;
    task_id: string;
    titulo_da_tarefa: string;
    texto: string | null;
    criado_em: string;
  }> }>("/api/notificacoes"),
  definirSenha: (id: string, senha: string) => request(`/api/pessoas/${encodeURIComponent(id)}/senha`, {
    method: "POST", body: JSON.stringify({ senha }),
  }),
  redefinirSenha: (senha: string) => request("/api/sessao/redefinir-senha", {
    method: "POST", body: JSON.stringify({ senha_nova: senha }),
  }),
  trocarSenha: (senhaAtual: string, senhaNova: string) => request("/api/sessao/senha", {
    method: "POST", body: JSON.stringify({ senha_atual: senhaAtual, senha_nova: senhaNova }),
  }),
  entrar: (email: string, senha: string, manterConectado: boolean) => request<{ pessoa: { deve_trocar_senha?: boolean } }>("/api/sessao", {
    method: "POST", body: JSON.stringify({ email, senha, manter_conectado: manterConectado }),
  }),
  primeiraConta: (nome: string, email: string, senha: string) => request("/api/pessoas/primeiro-admin", {
    method: "POST", body: JSON.stringify({ nome, email, senha }),
  }),
  sair: () => request("/api/sessao", { method: "DELETE" }),
  sessao: () => request<{ modo: string; pode_unificar_local?: boolean; pessoa: { id?: string; virtual?: boolean; deve_trocar_senha?: boolean; nome: string; email?: string; papel: string } | null }>(`/api/sessao`),
};
