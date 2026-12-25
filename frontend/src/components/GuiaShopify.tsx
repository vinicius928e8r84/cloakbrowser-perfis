import { useRef, useState } from 'react';
import { api, request } from '../lib/api';
import { etapasCheckoutInfo, folhasDasEtapas, processosShopify } from '../lib/processosDoPerfil';
import { ModalDoPainel } from './ModalDoPainel';

const passos = processosShopify[0][1].flatMap(([fase, grupo]) => folhasDasEtapas(grupo).map(id => ({
  fase, id, nome: etapasCheckoutInfo.find(([chave]) => chave === id)![1],
})));

type Props = {
  perfil: string; marcadas: Record<string, boolean>; editou: boolean;
  fechar: () => void; manual: (modo?: 'ensinar' | 'editar') => void;
  marcar?: (etapa: string, concluida: boolean) => Promise<boolean>;
};

export function GuiaShopify({ perfil, marcadas, editou, fechar, manual, marcar }: Props) {
  const [agente, escolher] = useState(false);
  const [ocupado, aguardar] = useState(false);
  const [erro, avisar] = useState('');
  const [orientacao, mostrar] = useState<{ etapa: string; texto: string }>();
  const [aberto, indicar] = useState(false);
  const trava = useRef(false);
  const pendente = passos.find(p => !marcadas[p.id]);
  const login = !marcadas.verificar_email || !marcadas['2fa'];
  const progresso = passos.filter(p => marcadas[p.id]).length;
  const texto = orientacao?.etapa === pendente?.id ? orientacao?.texto : undefined;
  const base = `/api/profiles/${encodeURIComponent(perfil)}`;

  async function orientar() {
    if (trava.current || !pendente || editou || login) return;
    trava.current = true;
    aguardar(true);
    avisar('');
    try {
      const consultar = (acao: string) => request<{ orientacao: string }>(`${base}/shopify/guia`, {
        method: 'POST', body: JSON.stringify({ etapa: pendente.id, acao }),
      });
      await consultar('conferir');
      const atual = await api.getProfile(perfil);
      if (atual.trava || atual.archived_at || atual.agente_interno || atual.em_automacao) {
        throw new Error('O perfil está indisponível ou em automação. Confira a sessão antes de continuar.');
      }
      if (atual.status === 'stopped') await api.launchProfile(perfil);
      indicar(true);
      const resultado = await consultar('orientar');
      mostrar({ etapa: pendente.id, texto: resultado.orientacao });
    } catch (e) {
      avisar(e instanceof Error ? e.message : 'Não foi possível iniciar a orientação.');
    } finally { trava.current = false; aguardar(false); }
  }

  async function confirmar() {
    if (trava.current || !pendente || !texto) return;
    trava.current = true;
    aguardar(true);
    avisar('');
    try {
      if (!await marcar?.(pendente.id, true)) throw new Error();
      mostrar(undefined);
    } catch { avisar('Não foi possível registrar a confirmação. Confira a aba Processos.'); }
    finally { trava.current = false; aguardar(false); }
  }

  return <ModalDoPainel title="Configurar loja" tamanho="padrao" onClose={() => { if (!ocupado) fechar(); }}>
    {!agente ? <>
      <div className="corpo-modal grid gap-4">
        <p>Como deseja configurar a loja?</p>
        <div className="grid gap-2 sm:grid-cols-2">
          <button type="button" className="btn-secondary" onClick={() => manual()}>Manual</button>
          <button type="button" className="btn-primary" onClick={() => manual('ensinar')}>Ensinar ao agente</button>
          <button type="button" className="btn-secondary" onClick={() => escolher(true)}>Com agente</button>
          <button type="button" className="btn-secondary" onClick={() => manual('editar')}>Editar aprendizado</button>
        </div>
      </div>
    </> : <>
      <div className="corpo-modal grid gap-3">
        <p className="text-sm">Configuração assistida · {progresso} de {passos.length} etapas</p>
        {editou ? <p>Salve as alterações da loja antes de continuar.</p> : login ?
          <p>Confira a verificação de e-mail e o 2FA em Processos → Login Shopify antes de continuar.</p> :
          !pendente ? <p>Não há etapas pendentes de configuração.</p> : <>
            <strong>{pendente.fase} · {pendente.nome}</strong>
            <p>O Cérebro orienta uma etapa por vez. Você faz os cliques na Shopify e confirma o resultado. A IA recebe o nome da etapa e os passos salvos, se houver. A consulta pode gerar custos.</p>
            {texto && <p className="whitespace-pre-wrap break-words" role="status">{texto}</p>}
            {texto && <p>Confira a loja e releia o resultado antes de confirmar. Não selecione planos nem faça compras.</p>}
          </>}
        {erro && <p role="alert">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button type="button" className="btn-secondary" disabled={ocupado} onClick={fechar}>Fechar</button>
        {login && !editou && <button type="button" className="btn-primary" onClick={() => manual()}>Ver processos</button>}
        {pendente && !login && !editou && <button type="button" className="btn-primary" disabled={ocupado}
          onClick={() => void (texto ? confirmar() : orientar())}>
          {ocupado ? 'Aguarde…' : texto ? 'Conferi e concluí' : aberto ? 'Orientar etapa' : 'Abrir perfil e orientar'}
        </button>}
      </footer>
    </>}
  </ModalDoPainel>;
}
