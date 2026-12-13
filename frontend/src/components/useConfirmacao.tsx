import { useCallback, useEffect, useRef, useState } from "react";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

type Pergunta = { titulo: string; mensagem: string; acao: string };

export function useConfirmacao() {
  const [pergunta, mostrar] = useState<Pergunta>();
  const responder = useRef<((confirmado: boolean) => void) | undefined>(undefined);
  useEffect(() => () => responder.current?.(false), []);
  const confirmar = useCallback((titulo: string, mensagem: string, acao: string) => {
    return new Promise<boolean>(resolve => {
      responder.current?.(false);
      responder.current = resolve;
      mostrar({ titulo, mensagem, acao });
    });
  }, []);
  function concluir(valor: boolean) {
    responder.current?.(valor);
    responder.current = undefined;
    mostrar(undefined);
  }
  const dialogo = pergunta && <ModalDoPainel title={pergunta.titulo} onClose={() => concluir(false)}>
    <p className="corpo-modal whitespace-pre-line leading-relaxed text-[#535c6a]">{pergunta.mensagem}</p>
    <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} onClick={() => concluir(false)}>Cancelar</button>
      <button type="button" className="rounded-[10px] bg-[#cf3039] text-white hover:bg-[#ba2831]"
        onClick={() => concluir(true)}>{pergunta.acao}</button>
    </footer>
  </ModalDoPainel>;
  return { confirmar, dialogo };
}
