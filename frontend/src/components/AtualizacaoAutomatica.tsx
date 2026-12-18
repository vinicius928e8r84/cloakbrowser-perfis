import { useState } from "react";
import { Loader2 } from "lucide-react";
import { useAtualizacao } from "../hooks/useAtualizacao";
import { atualizacaoApi, type ParteDaAtualizacao } from "../lib/atualizacaoApi";
import { tema } from "../lib/temaClocap";
import { CartaoDeAtualizacao } from "./CartaoDeAtualizacao";

import { CanalVinicius, OfertaClocap } from "./CanaisDeAtualizacao";

const INTERVALO_MS = 5000;

const COR_DA_FASE: Record<ParteDaAtualizacao["fase"], string> = {
  em_dia: "text-(--ui-sucesso)",
  baixando: "text-(--ui-link)",
  pronta: "text-(--ui-link)",
  aplicando: "text-(--ui-link)",
  erro: "text-(--ui-destrutivo)",
  indisponivel: "text-(--ui-alerta)",
  sem_chave: "text-(--ui-alerta)",
};

function Parte({ nome, parte }: { nome: string; parte: ParteDaAtualizacao }) {
  const texto = parte.mensagem || "Em dia.";
  return (
    <p role="status" data-fase={parte.fase} className={`text-sm/5 [overflow-wrap:anywhere] ${COR_DA_FASE[parte.fase]}`}>
      <span className="text-(--ui-texto)">{nome}: </span>
      {texto}
    </p>
  );
}

export function AtualizacaoAutomatica() {
  const { estado, setEstado, recarregar } = useAtualizacao(INTERVALO_MS);
  const [conferindo, setConferindo] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const agir = async (acao: () => Promise<typeof estado>) => {
    setErro(null);
    try {
      setEstado(await acao());
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui concluir.");
    }
  };

  const conferir = async () => {
    setConferindo(true);
    await agir(atualizacaoApi.conferir);
    setTimeout(() => {
      recarregar();
      setConferindo(false);
    }, 1500);
  };

  if (!estado) return null;

  return (
    <CartaoDeAtualizacao ligada={estado.automatica} mudar={valor => void agir(() => atualizacaoApi.gravar(valor))}
      rotulo={estado.distribuido && !estado.instalavel ? "Atualizar o navegador compartilhado" : "Atualizar este Mac sozinho"}
      descricao={estado.instalavel ? "Canal Clocap · A cada 10 minutos, o app confere as versões. A instalação aguarda os perfis fecharem. Com a opção desligada, só versões obrigatórias entram sozinhas."
        : "Canal Clocap · Instale o pacote manualmente. O interruptor controla o navegador quando há compartilhamento."}>
      {estado.distribuido && <label className="flex items-center justify-between gap-4 text-sm">Incluir versões beta do Clocap
        <input type="checkbox" role="switch" checked={estado.beta ?? false} disabled={estado.conferindo || estado.aplicando}
          onChange={e => { const ligada = e.target.checked; void agir(() => atualizacaoApi.beta(ligada)); }} />
      </label>}
      <OfertaClocap estado={estado} />
      {(estado.distribuido || estado.automatica) && (
        <>
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            <Parte nome="Clocap" parte={estado.manager} />
            {estado.ligado && estado.automatica && <Parte nome="Navegador" parte={estado.navegador} />}
          </div>
          <button onClick={conferir} disabled={conferindo || estado.conferindo} type="button" className={`${tema.botaoSecundario} justify-self-start`}>
            {conferindo && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>Conferir agora</span>
          </button>
        </>
      )}
      <CanalVinicius />
      {erro && (
        <p role="alert" className="text-sm/5 text-(--ui-destrutivo)">
          {erro}
        </p>
      )}
    </CartaoDeAtualizacao>
  );
}
