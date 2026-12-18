import { useEffect, useState } from 'react';
import { request } from '../lib/api';
import { tema } from '../lib/temaClocap';

const rota = '/api/laboratorio/objetivo';
const vazio = { objetivo: '', resultado: '', limites: '', revisao: 0 };
const campos = [
  ['objetivo', 'O que o agente deve fazer?'],
  ['resultado', 'Como confirmar o resultado?'],
  ['limites', 'Quando parar e pedir sua aprovação?'],
] as const;

export function ObjetivoLaboratorio() {
  const [dados, editar] = useState(vazio);
  const [ocupado, aguardar] = useState(true);
  const [aviso, informar] = useState('');
  useEffect(() => {
    const controle = new AbortController();
    request<typeof vazio | null>(rota, { cache: 'no-store', signal: controle.signal }).then(salvo => {
      if (!controle.signal.aborted) { editar(salvo ?? vazio); aguardar(false); }
    }).catch(() => { if (!controle.signal.aborted) informar('Rascunho indisponível. Recarregue o painel.'); });
    return () => controle.abort();
  }, []);

  async function salvar() {
    aguardar(true);
    try {
      editar(await request<typeof vazio>(rota, { method: 'PUT', body: JSON.stringify(dados) }));
      informar('Rascunho salvo. Nenhuma execução foi iniciada.');
    } catch { informar('Não foi possível salvar. Confira a versão em outra aba antes de tentar de novo.'); }
    finally { aguardar(false); }
  }

  return <form className="my-3 grid gap-3" onSubmit={e => { e.preventDefault(); void salvar(); }}>
    <h3 className="text-sm font-medium">{dados.revisao ? `Rascunho do processo · versão ${dados.revisao}` : 'Aguardando seu objetivo'}</h3>
    <p className="text-sm">Somente para revisão. Não inclua senhas, chaves ou dados pessoais.</p>
    <div className="grid gap-3 md:grid-cols-3">
      {campos.map(([chave, nome]) => <label className="grid gap-1 text-sm" key={chave}>{nome}
        <textarea className="input min-h-20" required maxLength={500} disabled={ocupado} value={dados[chave]}
          onChange={e => { editar({ ...dados, [chave]: e.target.value }); informar(''); }} />
      </label>)}
    </div>
    <div className="flex flex-wrap items-center gap-3">
      <button className={tema.botaoPrimario} disabled={ocupado || campos.some(([k]) => !dados[k].trim())}>Salvar rascunho</button>
      {aviso && <span className="text-sm" role="status">{aviso}</span>}
    </div>
  </form>;
}
