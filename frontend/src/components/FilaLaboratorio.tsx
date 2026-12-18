import { useEffect, useRef, useState } from 'react';
import { request } from '../lib/api';
import { tema } from '../lib/temaClocap';
import { ObjetivoLaboratorio } from './ObjetivoLaboratorio';

const nomes = { fila: 'Na fila', executando: 'Executando', pausada: 'Pausada', revisar: 'Aguardando revisão', concluida: 'Concluída', cancelada: 'Cancelada' };
type Tarefa = { id: string; perfil: number; estado: keyof typeof nomes; passo: number; revisao: number };
const rota = '/api/laboratorio/fila';

export function FilaLaboratorio() {
  const [dados, atualizar] = useState<Tarefa[]>([]);
  const [perfil, escolher] = useState(1);
  const [erro, avisar] = useState('');
  const [ocupado, aguardar] = useState(false);
  const versao = useRef(0);
  const tentativa = useRef<string | null>(null);
  useEffect(() => {
    const controle = new AbortController();
    let timer: number;
    async function ler() {
      const inicio = versao.current;
      try {
        if (document.hidden) return;
        const lista = await request<Tarefa[]>(rota, { cache: 'no-store', signal: controle.signal });
        if (inicio === versao.current && !controle.signal.aborted) {
          atualizar(lista);
          if (lista.some(t => t.id === tentativa.current)) tentativa.current = null;
        }
      } catch {
        if (!controle.signal.aborted) avisar('Fila indisponível. Confira a conexão com o laboratório.');
      } finally {
        if (!controle.signal.aborted) timer = window.setTimeout(ler, 1000);
      }
    }
    void ler();
    return () => { controle.abort(); clearTimeout(timer); };
  }, []);

  async function enviar(acao: string, tarefa?: Tarefa) {
    if (ocupado) return;
    aguardar(true);
    versao.current++;
    try {
      const id = tarefa?.id ?? (tentativa.current ??= crypto.randomUUID());
      const body = JSON.stringify({ acao, perfil, id, revisao: tarefa?.revisao });
      const lista = await request<Tarefa[]>(rota, { method: 'POST', body });
      if (!tarefa) tentativa.current = null;
      atualizar(lista);
      avisar('');
    } catch {
      avisar('Ação não confirmada. Confira o estado da fila antes de continuar.');
    } finally {
      versao.current++;
      aguardar(false);
    }
  }

  return <details className="bloco-painel mb-3">
    <summary className="cursor-pointer text-sm font-medium">Laboratório de autonomia · {dados.filter(t => t.estado === 'executando').length}/2 em execução</summary>
    <ObjetivoLaboratorio />
    <p className="my-3 text-sm">A demonstração simula dez etapas locais. Não usa o rascunho, não abre contas nem altera lojas.</p>
    <div className="flex flex-wrap items-center gap-2">
      <select className="bg-transparent" aria-label="Perfil fictício" value={perfil} disabled={ocupado}
        onChange={e => { escolher(Number(e.target.value)); tentativa.current = null; }}>
        {Array.from({ length: 10 }, (_, i) => <option key={i} value={i + 1}>Perfil fictício {i + 1}</option>)}
      </select>
      <button className={tema.botaoSecundario} disabled={ocupado} onClick={() => enviar('incluir')}>Iniciar demonstração</button>
    </div>
    {erro && <p role="alert">{erro}</p>}
    {dados.map((t, i) => <div key={t.id} className="linha-painel flex-wrap justify-between gap-2">
      <span>#{i+1} · Perfil fictício {t.perfil}<small>{nomes[t.estado]} · {t.passo}/10 · {t.passo * 10}%</small></span>
      {!['concluida', 'cancelada'].includes(t.estado) && <div className="flex flex-wrap gap-2">
        {['revisar', 'pausada'].includes(t.estado)
          ? <button className={tema.botaoSecundario} disabled={ocupado} onClick={() => enviar('continuar', t)}>Conferir e retomar</button>
          : <button className={tema.botaoSecundario} disabled={ocupado} onClick={() => enviar('pausar', t)}>Pausar</button>}
        <button className={tema.botaoSecundario} disabled={ocupado} onClick={() => enviar('cancelar', t)}>Cancelar</button>
      </div>}
    </div>)}
  </details>;
}
