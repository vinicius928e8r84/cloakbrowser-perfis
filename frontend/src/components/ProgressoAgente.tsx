import { useEffect, useState } from 'react';
import { request } from '../lib/api';
import { etapasCheckoutInfo, processoCheckoutInfo, type EstadoProcessos } from '../lib/processosDoPerfil';

const nomes = { pendente: 'Pendente', aguardando: 'Aguardando você', em_andamento: 'Em andamento', concluido: 'Concluída', erro: 'Revisar' };

const estados = { ...nomes, nao_confirmado: 'Resultado incerto', reconferindo: 'Conferindo novamente' };
type Execucao = {
  execucao: string; versao: number; estado: keyof typeof estados; progresso: number;
  atualizado_em: string; ultima: string | null; proxima: string | null;
};
const titulo = (id: string) => etapasCheckoutInfo.find(([chave]) => chave === id)?.[1] ?? 'Outra etapa';

export function ProgressoAgente({ id }: { id: string }) {
  const [execucoes, listar] = useState<Execucao[]>([]);
  const [indisponivel, sinalizar] = useState(false);
  const [dados, atualizar] = useState<EstadoProcessos>();
  const [falha, avisar] = useState(false);
  useEffect(() => {
    const controle = new AbortController();
    let timer: number;
    async function consultar() {
      try {
        if (document.hidden) return;
        const base = `/api/profiles/${encodeURIComponent(id)}`;
        const opcoes = { signal: controle.signal, cache: 'no-store' } as const;
        const [historico, recentes] = await Promise.allSettled([
          request<EstadoProcessos>(`${base}/processos`, opcoes), request<Execucao[]>(`${base}/execucoes`, opcoes),
        ]);
        if (controle.signal.aborted) return;
        atualizar(historico.status === 'fulfilled' ? historico.value : undefined);
        avisar(historico.status === 'rejected');
        listar(recentes.status === 'fulfilled' && Array.isArray(recentes.value) ? recentes.value : []);
        sinalizar(recentes.status === 'rejected');
      }
      finally { if (!controle.signal.aborted) timer = window.setTimeout(consultar, 4000); }
    }
    void consultar();
    return () => { controle.abort(); clearTimeout(timer); };
  }, [id]);
  const registros = dados?.[processoCheckoutInfo] ?? {};
  const etapas = etapasCheckoutInfo.flatMap(([k, nome]) => {
    const registro = registros[k];
    return registro ? [{ k, nome, registro }] : [];
  }).sort((a,b) => b.registro.atualizado_em.localeCompare(a.registro.atualizado_em));
  const ultima = etapas.find(({ registro }) => registro.estado === 'concluido');
  return <>
    {(indisponivel || execucoes.length > 0) && <section className="bloco-painel">
      <h2>Execuções recentes</h2>
      {indisponivel && <p role="alert">Não foi possível consultar as execuções.</p>}
      {execucoes.map(e => <div key={e.execucao} className="linha-painel justify-between">
        <span>#{e.execucao.slice(0, 8)} · v{e.versao} · {estados[e.estado]}
          <small>{new Date(e.atualizado_em).toLocaleString('pt-BR')}</small>
          {e.ultima && <small>Última confirmada: {titulo(e.ultima)}</small>}
          {e.proxima && <small>Próxima: {titulo(e.proxima)}</small>}
          {['aguardando', 'nao_confirmado'].includes(e.estado) && <small>Confira o resultado antes de continuar.</small>}
        </span>
        <span>{e.progresso}%</span>
      </div>)}
    </section>}
    {(falha || etapas.length > 0) && <section className="bloco-painel">
    <h2>Histórico da loja</h2>
    {falha && <p role="alert">Não foi possível atualizar as etapas.</p>}
    {ultima && <p className="mt-3 text-sm">Última etapa marcada como concluída: {ultima.nome}</p>}
    {etapas.map(({ k, nome, registro }) => <div key={k} className="linha-painel justify-between">
      <span>{nome}<small>{new Date(registro.atualizado_em).toLocaleString('pt-BR')}</small></span>
      <span>{nomes[registro.estado]}</span>
    </div>)}
    </section>}
  </>;
}
