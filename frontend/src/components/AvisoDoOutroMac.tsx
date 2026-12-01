import type { Mudanca } from "../lib/listasApi";
import { MudancasEmLinhas } from "./MudancasEmLinhas";

export interface ConflitoDeSalvar {
  mac: string;
  hora: string;
  minhas: Mudanca[];
  recarregado: boolean;
}

interface AvisoDoOutroMacProps {
  conflito: ConflitoDeSalvar;
  onRecarregar: () => void;
  onPronto: () => void;
  onVerVersoes: () => void;
}

export function AvisoDoOutroMac({ conflito, onRecarregar, onPronto, onVerVersoes }: AvisoDoOutroMacProps) {
  return (
    <div role="alert" className="space-y-2 rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
      <p>
        <strong>
          {conflito.mac} mudou as listas às {conflito.hora} enquanto você editava.
        </strong>{" "}
        {conflito.recarregado
          ? `Já está na tela a versão de ${conflito.mac}. Refaça à mão as suas mudanças:`
          : "Suas mudanças continuam aqui embaixo; recarregue e faça de novo."}
      </p>
      {conflito.minhas.length > 0 && <MudancasEmLinhas mudancas={conflito.minhas} limite={20} />}
      <div className="flex gap-2">
        {conflito.recarregado ? (
          <button className="btn-secondary" onClick={onPronto}>
            Pronto, já refiz
          </button>
        ) : (
          <button className="btn-secondary" onClick={onRecarregar}>
            Recarregar
          </button>
        )}
        <button className="btn-secondary" onClick={onVerVersoes}>
          Ver o que ele mudou
        </button>
      </div>
    </div>
  );
}
