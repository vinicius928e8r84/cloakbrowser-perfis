import { useEffect, useRef, useState, type MouseEvent } from 'react';
import { ArrowLeft, ArrowRight, RotateCw } from 'lucide-react';
import { checkedResponse, request } from '../lib/api';
import { tema } from '../lib/temaClocap';

type Estado = {
  aba: string; revisao: string; modo: 'agente' | 'manual' | 'aguardando' | 'transferindo';
  ocupado: boolean; conectado: boolean; abas: { id: string; dominio: string }[];
};
type Quadro = Estado & { imagem: string };
const nomes = { agente: 'Agente conectado', manual: 'Controle temporário', aguardando: 'Aguardando você', transferindo: 'Transferindo…' };

export function SessaoAgente({ id }: { id: string }) {
  const url = `/api/profiles/${encodeURIComponent(id)}/agente`;
  const [quadro, exibir] = useState<Quadro>();
  const [erro, avisar] = useState('');
  const [falha, sinalizar] = useState('');
  const fila = useRef(Promise.resolve());
  const versao = useRef(0);
  const cancelar = useRef<AbortController | null>(null);
  const estado = useRef<Estado | null>(null);
  useEffect(() => {
    const controle = new AbortController();
    cancelar.current = controle;
    let timer: number;
    let anterior = '';
    async function atualizar() {
      const inicio = versao.current;
      let intervalo = 500;
      try {
        if (document.hidden) return;
        const res = await checkedResponse(url, { method: 'POST', signal: controle.signal });
        const dados: Estado = JSON.parse(res.headers.get('X-Sessao') ?? 'null');
        const blob = await res.blob();
        if (controle.signal.aborted || inicio !== versao.current) return;
        const imagem = blob.size ? URL.createObjectURL(blob) : '';
        if (anterior) URL.revokeObjectURL(anterior);
        anterior = imagem;
        estado.current = dados;
        exibir({ ...dados, imagem });
        sinalizar('');
        intervalo = dados.aba ? 100 : 600;
      } catch (e) {
        if (!controle.signal.aborted) {
          exibir(undefined);
          sinalizar(e instanceof Error ? e.message : 'Falha ao atualizar a sessão.');
        }
        intervalo = 1500;
      } finally {
        if (!controle.signal.aborted) timer = window.setTimeout(atualizar, intervalo);
      }
    }
    void atualizar();
    return () => { controle.abort(); clearTimeout(timer); if (anterior) URL.revokeObjectURL(anterior); };
  }, [url]);

  function enviar(tipo: string, campos: Record<string, string | number> = {}) {
    if (!quadro || quadro.ocupado || (quadro.modo === 'aguardando' && tipo !== 'pausar')) return;
    const sinal = cancelar.current?.signal;
    const aba = quadro.aba;
    const revisao = quadro.revisao;
    const enfileirado = versao.current;
    fila.current = fila.current.then(async () => {
      if (sinal?.aborted || !estado.current) return;
      const atual = estado.current;
      if (atual.aba !== aba || (atual.revisao !== revisao && !(atual.modo === 'manual' && enfileirado !== versao.current && tipo === 'tecla'))) return;
      versao.current++;
      const body = JSON.stringify({ tipo, aba, revisao: atual.revisao, ...campos });
      const novo = await request<Estado>(url, { method: 'POST', signal: sinal, body });
      versao.current++;
      estado.current = novo;
      exibir(q => q && ({ ...q, ...novo, imagem: novo.aba === q.aba ? q.imagem : '' }));
      avisar('');
    }).catch(e => {
      estado.current = null;
      if (!sinal?.aborted) avisar(e instanceof Error ? e.message : 'Ação não confirmada. Confira a aba.');
    });
  }
  function ponto(e: MouseEvent<HTMLImageElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    return { x: (e.clientX-r.left)/r.width, y: (e.clientY-r.top)/r.height };
  }
  if (!quadro) return <div className="estado-janela" role="status">{falha || 'Aguardando imagem do agente…'}</div>;
  const ativo = quadro.modo === 'agente';
  const revisar = quadro.modo === 'aguardando';
  return <div className="flex h-full flex-col gap-2 p-2">
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <span role="status">{quadro.ocupado ? 'Outro operador no controle' : ativo && !quadro.conectado ? 'Aguardando conexão do agente' : nomes[quadro.modo]}</span>
      <button className={tema.botaoSecundario} disabled={quadro.ocupado} onClick={() => enviar(ativo || revisar ? 'pausar' : 'retomar')}>
        {revisar ? 'Assumir para conferir' : ativo ? 'Pausar agente' : 'Liberar para o agente'}
      </button>
      {([['voltar', 'Voltar na página', ArrowLeft], ['avancar', 'Avançar', ArrowRight], ['recarregar', 'Recarregar', RotateCw]] as const).map(([acao, nome, Icon]) =>
        <button key={acao} aria-label={nome} className={tema.botaoIcone} disabled={!quadro.aba || quadro.ocupado || revisar} onClick={() => enviar(acao)}><Icon size={15} /></button>)}
      <select className="min-w-0 max-w-full flex-1 bg-transparent" aria-label="Aba do perfil" value={quadro.aba} disabled={quadro.ocupado || revisar}
        onChange={e => enviar('selecionar', { destino: e.target.value })}>
        {!quadro.aba && <option value="">Escolha uma aba</option>}
        {quadro.abas.map((a, i) => <option key={a.id} value={a.id}>{i+1} · {a.dominio}</option>)}
      </select>
    </div>
    <div className="flex min-h-0 flex-1 items-center justify-center overflow-hidden" style={{overscrollBehavior:'contain'}}>
      {quadro.imagem ? <img className="max-h-full max-w-full cursor-pointer" draggable={false} tabIndex={0}
        alt="Sessão do agente. Clique para pausar e interagir." src={quadro.imagem}
        onClick={e => { e.currentTarget.focus({ preventScroll: true }); enviar('clique', ponto(e)); }}
        onContextMenu={e => { e.preventDefault(); enviar('direito', ponto(e)); }}
        onWheel={e => enviar('rolar', { ...ponto(e), delta: Math.min(2000, Math.max(-2000, e.deltaY)) })}
        onKeyDown={e => {
          if (e.ctrlKey || e.metaKey || e.altKey || e.key === 'Tab') return;
          if (e.key.length !== 1 && !['Enter','Backspace','Delete','Escape','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key)) return;
          e.preventDefault(); e.stopPropagation(); enviar('tecla', { tecla: e.key });
        }} /> : <p>{quadro.abas.length ? 'Selecione uma aba para interagir.' : 'Aguardando uma aba…'}</p>}
    </div>
    {erro && <p role="alert">{erro}</p>}
  </div>;
}
