import { useState } from "react";
import { createPortal } from "react-dom";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export function RenomearAnexo({ inicial, pasta, salvar, fechar }: {
  inicial: string;
  pasta: boolean;
  salvar: (novo: string) => Promise<void>;
  fechar: () => void;
}) {
  const [nome, alterar] = useState(inicial);
  const [erro, avisar] = useState("");
  const [ocupado, aguardar] = useState(false);
  const mudou = nome.trim() !== "" && nome.trim() !== inicial;
  async function confirmar() {
    if (!mudou || ocupado) return;
    aguardar(true);
    try {
      await salvar(nome.trim());
      fechar();
    } catch (falha) {
      avisar(falha instanceof Error ? falha.message : "Não foi possível salvar o nome.");
      aguardar(false);
    }
  }
  return createPortal(<ModalDoPainel tamanho="compacto" title={pasta ? "Renomear pasta" : "Renomear arquivo"}
    onClose={() => { if (!ocupado) fechar(); }}>
    <form onSubmit={evento => { evento.preventDefault(); evento.stopPropagation(); void confirmar(); }}>
      <div className="corpo-modal campos-modal">
        <label><span className="label">Nome</span>
          <input className="input" required disabled={ocupado} value={nome} autoComplete="off"
            onFocus={e => e.currentTarget.select()} onChange={e => { avisar(""); alterar(e.target.value); }} />
        </label>
        {erro && <p role="alert" className="text-(--ui-destrutivo)">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={fechar}>Cancelar</button>
        <button type="submit" className={tema.botaoPrimario} disabled={ocupado || !mudou}>Salvar</button>
      </footer>
    </form>
  </ModalDoPainel>, document.body);
}
