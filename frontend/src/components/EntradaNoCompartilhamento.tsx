import { useCallback, useEffect, useState } from "react";
import { ABRIR_ENTRADA, entradaApi, EVENTO_DA_ENTRADA, type SituacaoDaEntrada } from "../lib/entradaApi";
import { AssistenteDeEntrada } from "./AssistenteDeEntrada";

export function EntradaNoCompartilhamento() {
  const [situacao, setSituacao] = useState<SituacaoDaEntrada | null>(null);
  const [aberto, setAberto] = useState(false);

  const carregar = useCallback(() => {
    entradaApi
      .ler()
      .then((atual) => {
        setSituacao(atual);
        if (atual.abrir_sozinho) setAberto(true);
        if (!atual.ligado) setAberto(false);
      })
      .catch(() => setSituacao(null));
  }, []);

  useEffect(() => {
    carregar();
    window.addEventListener(EVENTO_DA_ENTRADA, carregar);
    const abrir = () => { carregar(); setAberto(true); };
    window.addEventListener(ABRIR_ENTRADA, abrir);
    return () => {
      window.removeEventListener(EVENTO_DA_ENTRADA, carregar);
      window.removeEventListener(ABRIR_ENTRADA, abrir);
    };
  }, [carregar]);

  const agoraNao = async () => {
    setAberto(false);
    try {
      setSituacao(await entradaApi.adiar());
    } catch {
      carregar();
    }
  };

  const concluida = () => {
    setAberto(false);
    window.dispatchEvent(new Event(EVENTO_DA_ENTRADA));
  };

  if (!situacao?.ligado) return null;

  return (
    <>
      {situacao.faixa && !aberto && (
        <div role="status" className="flex items-center gap-3 border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          <span>Este Mac ainda não entrou no compartilhamento.</span>
          <button onClick={() => setAberto(true)} className="underline">
            Continuar a entrada
          </button>
        </div>
      )}
      {aberto && <AssistenteDeEntrada situacao={situacao} onAgoraNao={agoraNao} onConcluida={concluida} />}
    </>
  );
}
