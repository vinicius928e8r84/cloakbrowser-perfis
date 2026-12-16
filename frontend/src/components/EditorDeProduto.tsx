import { Save } from "lucide-react";
import { useState } from "react";
import { createPortal } from "react-dom";
import type { StoreProduct } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export function EditorDeProduto({ produto, tipos, moeda, fechar, salvar }: {
  produto: StoreProduct; tipos: Map<string, string>; moeda: string;
  fechar: () => void; salvar: (item: StoreProduct) => void;
}) {
  const [item, mudar] = useState(produto);
  return createPortal(<ModalDoPainel title="Editar produto" className="modal-produto" onClose={fechar}>
    <form onSubmit={e => { e.preventDefault(); e.stopPropagation(); salvar(item); fechar(); }}>
      <div className="corpo-modal campos-modal">
        <label><span className="label">Nome do produto</span>
          <input className="input" value={item.name} placeholder="A gerar" onChange={e => mudar({ ...item, name: e.target.value })} />
        </label>
        <label><span className="label">Tipo</span>
          <select className="input" value={item.kind} onChange={e => mudar({ ...item, kind: e.target.value })}>
            {Array.from(tipos, ([valor, nome]) => <option value={valor} key={valor}>{nome}</option>)}
          </select>
        </label>
        <div className="dupla-campos">
          <label><span className="label">Preço ({moeda})</span>
            <input className="input" inputMode="decimal" required value={item.price} pattern="[0-9]+([.,][0-9]+)?"
              onChange={e => mudar({ ...item, price: e.target.value })} />
          </label>
          <label><span className="label">Quantidade</span>
            <input className="input" type="number" min="1" required value={item.quantity || ""}
              onChange={e => mudar({ ...item, quantity: Number(e.target.value) })} />
          </label>
        </div>
      </div>
      <footer className="rodape-modal">
        <button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
        <button type="submit" className={tema.botaoPrimario}><Save size={16} aria-hidden="true" />Salvar</button>
      </footer>
    </form>
  </ModalDoPainel>, document.body);
}
