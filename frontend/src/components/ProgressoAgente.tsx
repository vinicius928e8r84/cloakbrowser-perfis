import { useEffect, useState } from 'react';
import { request } from '../lib/api';
import { etapasCheckoutInfo, processoCheckoutInfo, type EstadoProcessos } from '../lib/processosDoPerfil';

const nomes = { pendente: 'Pendente', aguardando: 'Aguardando você', em_andamento: 'Em andamento', concluido: 'Concluída', erro: 'Revisar' };

export function ProgressoAgente({ id }: { id: string }) {
  const [dados, atualizar] = useState<EstadoProcessos>();
  const [falha, avisar] = useState(false);
  useEffect(() => {
    const controle = new AbortController();
    let timer: number;
    async function consultar() {
      try {
        if (document.hidden) return;
        const registros = await request<EstadoProcessos>(`/api/profiles/${encodeURIComponent(id)}/processos`, { signal: controle.signal, cache: 'no-store' });
        atualizar(registros);
        avisar(false);
      } catch { avisar(true); }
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
  if (!falha && !etapas.length) return null;
  return <section className="bloco-painel">
    <h2>Histórico da loja</h2>
    {falha && <p role="alert">Não foi possível atualizar as etapas.</p>}
    {ultima && <p className="mt-3 text-sm">Última etapa marcada como concluída: {ultima.nome}</p>}
    {etapas.map(({ k, nome, registro }) => <div key={k} className="linha-painel justify-between">
      <span>{nome}<small>{new Date(registro.atualizado_em).toLocaleString('pt-BR')}</small></span>
      <span>{nomes[registro.estado]}</span>
    </div>)}
  </section>;
}
