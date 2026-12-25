import { useEffect, useRef, useState } from 'react';
import { api, request } from '../lib/api';
import { ModalDoPainel } from './ModalDoPainel';

type Registro = { passos: string[]; revisao: number };
type Props = { perfil: string; etapa: string; nome: string; fechar: () => void };

export function GravacaoShopify({ perfil, etapa, nome, fechar }: Props) {
  const url = `/api/profiles/${encodeURIComponent(perfil)}/shopify/ensino/${etapa}`;
  const [salvo, carregar] = useState<Registro>();
  const [passos, listar] = useState<string[]>([]);
  const [gravando, gravar] = useState(false);
  const [rascunho, alterar] = useState(false);
  const [apagar, confirmar] = useState(false);
  const [aviso, avisar] = useState('');
  const [ocupado, aguardar] = useState(false);
  const [erro, falhar] = useState('');
  const fila = useRef(Promise.resolve());
  const ativo = useRef(false);

  useEffect(() => {
    const controle = new AbortController();
    request<Registro>(url, { signal: controle.signal, cache: 'no-store' }).then(dados => {
      if (!controle.signal.aborted) { carregar(dados); listar(dados.passos); }
    }).catch(() => { if (!controle.signal.aborted) falhar('Não foi possível carregar a gravação.'); });
    return () => { controle.abort(); ativo.current = false; };
  }, [url]);

  function enviar(acao: string, itens?: string[]) {
    return request<Registro>(url, { method: 'POST', body: JSON.stringify({ acao, revisao: salvo?.revisao, passos: itens }) });
  }

  function anexar(itens: string[]) {
    if (itens.length) listar(atuais => [...atuais, ...itens].slice(0, 100));
  }

  useEffect(() => {
    if (!gravando) return;
    let timer: number;
    function consultar() {
      if (!ativo.current) return;
      fila.current = enviar('ler').then(r => anexar(r.passos)).catch(() => {
        ativo.current = false;
        gravar(false);
        falhar('Gravação interrompida. Revise os passos antes de retomar.');
      }).finally(() => { if (ativo.current) timer = window.setTimeout(consultar, 700); });
    }
    timer = window.setTimeout(consultar, 700);
    return () => clearTimeout(timer);
  }, [gravando, url]);

  async function acao(tipo: 'gravar' | 'parar' | 'salvar' | 'apagar' | 'abrir') {
    if (!salvo || ocupado) return;
    aguardar(true); falhar(''); avisar(''); confirmar(false);
    try {
      if (tipo === 'abrir') {
        const atual = await api.getProfile(perfil);
        if (atual.trava || atual.archived_at || atual.em_automacao) throw new Error('Confira a disponibilidade do perfil.');
        if (atual.status === 'stopped') await api.launchProfile(perfil);
        avisar('Abra a loja no admin da Shopify e volte para iniciar a gravação.');
      } else if (tipo === 'gravar') {
        await enviar(tipo);
        ativo.current = true;
        alterar(true); gravar(true);
      } else if (tipo === 'parar') {
        ativo.current = false;
        await fila.current;
        anexar((await enviar(tipo)).passos);
      } else {
        const dados = await enviar(tipo, tipo === 'salvar' ? passos : []);
        carregar(dados); listar(dados.passos); alterar(false);
        avisar(tipo === 'salvar' ? 'Gravação salva nesta etapa.' : 'Gravação apagada.');
      }
    } catch (e) { falhar(e instanceof Error ? e.message : 'Não foi possível concluir a ação.'); }
    finally { if (tipo === 'parar') gravar(false); aguardar(false); }
  }

  function sair() {
    if (gravando || ocupado) { avisar('Pare a gravação antes de fechar.'); return; }
    if (rascunho && !window.confirm('Descartar as mudanças não salvas desta etapa?')) return;
    fechar();
  }

  return <ModalDoPainel title={nome} onClose={sair}>
    <div className="corpo-modal grid gap-3">
      <p role="status">{!salvo ? 'Carregando…' : gravando ? 'Gravando' : rascunho ? 'Gravação parada' : passos.length ? 'Gravação salva' : 'Sem gravação'} · {passos.length}/100 ações</p>
      <p className="text-sm">Registra apenas cliques reconhecidos no admin da Shopify. Não grava a tela, textos digitados ou senhas. Salvar não conclui a etapa.</p>
      {!!passos.length && <ol className="max-h-52 overflow-auto" aria-label="Passos gravados">
        {passos.map((item, i) => <li className="flex items-center justify-between gap-2 py-1" key={i}>
          <span>{i + 1}. {item}</span>
          {!gravando && <button type="button" className="btn-secondary" disabled={ocupado} aria-label={`Remover passo ${i + 1}`}
            onClick={() => { listar(passos.filter((_, j) => j !== i)); alterar(true); avisar(''); }}>Remover</button>}
        </li>)}
      </ol>}
      {passos.length === 100 && <p role="status">Limite de 100 ações. Pare e revise a gravação.</p>}
      {aviso && <p role="status">{aviso}</p>}
      {erro && <p role="alert">{erro}</p>}
      {apagar && <p>Apagar a gravação salva e o rascunho desta etapa?</p>}
    </div>
    <footer className="rodape-modal flex-wrap">
      {apagar ? <>
        <button type="button" className="btn-secondary" onClick={() => confirmar(false)}>Cancelar</button>
        <button type="button" className="btn-primary" onClick={() => void acao('apagar')}>Confirmar exclusão</button>
      </> : gravando ? <button type="button" className="btn-primary" disabled={ocupado} onClick={() => void acao('parar')}>Parar gravação</button> : <>
        {!rascunho && <button type="button" className="btn-secondary" disabled={!salvo || ocupado} onClick={() => void acao('abrir')}>Abrir perfil</button>}
        {(rascunho || !!salvo?.passos.length) && <button type="button" className="btn-secondary" disabled={ocupado} onClick={() => confirmar(true)}>Apagar gravação</button>}
        <button type="button" className={rascunho ? 'btn-secondary' : 'btn-primary'} disabled={!salvo || ocupado || passos.length >= 100} onClick={() => void acao('gravar')}>
          {rascunho || passos.length ? 'Retomar gravação' : 'Gravar processo'}
        </button>
        {rascunho && <button type="button" className="btn-primary" disabled={ocupado || !passos.length} onClick={() => void acao('salvar')}>Salvar gravação</button>}
      </>}
    </footer>
  </ModalDoPainel>;
}
