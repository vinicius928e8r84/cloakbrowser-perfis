import { Info } from "lucide-react";
import { useId, useState } from "react";
import { dataLocal, exibirData } from "../lib/datasDoPainel";
import type { ContagemVerificacaoLoja, EstadoVerificacaoLoja, StoreInfo } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";
import { SeletorComSeta } from "./SeletorComSeta";

const estados = [
  ["verified", "Verificada"],
  ["denied", "Negada"],
] as const;

function estadoInicial(info?: StoreInfo | null): EstadoVerificacaoLoja {
  const verificadas = info?.verification_count ?? 0;
  return {
    unverified: verificadas === 0,
    verified: { count: verificadas, history: [] },
    denied: { count: 0, history: [] },
  };
}

export function VerificacaoDaLoja({ info, onChange }: {
  info?: StoreInfo | null;
  onChange: (estado: EstadoVerificacaoLoja) => void;
}) {
  const titulo = useId();
  const [historicoAberto, abrirHistorico] = useState(false);
  const estado = info?.verification ?? estadoInicial(info);

  function mudarContagem(chave: typeof estados[number][0], count: number) {
    const atual = estado[chave];
    const day = dataLocal(new Date());
    const ocorrencias = Array.from({ length: Math.max(0, count - atual.count) },
      (_, indice) => ({ occurrence: atual.count + indice + 1, day }));
    onChange({ ...estado, [chave]: { count, history: [...atual.history, ...ocorrencias] } });
  }

  return <section className="bloco-painel space-y-3" aria-labelledby={titulo}>
    <div className="flex items-center justify-between gap-2">
      <h3 id={titulo}>Verificação</h3>
      <button type="button" className="ui-icone" aria-label="Histórico de verificação"
        title="Histórico de verificação" aria-haspopup="dialog" onClick={() => abrirHistorico(true)}>
        <Info size={17} aria-hidden="true" />
      </button>
    </div>
    <div className="grid gap-2 text-sm" role="group" aria-label="Status da verificação">
      <div className="flex min-h-10 items-center gap-3">
        <input id={`${titulo}-nao-verificada`} type="checkbox" role="switch" checked={estado.unverified}
          onChange={e => onChange({ ...estado, unverified: e.target.checked })} />
        <label htmlFor={`${titulo}-nao-verificada`}>Não verificada</label>
      </div>
      {estados.map(([chave, rotulo]) => {
        const { count } = estado[chave];
        const id = `${titulo}-${chave}`;
        return <div key={chave} className="flex min-h-10 flex-wrap items-center gap-x-3 gap-y-1">
          <input id={id} type="checkbox" role="switch" checked={count > 0}
            onChange={e => mudarContagem(chave, e.target.checked ? 1 : 0)} />
          <label htmlFor={id}>{rotulo}</label>
          {count > 0 && <SeletorComSeta className="w-16" aria-label={`Contagem de ${rotulo.toLowerCase()}`}
            value={count} onChange={e => mudarContagem(chave, Number(e.target.value))}>
            {[1, 2, 3, 4].map(numero => <option key={numero} value={numero}>{numero}</option>)}
          </SeletorComSeta>}
        </div>;
      })}
    </div>
    {historicoAberto && <ModalDoPainel title="Histórico de verificação" tamanho="compacto" onClose={() => abrirHistorico(false)}>
      <div className="corpo-modal grid gap-4">
        {estados.map(([chave, rotulo]) => <Historico key={chave} rotulo={rotulo} contagem={estado[chave]} />)}
      </div>
    </ModalDoPainel>}
  </section>;
}

function Historico({ rotulo, contagem: { count, history } }: { rotulo: string; contagem: ContagemVerificacaoLoja }) {
  const semData = Array.from({ length: count }, (_, indice) => indice + 1)
    .filter(numero => !history.some(registro => registro.occurrence === numero));
  return <section className="space-y-2">
    <h3 className="text-sm font-semibold">{rotulo}</h3>
    {semData.length || history.length ? <ul className="grid gap-2 text-sm">
      {semData.map(numero => <li key={numero} className="flex justify-between gap-2">
        <span>{numero}ª ocorrência</span><span>Data não registrada</span>
      </li>)}
      {history.map(({ occurrence, day }, indice) => <li key={indice} className="flex justify-between gap-2">
        <span>{occurrence}ª ocorrência</span><time dateTime={day}>{exibirData(day)}</time>
      </li>)}
    </ul> : <p className="text-sm text-(--ui-auxiliar)">Nenhuma ocorrência registrada.</p>}
  </section>;
}
