import type { EstadoDaTarefa, Prioridade, Tarefa } from "./crmApi";

export function hoje(): string {
  const agora = new Date();
  const mes = String(agora.getMonth() + 1).padStart(2, "0");
  const dia = String(agora.getDate()).padStart(2, "0");
  return `${agora.getFullYear()}-${mes}-${dia}`;
}

export function estaAtrasada(tarefa: Tarefa, referencia: string = hoje()): boolean {
  if (!tarefa.prazo) return false;
  if (tarefa.estado === "feito" || tarefa.estado === "cancelada") return false;
  return tarefa.prazo.slice(0, 10) < referencia;
}

export function prazoCurto(prazo: string | null, referencia: string = hoje()): string {
  if (!prazo) return "sem prazo";
  const [ano, mes, dia] = prazo.slice(0, 10).split("-");
  if (!ano || !mes || !dia) return prazo;
  const mesmoAno = ano === referencia.slice(0, 4);
  return mesmoAno ? `${dia}/${mes}` : `${dia}/${mes}/${ano}`;
}

export function agruparPorEstado(
  tarefas: Tarefa[],
  colunas: EstadoDaTarefa[],
): Record<string, Tarefa[]> {
  const mapa: Record<string, Tarefa[]> = {};
  for (const coluna of colunas) mapa[coluna] = [];
  const ordenadas = [...tarefas].sort((a, b) => {
    const ordemA = a.sort_order ?? 0;
    const ordemB = b.sort_order ?? 0;
    if (ordemA !== ordemB) return ordemA - ordemB;
    return a.titulo.localeCompare(b.titulo, "pt-BR");
  });
  for (const tarefa of ordenadas) {
    const destino = mapa[tarefa.estado];
    if (destino) destino.push(tarefa);
  }
  return mapa;
}

export interface FiltroDaTela {
  busca: string;
  responsavel: string;
  prioridade: "" | Prioridade;
  soAtrasadas: boolean;
}

export function filtrarTarefas(
  tarefas: Tarefa[],
  filtro: FiltroDaTela,
  referencia: string = hoje(),
): Tarefa[] {
  const termo = filtro.busca.trim().toLowerCase();
  return tarefas.filter((tarefa) => {
    if (filtro.responsavel && tarefa.responsavel?.id !== filtro.responsavel) return false;
    if (filtro.prioridade && tarefa.prioridade !== filtro.prioridade) return false;
    if (filtro.soAtrasadas && !estaAtrasada(tarefa, referencia)) return false;
    if (!termo) return true;
    const alvo = `${tarefa.titulo} ${tarefa.descricao ?? ""} ${tarefa.links
      .map((link) => link.rotulo)
      .join(" ")}`.toLowerCase();
    return alvo.includes(termo);
  });
}

export function contagemPorColuna(mapa: Record<string, Tarefa[]>): Record<string, number> {
  return Object.fromEntries(Object.entries(mapa).map(([estado, itens]) => [estado, itens.length]));
}
